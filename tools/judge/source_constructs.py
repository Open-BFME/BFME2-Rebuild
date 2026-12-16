"""Match source rules against C++ tokens, keeping semantic pragma operands.

Every finding is one occurrence with a line-independent semantic key; judge.py turns occurrences into
`phrase: digest#ordinal` gate strings (gate_strings). This module imports only the shared lexer tools/gates/cpp.py."""
from functools import lru_cache
import hashlib
import json
import re
from pathlib import Path
import sys

_GATES = str(Path(__file__).resolve().parents[1] / "gates")
if _GATES not in sys.path:
    sys.path.append(_GATES)
from cpp import Source, matching

_C_ESCAPE = re.compile(r'\\([0-7]{1,3}|x[0-9A-Fa-f]+|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|.)')
_SIMPLE_ESC = {'a': '\a', 'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t', 'v': '\v', '\\': '\\', "'": "'", '"': '"', '?': '?'}
# exestr places text in the object; it is not benign.
_BENIGN_COMMENT_KINDS = frozenset({'lib', 'compiler', 'user'})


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


# VC7.1 pragmas that neither move code nor change its generation, layout or section placement. Everything else
# (optimize, code_seg, data_seg, section, inline_depth, auto_inline, vtordisp, ...) is a code-shaping control.
_SAFE_PRAGMAS = frozenset({
    'alias', 'clang', 'comment', 'component', 'conform', 'deprecated',
    'detect_mismatch', 'endregion', 'function', 'gcc', 'hdrstop', 'ident', 'include_alias', 'init_seg',
    'intrinsic', 'managed', 'map', 'message', 'omp', 'once', 'pack', 'pop_macro',
    'push_macro', 'region', 'setlocale', 'stdc', 'suppress_init_code', 'system_header', 'unmanaged',
    'unused', 'warning',
})

# The owner-facing reasons of ci/managed-check/reporting.py GATES, in its order. Every gate string the judge
# produces starts with one of them (the judge never imports ci/managed-check; a unit test pins the copy).
GATE_PHRASES = (
    "duplicate class:", "Draft header re-added:", "removes the declaration", "FUNCTION annotations changed",
    "wrong reference", "inline assembly", "shortcut", "generator-owned", "new header named like",
    "duplicate definitions", "lost proven reference", "lost MATCH (WRONG_REFERENCE)", "adds a body judged PARTIAL",
    "defines the placeholder type", "class/struct with a body defined in a .cpp", "banned construct",
    "removed map-owned row",
)
BANNED = "banned construct"
SHORTCUT = "shortcut"
CLASS_IN_CPP = "class/struct with a body defined in a .cpp"

# Microsoft keywords that emit or shape code directly. Each spelling VC7.1 accepts (one or two underscores).
BANNED_KEYWORDS = frozenset({
    "_asm", "__asm", "_emit", "__emit", "__if_exists", "__if_not_exists", "__identifier",
    *(prefix + kind + "_inheritance" for prefix in ("_", "__") for kind in ("single", "multiple", "virtual")),
})
SHORTCUT_KEYWORDS = frozenset({"_assume", "__assume"})
DECLSPEC_KEYWORDS = frozenset({"_declspec", "__declspec"})
# Positive __declspec allowlist; uuid takes exactly one string literal, the others take no operand.
DECLSPEC_ALLOWED = frozenset({"noreturn", "uuid", "dllimport", "nothrow", "dllexport"})
# Specifiers retail source carried before the allowlist, by (path, specifier) -> max grandfathered count per file.
DECLSPEC_GRANDFATHERED = {
    ("src/Code/GameEngine/Source/GameLogic/SkirmishAI/SkirmishAI.cpp", "noinline"): 2,
    ("src/gamespy-sdk/GameSpy/serverbrowsing/sb_server.c", "thread"): 1,
}
VENDORED_TU = re.compile(r'^src/[A-Za-z][A-Za-z0-9_.+]*-[0-9][A-Za-z0-9_.]*/')
_ALTERNATENAME = re.compile(r"alternatename", re.I)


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
    if head in defined_macros:
        return True
    if head == "optimize":
        return True
    if head == "comment":
        return _comment_args_banned(rest)
    return head.casefold() not in _SAFE_PRAGMAS


@lru_cache(maxsize=64)
def _source(text):
    # VC7.1 predates raw string literals. Strip UTF-8 BOM and parse ordinary string grammar.
    normalized = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    return Source(normalized, raw_strings=False)


def _directive_spans(source):
    """Logical directives after translation phase 3 (cpp.Source.directives())."""
    return tuple(source.directives())


def defined_macros(text):
    """Names every logical `#define` in TEXT defines."""
    source = _source(text)
    if "define" not in source.ordered:
        return frozenset()
    return frozenset(
        source.tokens[start + 2].value for start, end in _directive_spans(source)
        if end - start >= 3 and source.tokens[start + 1].value == "define" and source.tokens[start + 2].kind == "word")


