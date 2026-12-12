"""Conservative include operands shared by hosted intake and local navigation."""
import re

from pool_protocol import DIRECTIVE
from cpp import TRIGRAPH


INCLUDE_HINT = re.compile(r"\binclude\b[^\n]*")
INCLUDE_DIGRAPH = re.compile(r"^([ \t]*)%:")
# VC7.1 reads a literal header even when trailing tokens cause warning C4067.
# Keep the stricter full-operand check in compiler_source_problem for admissions.
INCLUDE_PREFIX = re.compile(r'\s*(?:"([^"]+)"|<([^>]+)>)')
INCLUDE_LINE = re.compile(r"^[^\S\n]*#[^\S\n]*include\b(.*)", re.M)
_B_INCLUDE_HASH = re.compile(rb"#[^\S\n]*include\b([^\n]*)")
# str.isspace includes these four ASCII separators which bytes.isspace omits.
_B_TEXT_SPACE = re.compile(rb"[\x1c-\x1f]")
_B_INCLUDE_PREFIX = re.compile(rb'\s*(?:"([^"]+)"|<([^>]+)>)')
_B_TRIGRAPH = re.compile(rb"\?\?[=/'()!<>-]")
_TRIGRAPH_SUB = re.compile(r"\?\?([=/'()!<>-])")
# Match only comments, string/char literals, and digit-separated numbers so
# _token_includes skips identifiers and punctuation in C instead of Python.
_COMMENT_OR_LITERAL = re.compile(
    r"(?P<comment>//[^\n]*|/\*[\s\S]*?(?:\*/|\Z))"
    r'|"(?:\\.|[^"\\\n])*(?:"|(?=\n|\Z))'
    r"|'(?:\\.|[^'\\\n])*(?:'|(?=\n|\Z))"
    r"|(?:(?<!\w)\d|\.\d)(?:[\w.]|(?<=[eEpP])[+-])*\x27(?=\w)(?:[\w.]|\x27(?=\w)|(?<=[eEpP])[+-])*"
)


def _includes(raw):
    # Without line splices, every include directive contains contiguous ASCII
    # "include", so we can slice to the last such line before decoding.
    has_cr = b"\r" in raw
    has_splice = (
        (b"\\" in raw and (b"\\\n" in raw or (has_cr and b"\\\r" in raw)))
        or (b"?" in raw and b"??/" in raw)
    )
    if not has_splice:
        last_word = raw.rfind(b"include")
        if last_word < 0:
            return ()
        end = raw.find(b"\n", last_word)
        if has_cr:
            end_r = raw.find(b"\r", last_word)
            if end_r >= 0 and (end < 0 or end_r < end):
                end = end_r
        prefix_b = raw if end < 0 else raw[:end]
        if prefix_b.startswith(b"\xef\xbb\xbf"):
            prefix_b = prefix_b[3:]
        if b"#" not in prefix_b and b"%:" not in prefix_b and not (b"?" in prefix_b and b"??=" in prefix_b):
            return ()
        if b"/*" not in prefix_b and b"%:" not in prefix_b and not (b"?" in prefix_b and _B_TRIGRAPH.search(prefix_b)):
            if has_cr and b"\r" in prefix_b:
                prefix_b = prefix_b.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
            if prefix_b.isascii() and not _B_TEXT_SPACE.search(prefix_b):
                names = []
                for directive in _B_INCLUDE_HASH.finditer(prefix_b):
                    start = directive.start()
                    if start > 0 and prefix_b[start - 1] != 10:
                        newline = prefix_b.rfind(b"\n", 0, start)
                        if prefix_b[newline + 1:start].strip():
                            continue
                    operand = _B_INCLUDE_PREFIX.match(directive[1])
                    if operand and b"//" in operand[0]:
                        break
                    if operand:
                        names.append((operand[1] or operand[2]).decode("ascii").replace("\\", "/").lower())
                    else:
                        names.append(None)
                else:
                    return tuple(names)
            else:
                prefix = prefix_b.decode("utf-8", "replace")
                names = []
                for directive in INCLUDE_LINE.finditer(prefix):
                    operand = INCLUDE_PREFIX.match(directive[1])
                    if operand and "//" in operand[0]:
                        break
                    names.append((operand[1] or operand[2]).replace("\\", "/").casefold() if operand else None)
                else:
                    return tuple(names)
        text = raw.decode("utf-8-sig", "replace")
        if has_cr:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        if "??" in text:
            text = _TRIGRAPH_SUB.sub(lambda match: TRIGRAPH[match[1]], text)
        return _token_includes(text)

    if b"#" not in raw and b"??=" not in raw and b"%:" not in raw:
        return ()
    text = raw.decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n")
    text = _TRIGRAPH_SUB.sub(lambda match: TRIGRAPH[match[1]], text) if "??" in text else text
    # VC7.1 only continues a line at an immediate backslash-newline. Splicing
    # through spaces can turn the next directive into part of a line comment.
    text = text.replace("\\\n", "")
    last_word = text.rfind("include")
    if last_word < 0:
        return ()
    # With no block comments, no earlier line can change the directive
    # prefix. A line comment inside an operand can still change its meaning
    # (e.g. an angle include), so leave that case to the token scanner.
    end = text.find("\n", last_word)
    prefix = text if end < 0 else text[:end]
    if "/*" not in prefix and "%:" not in prefix:
        names = []
        for directive in INCLUDE_LINE.finditer(prefix):
            operand = INCLUDE_PREFIX.match(directive[1])
            if operand and "//" in operand[0]:
                break
            names.append((operand[1] or operand[2]).replace("\\", "/").casefold() if operand else None)
        else:
            return tuple(names)

    return _token_includes(text)


def _token_includes(text):
    # Find a conservative upper bound on logical directives. A block comment
    # can span physical lines before or after the include word.
    last = 0
    for hint in INCLUDE_HINT.finditer(text):
        last = hint.end()
    if not last:
        return ()
    parts, previous, position = [], 0, 0
    while position < last and (match := _COMMENT_OR_LITERAL.search(text, position)):
        start, end = match.span()
        if start >= last:
            break
        if match.lastgroup == "comment":
            parts.extend((text[previous:start], " "))
            previous = end
            if end > last:
                newline = text.find("\n", end)
                last = len(text) if newline < 0 else newline
        position = end
    parts.append(text[previous:last])
    names = []
    for line in "".join(parts).split("\n"):
        if "include" not in line:
            continue
        directive = DIRECTIVE.fullmatch(INCLUDE_DIGRAPH.sub(r"\1#", line, count=1))
        if directive and directive[1] == "include":
            operand = INCLUDE_PREFIX.match(directive[2])
            if operand:
                names.append((operand[1] or operand[2]).replace("\\", "/").casefold())
            else:
                names.append(None)
    return tuple(names)
