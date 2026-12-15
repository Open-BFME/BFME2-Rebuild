"""Data validation shared by the dedicated compiler and the trusted receiver."""
import base64
import binascii
import hashlib
import json
import re
import struct
import zlib
from pathlib import Path, PurePosixPath
import sys

sys.path.append(str(Path(__file__).resolve().parents[2] / "tools" / "gates"))
sys.path.append(str(Path(__file__).resolve().parents[2] / "tools" / "judge"))
from cpp import Source, matching

MAX_OBJECT = 16 * 1024**2
MAX_DIAGNOSTICS = 2048
MAX_FILES = 20_000
MAX_SOURCE = 64 * 1024**2
MAX_FILE = 1024**2
MAX_SOURCE_ENVELOPE = 92 * 1024**2
VERSION = 1
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_+.-]{0,95}\Z")
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM\d|LPT\d)(?:\.|$)", re.I)
DIRECTIVE = re.compile(r"^\s*#\s*(\w+)(.*)$")
INCLUDE = re.compile(r'''\s*(?:"([^"]+)"|<([^>]+)>)\s*\Z''')
LOCAL_PRAGMA = re.compile(r"\s*(?:once|pack\s*\([A-Za-z0-9_, \t-]*\)|"
                          r"warning\s*\([A-Za-z0-9_,:; \t-]*\))\s*\Z")
DIAGNOSTIC = re.compile(r"^(?:[\\/]?)([A-Za-z0-9_ ./+\\-]+)\((\d{1,8})\)\s*:\s*"
                        r"((?:fatal )?error|warning)\s+(C\d{4})\s*:\s*(.+)$", re.I)
# A backslash before trailing blanks: the compiler does not splice it, the lexer does.
# (Any ??/ is refused on its own below.)
SPACED_SPLICE = re.compile(r"\\[ \t]+$", re.M)
DIRECTIVE_NAME = re.compile(r"\s*([A-Za-z_]\w*)")
# Spellings with no occurrence in the tree, so a whole blob can refuse them.
BANNED_KEYWORDS = frozenset({
    "_assume", "__assume", "_forceinline", "_emit", "__emit", "__if_exists", "__if_not_exists", "__identifier",
    *(prefix + kind + "_inheritance" for prefix in ("_", "__") for kind in ("single", "multiple", "virtual")),
})
DECLSPECS = frozenset({"__declspec", "_declspec"})
# Every __declspec operand the tree spells. Path-aware rules decide where each may be added.
POOL_DECLSPEC = frozenset({"noreturn", "uuid", "dllimport", "nothrow", "dllexport", "noinline"})
DECLSPEC_SPECIFIER_NAMES = frozenset({
    "naked", "noinline", "dllexport", "dllimport", "selectany", "align", "allocate", "novtable", "nothrow",
    "thread", "deprecated", "uuid", "noreturn", "property", "restrict", "noalias", "safebuffers", "appdomain",
    "process",
})
PRAGMA_MACRO_NAMES = frozenset({
    "optimize", "comment", "inline_depth", "inline_recursion", "auto_inline", "code_seg", "data_seg", "bss_seg",
    "const_seg", "section", "init_seg", "intrinsic", "function", "check_stack", "pointers_to_members", "vtordisp",
    "runtime_checks", "strict_gs_check", "fenv_access", "float_control", "fp_contract", "once", "pack", "warning",
    "pragma",
})
NARROW_STRING = re.compile(r'"(?:\\.|[^"\\\n])*"')
IDENTIFIER = re.compile(r"[A-Za-z_]\w*\Z")


class ProtocolError(ValueError):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return base64.b64encode(data).decode("ascii")


