"""Compiler input checks shared by the two native caches."""
import hashlib
import json
from pathlib import Path
import re


_CLOCKS = (b"__DATE__", b"__TIME__", b"__TIMESTAMP__")
_PARTS = frozenset(word[i:j] for word in _CLOCKS for i in range(len(word)) for j in range(i + 1, len(word) + 1))
_IDENTIFIER = re.compile(rb"[A-Za-z_][A-Za-z_0-9]*")
_VOLATILE = re.compile(rb"\b__(?:DATE|TIME|TIMESTAMP)__\b|^\s*#\s*import\b", re.M)
_NON_CODE = re.compile(
    rb"""//[^\r\n]*|/\*.*?\*/|"(?:\\[^\r\n]|[^\\\r\n"])*"|'(?:\\[^\r\n]|[^\\\r\n'])*'|["']""",
    re.S,
)
_FACTS = {}
_LITERAL_ONLY = {}


def fold_name(name):
    """Match the target's case-insensitive paths and trailing dot/space rules."""
    return name.casefold().rstrip(" .")


_INCLUDES = re.compile(rb"#[ \t\v\f]*(/\*|include\b[^\r\n]*)")
_LITERAL = re.compile(rb'include\s*(?:"([^"]+)"|<([^>]+)>)')


def _literal_check(text):
    if b"#" not in text and b"??=" not in text and b"%:" not in text:
        return True
    if b"?" in text:
        text = text.replace(b"??=", b"#").replace(b"??/", b"\\")
    if b"%:" in text:
        text = text.replace(b"%:", b"#")
    if b"\\" in text:
        text = re.sub(rb"\\(?:\r\n?|\n)", b"", text)
    for match in _INCLUDES.finditer(text):
        literal = _LITERAL.match(match[1])
        if not literal or b"~" in (literal[1] or literal[2]):
            return False
    return True


def literal_includes_one(text, digest=None):
    """Content-addressed literal-include check for one input byte buffer."""
    key = hashlib.sha256(text).digest() if digest is None else digest
    try:
        return _LITERAL_ONLY[key]
    except KeyError:
        if len(_LITERAL_ONLY) >= 8192:
            _LITERAL_ONLY.clear()
        result = _literal_check(text)
        _LITERAL_ONLY[key] = result
        return result


def literal_includes_only(contents):
    """Narrow path invalidation only for simple literal operands.

    For a computed name, comment inside a directive, or short DOS name, a
    newly added header with a different basename can affect resolution.
    False positives here expand the key to the complete source namespace.
    """
    for text in contents:
        if not literal_includes_one(text):
            return False
    return True


def capture_agrees(capture, headers):
    """Compare the paths recorded by showIncludes and the compiler receipt.

    Repeated include events are legitimate. Each distinct path must have
    exactly the spelling used by its compiler receipt.
    """
    return (isinstance(capture, list) and isinstance(headers, dict)
            and all(isinstance(path, str) and path and "\0" not in path
                    and not path.startswith("!UNRESOLVED! ") for path in capture)
            and set(capture) == headers.keys())


def receipt_agrees(obj, headers):
    try:
        capture = json.loads(Path(obj).with_suffix(".obj.includes.json").read_bytes())
    except (OSError, ValueError):
        return False
    return capture_agrees(capture, headers)


# A common false dependency combines the DATE typedef, STLport's __ prefix
# and the SDK's handle declaration suffix. To reach a clock the last paste
# would have to create DATE__, TIME__ or TIMESTAMP__, or add __ to a prefix.
# Prove that impossible only for a closed set of literal paste operators.
# Any generic paste, unknown handle use or possible argument rebinding keeps
# the conservative whole-input fragment test.
_DEFINE = re.compile(rb"^[ \t\v\f]*#[ \t\v\f]*define\s+(\w+)", re.M)
_HANDLE = re.compile(rb"\bDECLARE_HANDLE\b")
_CALL = re.compile(rb"DECLARE_HANDLE\s*\(\s*([A-Za-z_]\w*)\s*\)\s*;?")
_MACRO = re.compile(rb"#\s*define\s+(\w+)(?:\(([\w,\s]*)\))?\s+(.+)")
_TOKENS = re.compile(rb"##|[a-zA-Z_]\w*|[0-9]+|\S")
_ENDS = frozenset(clock[2:] for clock in _CLOCKS)