def _key_text(tokens):
    return " ".join(t.value for t in tokens)


def pragma_findings(text, macros=frozenset()):
    """Every banned `#pragma` / `__pragma(...)` occurrence, as a line-independent key per occurrence."""
    source = _source(text)
    logical_cf = source.logical.casefold()
    if "pragma" not in logical_cf:
        return []
    directives = _directive_spans(source)
    defined = frozenset(defined_macros(text)) | frozenset(macros)
    found = []
    token_macro_params = {}
    for start, end in directives:
        tokens = source.tokens[start:end]
        if len(tokens) >= 2 and tokens[1].value == "pragma":
            if _pragma_payload_banned(tokens[2:], defined):
                found.append(("pragma", _key_text(tokens[2:])))
        elif len(tokens) >= 4 and tokens[1].value == "define":
            mp = _directive_macro_params(tokens)
            if mp:
                for idx in range(start, end):
                    token_macro_params[idx] = mp
    if "__pragma" in logical_cf:
        # MSVC __pragma(...) without token-count caps; refuse aliasing __pragma itself
        # (e.g. `#define P __pragma`) or substituting enclosing macro parameters inside __pragma(...).
        toks = source.tokens
        n_toks = len(toks)
        for i, tok in enumerate(toks):
            if tok.kind != "word" or tok.value != "__pragma":
                continue
            if i + 1 >= n_toks or toks[i + 1].value != "(":
                found.append(("__pragma", "alias"))
                continue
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
                found.append(("__pragma", _key_text(inner)))
            elif _pragma_payload_banned(inner, defined):
                found.append(("__pragma", _key_text(inner)))
    return found


def _directive_of(source):
    owner = {}
    for number, (start, end) in enumerate(_directive_spans(source)):
        for i in range(start, end):
            owner[i] = number
    return owner


def declspec_findings(text, path, macros=frozenset()):
    """Every `_declspec(...)` / `__declspec(...)` outside the positive allowlist, one key per occurrence.

    Allowed: noreturn, dllimport, nothrow and dllexport with no operand; uuid("...") with one string literal;
    the grandfathered (path, line, specifier) rows. Refused: any other or macro-named specifier, an operand on a
    non-uuid specifier, any other uuid form, an empty or unclosed list, and a directive inside the parentheses."""
    source = _source(text)
    if not any(v in DECLSPEC_KEYWORDS for v in source.ordered):
        return []
    defined = frozenset(defined_macros(text)) | frozenset(macros)
    toks = source.tokens
    values = source.ordered
    owner = _directive_of(source)
    token_macro_params = {}
    for start, end in _directive_spans(source):
        dtoks = toks[start:end]
        if len(dtoks) >= 4 and dtoks[1].value == "define":
            mp = _directive_macro_params(dtoks)
            if mp:
                for idx in range(start, end):
                    token_macro_params[idx] = mp
    found = []
    grandfathered_used = {}
    for i, tok in enumerate(toks):
        if tok.kind != "word" or tok.value not in DECLSPEC_KEYWORDS:
            continue
        if tok.value in defined:
            found.append(("declspec", tok.value, "macro"))
            continue
        if i + 1 >= len(toks) or values[i + 1] != "(":
            found.append(("declspec", tok.value, "no operand list"))
            continue
        close = matching(values, i + 1)
        if close is None:
            found.append(("declspec", _key_text(toks[i:i + 8]), "unclosed"))
            continue
        span = toks[i:close + 1]
        if len({owner.get(k) for k in range(i, close + 1)}) != 1:
            found.append(("declspec", _key_text(span), "directive inside"))
            continue
        enclosing = token_macro_params.get(i)
        if enclosing and any((t.kind == "word" and t.value in enclosing) or t.value == "##" for t in span[2:-1]):
            found.append(("declspec", _key_text(span), "macro parameter"))
            continue
        k, problems = i + 2, []
        if k == close:
            problems.append("empty")
        while k < close:
            word = toks[k]
            if word.kind != "word":
                problems.append("not a specifier")
                break
            name = word.value
            if name in defined:
                problems.append("macro specifier")
                break
            if name not in DECLSPEC_ALLOWED:
                limit = DECLSPEC_GRANDFATHERED.get((path, name), 0)
                used = grandfathered_used.get(name, 0)
                if used < limit:
                    grandfathered_used[name] = used + 1
                else:
                    problems.append("specifier outside the allowlist")
                    break
            k += 1
            if name == "uuid":
                if (k + 2 < close + 1 and values[k] == "(" and toks[k + 1].kind == "literal"
                        and toks[k + 1].value.startswith('"') and values[k + 2] == ")"):
                    k += 3
                else:
                    problems.append("uuid takes one string literal")
                    break
            elif k < close and values[k] == "(":
                problems.append("operand on " + name)
                break
        if problems:
            found.append(("declspec", _key_text(span), problems[0]))
    return found