def decode(text, limit):
    if not isinstance(text, str) or len(text) > 4 * ((limit + 2) // 3):
        raise ProtocolError("Invalid encoded artifact size.")
    try:
        data = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ProtocolError("Invalid encoded artifact.") from error
    if len(data) > limit:
        raise ProtocolError("Decoded artifact exceeds its size limit.")
    return data


def pack_sources(files):
    raw = json.dumps(files, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")
    if len(raw) > MAX_SOURCE_ENVELOPE:
        raise ProtocolError("Source projection envelope is too large.")
    return {"zlib": encode(zlib.compress(raw, 3)), "sha256": digest(raw)}


def unpack_sources(package):
    if not isinstance(package, dict) or set(package) != {"zlib", "sha256"}:
        raise ProtocolError("Invalid source projection envelope.")
    packed = decode(package["zlib"], MAX_SOURCE_ENVELOPE)
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(packed, MAX_SOURCE_ENVELOPE + 1)
    except zlib.error as error:
        raise ProtocolError("Invalid compressed source projection.") from error
    if (len(raw) > MAX_SOURCE_ENVELOPE or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
            or digest(raw) != package["sha256"]):
        raise ProtocolError("Incomplete, trailing or mismatched source projection.")
    return json.loads(raw)


def relative(path):
    return (isinstance(path, str) and 0 < len(path) <= 220
            and all(PART.fullmatch(p) and not p.endswith(".") and not DEVICE.match(p)
                    for p in path.split("/")))


def source_path(path):
    return (relative(path) and path.split("/")[0] in {"src", "include"}
            and PurePosixPath(path).suffix.lower() in {".c", ".cpp", ".h", ".hpp", ".hh", ".inl", ".inc", ".tbl"})


QUOTED_ABSOLUTE = re.compile(r"(['\"])(?:[A-Za-z]:[\\/]|\\\\|/)[^'\"\r\n]+\1")
ABSOLUTE_TOKEN = re.compile(r"(?<![\w./\\])(?:[A-Za-z]:[\\/]|\\\\|/)[^\s'\"<>()\[\],;]+")
MAX_DIAGNOSTIC_MESSAGE = 768


def diagnostic_message(value):
    """Keep portable compiler text and redact paths outside the submitted source."""
    if not isinstance(value, str):
        return ""
    message = "".join(c if c.isprintable() else " " for c in value.strip())
    message = QUOTED_ABSOLUTE.sub("[redacted path]", message)
    message = ABSOLUTE_TOKEN.sub("[redacted path]", message)
    encoded = message.encode("utf-8")
    if len(encoded) > MAX_DIAGNOSTIC_MESSAGE:
        return encoded[:MAX_DIAGNOSTIC_MESSAGE - 3].decode("utf-8", "ignore") + "..."
    return message


def safe_diagnostics(tu, output, allowed=()):
    """Keep located compiler text for approved paths, with bounded output."""
    result = []
    length = 0
    paths = {p.casefold(): p for p in (*allowed, tu)}
    for raw in output[:MAX_DIAGNOSTICS * 16].splitlines():
        match = DIAGNOSTIC.fullmatch(raw.strip())
        if not match:
            continue
        name, line, level, code, raw_message = match.groups()
        path = paths.get(name.replace("\\", "/").removeprefix("./").casefold())
        text = diagnostic_message(raw_message)
        if not path or not text or not 0 < int(line) < 10**7:
            continue
        entry = f"{path}({line}): {level.lower()} {code.upper()}: {text}"
        size = len(entry.encode("utf-8")) + 1
        if length + size > MAX_DIAGNOSTICS:
            break
        result.append(entry)
        length += size
        if len(result) == 8:
            break
    return "\n".join(result)


# Versioned diagnostic completeness metadata, returned only when a plan row asks for it ("diagnostic_summary": 1,
# used by the H5 retype counterfactual). The display text above stays bounded and unchanged.
SUMMARY_VERSION = 1
MAX_SUMMARY_ERRORS = 8
MAX_SUMMARY_MESSAGE = 160
ERROR_LIKE = re.compile(r"(?:^|[\s:])(?:fatal\s+)?error\s+[A-Z]{1,2}\d{1,5}\s*:", re.I)


def diagnostic_summary(tu, output, allowed, binding):
    """Count and classify every compiler error line of the whole output (before any display truncation).

    An error line is classified when it has an approved source path and an exact line; any other error-like line
    (a command-line error, an unapproved path, a missing location) is unclassified. Up to MAX_SUMMARY_ERRORS
    classified lines are kept as [path, line, code, message head]; all_error_lines_captured is true only when none
    was dropped. binding carries the request digest, deployed profile, unit, contract and source digest."""
    paths = {p.casefold(): p for p in (*allowed, tu)}
    total, unclassified, classified, entries = 0, 0, 0, []
    for raw in output.splitlines():
        text = raw.strip()
        if not ERROR_LIKE.search(text):
            continue
        total += 1
        match = DIAGNOSTIC.fullmatch(text)
        path = paths.get(match.group(1).replace("\\", "/").removeprefix("./").casefold()) if match else None
        if not match or "error" not in match.group(3).lower() or not path or not 0 < int(match.group(2)) < 10**7:
            unclassified += 1
            continue
        classified += 1
        if len(entries) < MAX_SUMMARY_ERRORS:
            message = diagnostic_message(match.group(5))
            entries.append([path, int(match.group(2)), match.group(4).upper(), message[:MAX_SUMMARY_MESSAGE]])
    return {"version": SUMMARY_VERSION, **binding, "total_error_count": total,
            "all_error_lines_captured": classified == len(entries), "unclassified_count": unclassified,
            "error_lines": entries}


def compiler_source_problem(data):
    """Identify an intake rule and its physical line in the submitted blob."""
    text = data.decode("utf-8-sig")
    if any(ord(c) < 32 and c not in "\n\r\t" for c in text):
        return "source-control-character", 1
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # VC++ 7.1 does not join a line ending in a backslash and blanks, but the shared
    # lexer would, hiding the next line in a comment or macro. Read each such line the
    # way the compiler does, as a line of its own; lengths and line numbers stay.
    text = SPACED_SPLICE.sub(lambda match: " " * len(match[0]), text)
    source = Source(text, translate_trigraphs=False, raw_strings=False)
    alternate = re.compile(r"\?\?[=/'()!<>-]|%:")
    match = alternate.search(source.code)
    if match:
        return "source-alternate-directive", source.line(match.start())

    # Trigraphs ordinarily translate before C++ tokens are recognized. Permit
    # opaque punctuation only when it leaves token kinds, nonliteral tokens,
    # directive structure, and physical lines identical. Retain the conservative
    # refusal for the backslash spelling, which can change quoting or line splices.
    if re.search(r"\?\?[=/'()!<>-]", text):
        if "??/" in text:
            return "source-alternate-directive", 1
        translated = Source(text, raw_strings=False)
        def shape(view):
            return ([(tok.kind, tok.line, tok.end_line, None if tok.kind == "literal" else tok.value)
                     for tok in view.tokens], tuple(view.directives()))
        if shape(source) != shape(translated):
            return "source-alternate-directive", 1
        for start, end in source.directives():
            if [t.value for t in source.tokens[start:end]] != [t.value for t in translated.tokens[start:end]]:
                return "source-alternate-directive", source.tokens[start].line

    # Preserve include and pragma operands for the old literal/path allowlist.
    # Comment spans come from the same token stream as the alternate check.
    for number, name, arguments, split in _logical_directives(source):
        if split:
            return "source-alternate-directive", number
        if name == "include":
            found = INCLUDE.fullmatch(arguments)
            path = (found[1] or found[2]).replace("\\", "/") if found else ""
            if not relative(path):
                return "source-include", number
            if PurePosixPath(path).suffix.casefold() in {".rc", ".res"}:
                return "source-resource", number
        elif name == "pragma":
            if not LOCAL_PRAGMA.fullmatch(arguments):
                return "source-pragma", number
        elif name not in {"if", "ifdef", "ifndef", "else", "elif", "endif", "define", "undef", "error"}:
            return "source-directive", number
        elif name in {"define", "undef"}:
            macro = DIRECTIVE_NAME.match(arguments)
            if macro and macro[1] in DECLSPEC_SPECIFIER_NAMES | PRAGMA_MACRO_NAMES:
                return "source-directive", number
    for token in source.tokens:
        if token.kind == "word" and token.value in {"__pragma", "_Pragma"}:
            return "source-inline-pragma", token.line
    owner = [-1] * len(source.tokens)
    values = source.ordered
    define_params = {}
    for start, end in source.directives():
        owner[start:end] = [start] * (end - start)
        if (end - start >= 4 and values[start + 1] == "define" and values[start + 3] == "("
                and source.tokens[start + 2].stop == source.tokens[start + 3].offset):
            pclose = matching(values, start + 3)
            if pclose is not None and pclose < end:
                params = frozenset(
                    source.tokens[k].value for k in range(start + 4, pclose)
                    if source.tokens[k].kind == "word"
                )
                if params:
                    for k in range(pclose + 1, end):
                        define_params[k] = params
    for index, token in enumerate(source.tokens):
        if token.kind != "word":
            continue
        if token.value in BANNED_KEYWORDS:
            return "source-construct", token.line
        if token.value in DECLSPECS and not _declspec_valid(values, owner, index, define_params.get(index)):
            return "source-construct", token.line
    return None


def _logical_directives(source):
    """Yield (physical line, name, operand text, split) for each directive after translation phase 3.

    Each comment counts as spaces, and a newline inside a block comment does not end
    the logical line, so `/*\\n*/ #pragma` is a directive on the `#` token's physical
    line. A multi-line block comment after the `#` splits one directive across
    physical lines (`#/*\\n*/pragma`); SPLIT reports that.
    """
    text = source.logical
    pieces, previous, multi = [], 0, []
    for comment in source.comments:
        pieces.extend((text[previous:comment.offset], re.sub(r"[^\n]", " ", comment.value)))
        if comment.kind == "block" and "\n" in comment.value:
            multi.append(comment)
            pieces[-1] = " " * len(comment.value)
        previous = comment.stop
    pieces.append(text[previous:])
    masked = "".join(pieces)
    offset = 0
    for line in masked.split("\n"):
        match = DIRECTIVE.fullmatch(line)
        if match:
            hash_at = offset + line.index("#")
            stop = offset + len(line)
            split = any(hash_at < comment.offset < stop for comment in multi)
            name, arguments = match.groups()
            yield source.line(offset + match.start(1)), name, arguments, split
        offset += len(line) + 1


def _declspec_valid(values, owner, index, enclosing=None):
    """A __declspec whose operand closes within its own line or directive and names known specifiers.

    Every specifier takes no operand except uuid, which takes exactly one narrow string literal.
    Any specifier shadowed by an enclosing function-like macro parameter or token-paste is refused.
    """
    opening = index + 1
    if values[opening:opening + 1] != ("(",):
        return False
    close = matching(values, opening)
    if close is None or any(owner[k] != owner[index] for k in range(opening, close + 1)):
        return False
    if enclosing and any(
            (IDENTIFIER.fullmatch(values[k]) and values[k] in enclosing) or values[k] == "##"
            for k in range(opening + 1, close)):
        return False
    cursor = opening + 1
    while cursor < close:
        name = values[cursor]
        if name == ",":
            cursor += 1
            continue
        if not IDENTIFIER.fullmatch(name) or name not in POOL_DECLSPEC:
            return False
        if name == "uuid":
            if (values[cursor + 1:cursor + 2] != ("(",) or values[cursor + 3:cursor + 4] != (")",)
                    or cursor + 3 >= close or not NARROW_STRING.fullmatch(values[cursor + 2])):
                return False
            cursor += 4
        elif values[cursor + 1:cursor + 2] == ("(",):
            return False
        else:
            cursor += 1
    return True


# The canary's second validation only needs a truth value.
contributed_source_problem = compiler_source_problem


def check_object(data):
    """Check the bounds of raw x86 COFF before offering it to the installed parser."""
    if not isinstance(data, bytes) or not 20 <= len(data) <= MAX_OBJECT:
        raise ProtocolError("Invalid object size.")
    machine, sections, _, symbols_at, symbols, optional, _ = struct.unpack_from("<HHLLLHH", data)
    section_end = 20 + sections * 40
    if machine != 0x14C or not 0 < sections <= 4096 or optional or section_end > len(data):
        raise ProtocolError("Only bounded 32-bit x86 COFF objects are accepted.")
    if not section_end <= symbols_at <= len(data) or not 0 < symbols <= 250_000:
        raise ProtocolError("Invalid COFF symbol table.")
    strings_at = symbols_at + symbols * 18
    if strings_at + 4 > len(data):
        raise ProtocolError("Incomplete COFF symbol table.")
    size, = struct.unpack_from("<L", data, strings_at)
    if size < 4 or size != len(data) - strings_at:
        raise ProtocolError("Invalid COFF string table.")
    extents = []
    for section in range(sections):
        fields = struct.unpack_from("<8sLLLLLLHHL", data, 20 + section * 40)
        _, _, _, raw_size, raw_at, rel_at, lines_at, rel_count, lines, flags = fields
        if raw_size > MAX_OBJECT:
            raise ProtocolError("COFF declared section size is too large.")
        extents.append(raw_size)
        if raw_size and (raw_at or not flags & 0x80) and not (
                section_end <= raw_at and raw_at + raw_size <= symbols_at):
            raise ProtocolError("Invalid COFF section payload.")
        if flags & 0x01000000:
            if rel_count != 0xFFFF or not section_end <= rel_at <= symbols_at - 10:
                raise ProtocolError("Invalid COFF relocation overflow record.")
            rel_count, = struct.unpack_from("<L", data, rel_at)
        if rel_count and not (section_end <= rel_at and rel_at + 10 * rel_count <= symbols_at):
            raise ProtocolError("Invalid COFF relocation table.")
        # The first entry of an overflow table is its bounded count, not a relocation.
        start = 1 if flags & 0x01000000 else 0
        for index in range(start, rel_count):
            offset, symbol, kind = struct.unpack_from("<LLH", data, rel_at + index * 10)
            if kind and (symbol >= symbols or offset >= raw_size):
                raise ProtocolError("Invalid COFF relocation target.")
        if lines and not (section_end <= lines_at and lines_at + 6 * lines <= symbols_at):
            raise ProtocolError("Invalid COFF line table.")
    if sum(extents) > 4 * MAX_OBJECT:
        raise ProtocolError("COFF declared section sizes exceed their aggregate limit.")
    index = 0
    while index < symbols:
        at = symbols_at + index * 18
        name, value, section, _, storage, aux = struct.unpack_from("<8sLhHBB", data, at)
        if index + aux >= symbols or not -2 <= section <= sections:
            raise ProtocolError("Invalid COFF symbol or auxiliary range.")
        if section > 0 and value > extents[section - 1]:
            raise ProtocolError("COFF symbol points outside its section.")
        if name[:4] == b"\0" * 4:
            name_at, = struct.unpack_from("<L", name, 4)
            start = strings_at + name_at
            if not 4 <= name_at < size or data.find(b"\0", start, start + 4097) < 0:
                raise ProtocolError("Invalid COFF long symbol name.")
        if storage == 105 and aux == 1:
            target, = struct.unpack_from("<L", data, at + 18)
            if target >= symbols:
                raise ProtocolError("Invalid COFF weak extern target.")
        index += aux + 1
    return digest(data)