def _restricted_pastes(text):
    """Return literal handle operands or None if a free paste could be reached."""
    if b"##" not in text and b"DECLARE_HANDLE" not in text:
        return ()
    args = set()
    for line in text.splitlines():
        if b"##" not in line and not _HANDLE.search(line):
            continue
        line = line.strip()
        call = _CALL.fullmatch(line)
        if call:
            arg = call[1]
            if arg in _PARTS:
                return None
            args.add(arg)
            continue
        macro = _MACRO.fullmatch(line)
        if not macro:
            return None
        name, params, body = macro.groups()
        if _HANDLE.search(body) or _HANDLE.search(params or b""):
            return None
        tokens = _TOKENS.findall(body)
        if name == b"DECLARE_HANDLE":
            if params != b"name" or tokens not in (
                b"typedef HANDLE name".split(),
                b"struct name ## __ { int unused ; } ; typedef struct name ## __ * name".split(),
            ):
                return None
            continue
        parameters = set(_IDENTIFIER.findall(params or b""))
        for i, token in enumerate(tokens):
            if token != b"##":
                continue
            if i == 0 or i+1 == len(tokens):
                return None
            left, right = tokens[i-1], tokens[i+1]
            # An exception constant keeps the literal EXCEPTION_ prefix.
            # Parameter names of the same spelling can be rebound.
            if (left in (b"__", b"L", b"LP", b"LPLP", b"/", b"EXCEPTION_") and left not in parameters
                    or right in (b"Vtbl", b"Ptr", b"0000") and right not in parameters):
                continue
            return None
    return tuple(args)


def _fixed_operands(inputs, parts, options):
    if _ENDS.intersection(parts) or b"##" in options or b"DECLARE_HANDLE" in options:
        return False
    handles = set()
    for facts in inputs:
        if facts[2] is None:
            return False
        handles.update(facts[2])
    # VC7 can expand a macro supplied as an argument. An SDK handle whose
    # token could be supplied by any definition or compiler option is unknown.
    return (not any(name in options for name in handles)
            and all(handles.isdisjoint(facts[3]) for facts in inputs))


def _documentation_pastes(text, removed):
    """Account for ## in ASCII block documentation on separate lines.

    After line splicing, accept only interior lines starting with a literal
    star. The line cannot start a directive and hashes in a comment are inert.
    Keep the conservative result for quotes, nested openers and inline text.
    """
    if not text.isascii() or removed <= 0:
        return False
    for match in _NON_CODE.finditer(text):
        block = match[0]
        if b"##" not in block:
            continue
        if not block.startswith(b"/*") or b"/*" in block[2:]:
            return False
        lines = block.split(b"\n")
        if b"##" in lines[0] or b"##" in lines[-1]:
            return False
        for line in lines[1:-1]:
            if b"##" in line:
                if not line.lstrip(b" \t").startswith(b"*"):
                    return False
                removed -= line.count(b"##")
    return removed == 0