def keyword_findings(text):
    """(phrase, keyword) for every banned or shortcut Microsoft keyword token in TEXT."""
    source = _source(text)
    out = []
    for tok in source.tokens:
        if tok.kind != "word":
            continue
        if tok.value in BANNED_KEYWORDS:
            out.append((BANNED, tok.value))
        elif tok.value in SHORTCUT_KEYWORDS:
            out.append((SHORTCUT, tok.value))
    return out


def class_in_cpp(text, tu):
    """Names of the class/struct types defined with a body in TEXT (a translation unit), one per definition.

    The same shape as the former line regex `^\\s*(class|struct)\\s+NAME\\s*(:[^;{]*)?\\{`, over tokens, so comments,
    string literals and directives never count. In a vendored library unit a type whose body opens inside a function
    body (or an initializer) is upstream's own local declaration and allowed."""
    source = _source(text)
    if "class" not in source.ordered and "struct" not in source.ordered:
        return []
    toks = source.tokens
    values = source.ordered
    hidden = {i for start, end in _directive_spans(source) for i in range(start, end)}
    vendored = bool(VENDORED_TU.match(tu))
    # Brace kinds: 'ns' (namespace, extern "C"), 'type' (class/struct/union/enum), 'code' (anything else).
    stack, inside_code, last = [], {}, 0
    for i, value in enumerate(values):
        if i in hidden:
            continue
        if value == "{":
            head = [values[k] for k in range(last, i) if k not in hidden]
            if "namespace" in head or (len(head) >= 2 and head[-2] == "extern" and head[-1] == '"C"'):
                kind = "ns"
            else:
                kw = max((n for n, v in enumerate(head) if v in ("class", "struct", "union", "enum")), default=None)
                kind = "type" if kw is not None and "(" not in head[kw:] and ")" not in head[kw:] else "code"
            inside_code[i] = "code" in stack
            stack.append(kind)
            last = i + 1
        elif value == "}":
            if stack:
                stack.pop()
            last = i + 1
        elif value == ";":
            last = i + 1
    hits = []
    is_cpp = tu.lower().endswith(".cpp")
    for i, tok in enumerate(toks):
        if tok.value not in ("class", "struct") or tok.kind != "word" or i in hidden:
            continue
        if not is_cpp and i and toks[i - 1].end_line >= tok.line:
            continue
        if i + 2 >= len(toks) or toks[i + 1].kind != "word" or (i + 1) in hidden:
            continue
        k = i + 2
        brace = None
        if values[k] == "{":
            brace = k
        elif values[k] == ":":
            while k < len(values) and values[k] not in (";", "{"):
                k += 1
            if k < len(values) and values[k] == "{":
                brace = k
        if brace is None:
            continue
        if vendored and inside_code.get(brace, False):
            continue
        hits.append(toks[i + 1].value)
    return hits


def scan(text, label, *, macros=frozenset()):
    """Every source-policy occurrence in TEXT (already stripped of its inline-assembly allowances), as
    (gate phrase, semantic key) pairs. LABEL names the file; MACROS are the macro names #defined anywhere in the
    translation unit and its repository headers, so a macro from one file never renames a control in another."""
    out = []
    for kind, payload in pragma_findings(text, macros):
        out.append((BANNED, (label, kind, payload)))
    for item in declspec_findings(text, label, macros):
        out.append((BANNED, (label,) + item))
    for phrase, word in keyword_findings(text):
        out.append((phrase, (label, "keyword", word)))
    code = _source(text).code
    for m in _ALTERNATENAME.finditer(code):
        out.append((BANNED, (label, "alternatename", m.group(0).casefold())))
    return out


def gate_digest(key):
    payload = json.dumps(key, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str)
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def gate_strings(occurrences):
    """`phrase: digest16#ordinal` for each (phrase, semantic key) occurrence, in producer order. Identical keys
    count up (1 -> 2 on a second identical construct); the key never holds a line number, so moving a construct
    keeps its string."""
    seen, out = {}, []
    for phrase, key in occurrences:
        if phrase not in GATE_PHRASES:
            raise ValueError("gate phrase outside reporting.GATES: %r" % (phrase,))
        digest = gate_digest(key)[:16]
        n = seen[(phrase, digest)] = seen.get((phrase, digest), 0) + 1
        out.append("%s: %s#%d" % (phrase, digest, n))
    return out


def source_forms(text):
    """(comment/literal-masked code, any banned pragma) for TEXT; kept for older callers."""
    return _source(text).code, bool(pragma_findings(text))


def code_only(text):
    return _source(text).code


def banned(text, pattern):
    code, alias = source_forms(text)
    return alias or bool(pattern.search(code))
