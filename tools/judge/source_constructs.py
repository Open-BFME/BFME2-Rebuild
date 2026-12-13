"""Match source rules against C++ tokens, keeping semantic pragma operands."""
from functools import lru_cache
import re
from pathlib import Path
import sys

_GATES = str(Path(__file__).resolve().parents[1] / "gates")
if _GATES not in sys.path:
    sys.path.append(_GATES)
from cpp import Source

_C_ESCAPE = re.compile(r'\\([0-7]{1,3}|x[0-9A-Fa-f]+|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|.)')
_SIMPLE_ESC = {'a': '\a', 'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t', 'v': '\v', '\\': '\\', "'": "'", '"': '"', '?': '?'}
_BENIGN_COMMENT_KINDS = frozenset({'lib', 'compiler', 'exestr', 'user'})


def _decode_c_string(raw):
    """Decode one C/C++ string literal token (including octal/hex escapes) into plain text."""
    q = raw.find('"')
    if q < 0:
        return ""
    body = raw[q + 1:-1] if raw.endswith('"') and len(raw) > q + 1 else raw[q + 1:]

    def repl(m):
        esc = m.group(1)
        if esc in _SIMPLE_ESC:
            return _SIMPLE_ESC[esc]
        if esc[0] in '01234567':
            return chr(int(esc, 8) & 0xFF)
        if esc[0] == 'x':
            return chr(int(esc[1:], 16) & 0xFF)
        if esc[0] in 'uU':
            try:
                return chr(int(esc[1:], 16))
            except ValueError:
                return m.group(0)
        return esc

    return _C_ESCAPE.sub(repl, body)


def _has_alternatename_literal(tokens):
    """True when decoded/adjacent string literals in TOKENS contain 'alternatename'."""
    buf = []
    for tok in tokens:
        if tok.kind == "literal" and '"' in tok.value:
            buf.append(_decode_c_string(tok.value))
        else:
            if buf:
                if "alternatename" in "".join(buf).casefold():
                    return True
                buf.clear()
    return bool(buf) and "alternatename" in "".join(buf).casefold()


def _comment_args_banned(tokens):
    """True when `#pragma comment(...)` / `__pragma(comment(...))` carries an alternatename
    literal, a macro-expanded linker operand, or a macro-expanded comment kind."""
    if _has_alternatename_literal(tokens):
        return True
    # Extract tokens inside the comment(...) parens: first word is the comment type (e.g. lib/linker).
    inner = []
    depth = 0
    for tok in tokens:
        if tok.value == "(":
            if depth > 0:
                inner.append(tok)
            depth += 1
        elif tok.value == ")":
            depth -= 1
            if depth <= 0:
                break
            inner.append(tok)
        elif depth > 0:
            inner.append(tok)
    if not inner:
        return False
    kind_tok = inner[0]
    if kind_tok.kind != "word":
        return True
    kind = kind_tok.value.casefold()
    if kind == "linker":
        # Any macro/identifier token in linker comment args can expand to /alternatename:...
        return any(t.kind == "word" for t in inner[1:])
    # Non-benign comment kind (e.g., macro expanding to `linker`): fail closed.
    return kind not in _BENIGN_COMMENT_KINDS


_SAFE_PRAGMAS = frozenset({
    'alias', 'auto_inline', 'bss_seg', 'check_stack', 'clang', 'code_seg',
    'comment', 'component', 'conform', 'const_seg', 'data_seg', 'deprecated',
    'detect_mismatch', 'endregion', 'fenv_access', 'float_control', 'fp_contract',
    'function', 'gcc', 'hdrstop', 'ident', 'include_alias', 'init_seg',
    'inline_depth', 'inline_recursion', 'intrinsic', 'managed', 'map',
    'message', 'omp', 'once', 'pack', 'pointers_to_members', 'pop_macro',
    'push_macro', 'region', 'runtime_checks', 'section', 'setlocale', 'stdc',
    'strict_gs_check', 'suppress_init_code', 'system_header', 'unmanaged',
    'unused', 'vtordisp', 'warning',
})


def _has_real_newline(source, start, stop, block_spans, bidx):
    """True if source.logical[start:stop] contains a newline outside /* ... */ block comments."""
    text = source.logical
    pos = text.find('\n', start, stop)
    if pos < 0:
        return False, bidx
    n_blocks = len(block_spans)
    while pos >= 0:
        while bidx < n_blocks and block_spans[bidx][1] <= pos:
            bidx += 1
        if bidx >= n_blocks or pos < block_spans[bidx][0]:
            return True, bidx
        pos = text.find('\n', block_spans[bidx][1], stop)
    return False, bidx