def _translated(text):
    # Translate and splice before identifying comments or testing for pastes.
    if b"??=" in text:
        text = text.replace(b"??=", b"#")
    if b"??/" in text:
        text = text.replace(b"??/", b"\\")
    if b"%:" in text:
        text = text.replace(b"%:", b"#")
    if b"\\\n" in text or b"\\\r" in text:
        text = re.sub(rb"\\(?:\r\n?|\n)", b"", text)
    if b"\\u" in text or b"\\U" in text:
        # Reinterpreting a comment escape as syntax can hide another line's
        # paste or import. Only translate simple identifier characters.
        structural = False

        def universal(match):
            nonlocal structural
            value = int(match[1] or match[2], 16)
            if value < 128:
                if value in b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_":
                    return bytes([value])
                structural = True
            return match[0]
        text = re.sub(rb"\\(?:u([0-9A-Fa-f]{4})|U([0-9A-Fa-f]{8}))", universal, text)
        if structural:
            return None
    if text.startswith(b"\xef\xbb\xbf"):
        text = text[3:]
    return None if b"\0" in text else text


def request_volatile(source, digest, options):
    """Fast single-source preflight. Store checks all headers together as before."""
    text = _translated(source)
    flags = _facts(options, True)
    if text is None or flags is None:
        return True
    # Removing comments and literals only inserts spaces. It cannot introduce
    # a clock identifier or "import" absent from the translated source. Token
    # pastes in either input still require the full cross-input analysis.
    if not flags[0] and b"##" not in text and b"import" not in text and not any(w in text for w in _CLOCKS):
        return False
    return bool(volatile_reason_facts([input_facts(source, digest)], options))


def _fragments(text, options):
    text = _translated(text)
    if text is None or _VOLATILE.search(text):
        return None
    paste = b"##" in text
    if not options:
        # Do not merge tokens on opposite sides of a comment. A literal
        # cannot supply an identifier fragment to ##. Preserve tokens in
        # ambiguous input (including a multibyte trail byte before a quote).
        ambiguous = False

        def trivia(match):
            nonlocal ambiguous
            if len(match[0]) == 1:
                ambiguous = True
            return b" "

        cleaned = _NON_CODE.sub(trivia, text)
        if _VOLATILE.search(cleaned) or re.search(rb"#\s*import\b", cleaned):
            return None
        if not ambiguous and not re.search(rb"[\x80-\xff][\\\"']", text):
            if paste:
                removed = text.count(b"##") - cleaned.count(b"##")
                if removed and not _documentation_pastes(text, removed):
                    ambiguous = True
            text = cleaned
    fixed = None if (options and paste or not options and ambiguous) else _restricted_pastes(text)
    return paste, _PARTS.intersection(_IDENTIFIER.findall(text)), fixed, frozenset(_DEFINE.findall(text))


def _facts(data, options, digest=None):
    key = (hashlib.sha256(data).digest() if digest is None else digest, options)
    try:
        return _FACTS[key]
    except KeyError:
        if len(_FACTS) >= 8192:
            _FACTS.clear()
        result = _fragments(data, options)
        _FACTS[key] = result
        return result


def input_facts(data, digest=None):
    """Content-addressed volatility facts for one source or header byte buffer."""
    return _facts(data, False, digest)


def volatile_reason_facts(inputs, options=b""):
    """Evaluate volatility from pre-extracted per-input facts without re-hashing."""
    parts = set()
    paste = False
    for facts in inputs:
        if facts is None:
            return "volatile builtin, import or unsupported compiler input"
        paste |= facts[0]
        parts.update(facts[1])
    option_paste = False
    if options:
        facts = _facts(options, True)
        if facts is None:
            return "volatile compiler option"
        option_paste = facts[0]
        paste |= option_paste
        parts.update(facts[1])
    if paste:
        for word in _CLOCKS:
            ends = {0}
            for i in range(len(word)):
                if i in ends:
                    ends.update(j for j in range(i + 1, len(word) + 1) if word[i:j] in parts)
            if len(word) in ends:
                if not option_paste and _fixed_operands(inputs, parts, options):
                    return None
                return "token paste can construct an implicit clock builtin"
    return None


def volatile_reason(contents, options=b""):
    """Reject implicit clocks assembled from source, header and flag tokens."""
    return volatile_reason_facts([input_facts(data) for data in contents], options)