def _logical_directives(source):
    """Yield [start, end) token intervals for logical directives, treating multi-line
    block comments as single spaces per ISO C++98 Phase 3 (never breaking a directive)."""
    tokens = source.tokens
    if not tokens:
        return
    block_spans = [(c.offset, c.stop) for c in source.comments if c.kind == 'block']
    bidx = 0
    start = 0
    for end, token in enumerate(tokens):
        if end:
            has_nl, bidx = _has_real_newline(source, tokens[end - 1].stop, token.offset, block_spans, bidx)
            if has_nl:
                if tokens[start].value == '#':
                    yield start, end
                start = end
    if tokens[start].value == '#':
        yield start, len(tokens)


def _pragma_payload_banned(tokens, defined_macros):
    """True when the body of `#pragma ...` or `__pragma(...)` is banned: optimize,
    banned comment(...), any alternatename literal, macro-expanded/parameter pragma head,
    or any head outside the known-safe C++/MSVC pragma allowlist."""
    if not tokens:
        return False
    if _has_alternatename_literal(tokens):
        return True
    head_tok = tokens[0]
    if head_tok.kind != "word":
        return True
    head = head_tok.value
    rest = tokens[1:]
    if head == "optimize":
        return True
    if head == "comment":
        return _comment_args_banned(rest)
    if head in defined_macros or head.casefold() not in _SAFE_PRAGMAS:
        return True
    return False


def _directive_macro_params(tokens):
    """For a `#define NAME(p1, p2, ...) ...` directive's token slice, return the set of parameter names."""
    if len(tokens) < 4 or tokens[1].value != "define" or tokens[2].kind != "word":
        return set()
    # Function-like macro requires `(` immediately adjacent to the macro name (no whitespace).
    if tokens[3].value != "(" or tokens[3].offset != tokens[2].stop:
        return set()
    params = set()
    for tok in tokens[4:]:
        if tok.value == ")":
            break
        if tok.kind == "word":
            params.add(tok.value)
    return params


@lru_cache(maxsize=32)
def source_forms(text):
    # VC7.1 predates raw string literals. Strip UTF-8 BOM and parse ordinary string grammar.
    normalized = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    source = Source(normalized, raw_strings=False)
    alias = False
    # source.logical has already resolved trigraphs and backslash-newline splices (including spaces).
    logical_cf = source.logical.casefold()
    if "pragma" in logical_cf:
        directives = list(_logical_directives(source))
        defined_macros = {
            source.tokens[start + 2].value
            for start, end in directives
            if end - start >= 3 and source.tokens[start + 1].value == "define" and source.tokens[start + 2].kind == "word"
        }
        token_macro_params = {}
        for start, end in directives:
            tokens = source.tokens[start:end]
            if len(tokens) >= 3 and tokens[1].value == "pragma":
                if _pragma_payload_banned(tokens[2:], defined_macros):
                    alias = True
                    break
            elif len(tokens) >= 4 and tokens[1].value == "define":
                mp = _directive_macro_params(tokens)
                if mp:
                    for idx in range(start, end):
                        token_macro_params[idx] = mp
        if not alias and "__pragma" in logical_cf:
            # Catch MSVC __pragma(...) without token-count caps; refuse aliasing __pragma itself
            # (e.g. `#define P __pragma`) or substituting enclosing macro parameters inside __pragma(...).
            toks = source.tokens
            n_toks = len(toks)
            for i, tok in enumerate(toks):
                if tok.kind == "word" and tok.value == "__pragma":
                    if i + 1 >= n_toks or toks[i + 1].value != "(":
                        alias = True
                        break
                    depth = 0
                    inner = []
                    for j in range(i + 1, n_toks):
                        val = toks[j].value
                        if val == "(":
                            if depth > 0:
                                inner.append(toks[j])
                            depth += 1
                        elif val == ")":
                            depth -= 1
                            if depth <= 0:
                                break
                            inner.append(toks[j])
                        elif depth > 0:
                            inner.append(toks[j])
                        else:
                            break
                    enclosing = token_macro_params.get(i)
                    if enclosing and any((t.kind == "word" and t.value in enclosing) or t.value == "##" for t in inner):
                        alias = True
                        break
                    if _pragma_payload_banned(inner, defined_macros):
                        alias = True
                        break
    # Retain only the compact view, never the token arrays or comments.
    return source.code, alias


def code_only(text):
    return source_forms(text)[0]


def banned(text, pattern):
    code, alias = source_forms(text)
    return alias or bool(pattern.search(code))
