#!/usr/bin/env python3
"""Source-debt inventory shared by the local picker, the codemods, the source gate and the progress card.

Every detector here is lexical and reads only the source text it is given: no call path in this module opens
`baseline/game.dat` unless a caller passes an explicit `baseline_path` to `retail_enrichment()`, which only the
local cleanup picker (`precheck.py --pick-cleanup`) and the progress card may do. The gate never does.

Cohorts (each row names its file and line):

- `fieldparse`: fourth fields of `FieldParse` table initializers. Numeric zero is clean, `offsetof(C, m)` is
  named, `INT * sizeof(T)` / `sizeof(T) * INT` is a proven stride; a bare non-zero literal is `bare` debt and any
  other expression (bare `sizeof`, other arithmetic, a named constant or macro) is `arithmetic` debt. A bare row is
  Class A eligible only when the table is added exactly once, with offset 0, by one `X::buildFieldParse`, and `X`
  declares a public member whose existing offset assertion equals the literal.
- `enum_cast`: C-style `(Enum)N` casts of an integer literal to a known enum. Class A eligible only when `N`
  evaluates to exactly one non-placeholder enumerator of a non-sentinel enum.
- `stand_in`: `ratchets.counts()` kinds over first-party `src/`, plus the scoring-only `named_pointer_cast`
  (`static_cast` / `const_cast` to a pointer or reference) and pointer-typedef casts (`(LPBYTE)`, `(LPWSTR)`,
  `(LPCWSTR)`, file-local `typedef T *X`). Casts are scored only as the joint sum `cast_cohort`; `LPVOID` /
  `PVOID` / `LPCVOID` and file-local `typedef void *X` fold into `void_cohort`. None of this changes what
  `ratchets.counts()` reports to G4.
- `offset_member`: data members whose name matches `OFFSET_SHAPED`, typed or byte arrays.
- `draft`: every `include/Draft/` header classified `active` (included from `src/` or a non-Draft header),
  `draft_only` (reached only through other active Drafts) or `unused` (deferred zero-impact maintainer retirement,
  never offered to agents and never counted as a measured identity pass).
- `hex_comment`: comment lines carrying a 6-8 digit `0x` address (generated annotations excluded).
- `rva_header`: non-Draft headers named after an address (`Rva<8 hex>.h`).
- `declspec`: hand-written `__declspec(dllimport)`, `__declspec(nothrow)` and `__declspec(dllexport)`.
- `address_identifier`: identifiers that embed a `00`-prefixed 8-hex address run but escape the G8 address
  patterns (`g_ObfSlot00DC22AC`, `method_005C815B`).
- `emission_forcer`: namespace-scope function or member pointers initialized from `&name` and never read again;
  `DEAD_NOOP` for `static ... (C::*const x)` (the compiler drops it), `EMITTED` otherwise.
- `line_frozen`: files whose bytes depend on line numbers (`__LINE__`, `#line`).

Python standard library only (plus the stdlib-only lexer and ratchets beside this file).
"""

import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from cpp import Source, include_sites, matching  # noqa: E402
import ratchets  # noqa: E402

SCHEMA = 1

OFFSET_SHAPED = re.compile(
    r"^(?:m_)?(?:[Uu]nk(?:nown)?|[Uu]nrecovered|[Pp]ad(?:ding)?|[Oo]paque|raw|gap|unused|reserved)_?"
    r"(?:0x[0-9a-fA-F]+|[0-9A-F]{1,5}|(?=[0-9A-Fa-f]*\d)[0-9A-Fa-f]{2,5}|[0-9]+)$|"
    r"^(?:m_)?[Ff]ield_?(?:0x[0-9a-fA-F]+|[0-9A-F]{2,4}|(?=[0-9A-Fa-f]*\d)[0-9A-Fa-f]{2,4}|[A-F048])$|"
    r"^m_0x[0-9a-fA-F]+$|^m_[0-9A-F]{1,4}$|^m_(?=[0-9A-Fa-f]*\d)[0-9A-Fa-f]{2,4}$|"
    r"^(?:m_)?(?:unk(?:nown)?|unrecovered|opaque|pad(?:ding)?|reserved|unused|gap|dummy)$"
)
HEX_OFFSET_NAME = re.compile(r"0x([0-9a-fA-F]+)")

DRAFT = "include/Draft/"
SOURCE_EXTENSIONS = (".c", ".cpp")
HEADER_EXTENSIONS = (".h", ".hh", ".hpp", ".inl")
DEFAULT_VENDORED = ('include/upstream/', 'src/gamespy-sdk/', 'src/lua-4.0.1/', 'src/lua-4.0.1-bfme/',
                    'src/lzhl-1.0/', 'src/stlport-4.6/', 'src/zlib-1.1.4/')
DEFAULT_FORBIDDEN = ('src/Code/Tools/',)
DEFAULT_ADDRESS_IDENTIFIERS = (
    r'(?:_?G?Rva|_?rva|RVA)_?(?:0[xX])?[0-9A-Fa-f]{6,8}\w*',
    r'(?:sub|g|m|unk|off|loc|byte|word|dword|qword|fn|data|ptr|vtable|float|int|spell|func)_(?:0[xX])?[0-9A-Fa-f]{6,8}(?:_\w+)?',
    r'(?:FUN|DAT|LAB|PTR|UNK)_[0-9A-Fa-f]{6,8}(?:_\w+)?',
)
ANNOTATION = re.compile(r'^[ \t]*//[ \t]*(?:FUNCTION|DATA|GLOBAL|VTABLE|UPSTREAM):')
COMPILER_DIRECTIVE = re.compile(r'^// (?:cl(?:-profile|-arch|-runtime)?:.*|(?:stlport46|stlport|msvcstl|dxsdk|psdk|'
                                r'platformsdk|bfmealloc_alloconly)[ \t]*)$')
HEX_ADDRESS = re.compile(r'\b0[xX][0-9A-Fa-f]{6,8}\b')
ADDRESS_RUN = re.compile(r'(?<![0-9])00[0-9A-Fa-f]{6}(?![0-9A-Fa-f])')
RVA_HEADER = re.compile(r'^Rva[0-9A-Fa-f]{8}')
RVA_CLASS = re.compile(r'\b(?:class|struct)\s+(Rva[0-9A-Fa-f]{8}\w*)\s*(?=[:{]|$)', re.M)
PLACEHOLDER_ENUMERATOR = re.compile(r'_0x[0-9A-Fa-f]+$')
SENTINEL_ENUMERATOR = re.compile(r'^FORCE_\w+_LONG(?:_SIZE)?$')
SENTINEL_ENUMS = frozenset({'UpdateSleepTime'})
CLASS_A_ENUM_SKIP = frozenset({'ModelConditionFlagType'})
BYTE_TYPES = frozenset({'char', 'unsigned char', 'signed char', 'UnsignedByte', 'Byte', 'BYTE',
                        'uint8_t', 'int8_t', 'Int8', 'UnsignedInt8', 'UnsignedChar'})
POINTER_TYPEDEF_CASTS = frozenset({'LPBYTE', 'LPWSTR', 'LPCWSTR'})
VOID_ALIASES = frozenset({'LPVOID', 'PVOID', 'LPCVOID'})
CLASS_KEYS = ('class', 'struct', 'union')
ACCESS = ('public', 'private', 'protected')
OFFSET_ASSERT = re.compile(r'offsetof\s*\(\s*((?:::)?\w+(?:\s*::\s*\w+)*)\s*,\s*(\w+)\s*\)\s*==\s*(0[xX][0-9A-Fa-f]+|\d+)')
INT_LITERAL = re.compile(r'^(0[xX][0-9A-Fa-f]+|\d+)[uUlL]*$')


# ---------------------------------------------------------------------------------------------------------------
# Rows


@dataclass(frozen=True)
class Row:
    cohort: str
    path: str
    line: int
    kind: str
    detail: str = ""
    eligible: bool = False
    reason: str = ""


@dataclass(frozen=True)
class Member:
    owner: str
    name: str
    type: str
    access: str
    path: str
    line: int
    array: bool
    byte_array: bool
    # The anonymous struct or union the member sits in, "" for a direct member: "/union@12:340".
    group: str = ""

    @property
    def offset_shaped(self):
        return bool(OFFSET_SHAPED.match(self.name))

    @property
    def typed(self):
        return not self.byte_array


@dataclass
class Policy:
    vendored: tuple = DEFAULT_VENDORED
    address_identifiers: tuple = DEFAULT_ADDRESS_IDENTIFIERS
    forbidden: tuple = DEFAULT_FORBIDDEN

    @classmethod
    def from_config(cls, path=HERE / "config.json"):
        try:
            values = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        return cls(tuple(values.get("vendored_prefixes", DEFAULT_VENDORED)),
                   tuple(values.get("address_identifiers", DEFAULT_ADDRESS_IDENTIFIERS)),
                   tuple(values.get("forbidden_source_prefixes", DEFAULT_FORBIDDEN)))

    def vendored_path(self, path):
        return path.startswith(self.vendored)

    def forbidden_path(self, path):
        return path.startswith(self.forbidden)

    @property
    def address_pattern(self):
        return re.compile("^(?:" + "|".join(self.address_identifiers) + ")$")


def is_offset_shaped(name):
    return bool(OFFSET_SHAPED.match(name))


def kind_of(path):
    suffix = PurePosixPath(path).suffix.lower()
    if path.startswith("src/") and suffix in SOURCE_EXTENSIONS:
        return "source"
    if path.startswith("include/") and suffix in HEADER_EXTENSIONS:
        return "header"
    return None


def lex(text):
    return Source(text.replace("\r\n", "\n"), raw_strings=False)


def _code_tokens(source):
    """Tokens outside preprocessor directives."""
    skip = set()
    for start, end in source.directives():
        skip.update(range(start, end))
    return [t for i, t in enumerate(source.tokens) if i not in skip]


# ---------------------------------------------------------------------------------------------------------------
# Class members


def class_members(path, source):
    """Data members of every class, struct and union defined in SOURCE (anonymous aggregates fold into their owner)."""
    tokens = _code_tokens(source)
    values = [t.value for t in tokens]
    members = []
    _scan_scope(path, tokens, values, 0, len(values), "", members)
    return members


def _scan_scope(path, tokens, values, start, stop, prefix, members):
    i = start
    while i < stop:
        v = values[i]
        if v == "namespace" and i + 1 < stop:
            j = i + 1
            name = values[j] if tokens[j].kind == "word" else ""
            while j < stop and values[j] not in ("{", ";"):
                j += 1
            if j < stop and values[j] == "{":
                end = matching(values, j)
                if end is None:
                    return
                _scan_scope(path, tokens, values, j + 1, end, f"{prefix}{name}::" if name else prefix, members)
                i = end + 1
                continue
        if v in CLASS_KEYS:
            head = _class_head(values, tokens, i, stop)
            if head is not None:
                name, body = head
                end = matching(values, body)
                if end is None:
                    return
                if name:
                    _scan_class(path, tokens, values, body + 1, end, f"{prefix}{name}",
                                "private" if v == "class" else "public", members)
                i = end + 1
                continue
        if v == "{":
            end = matching(values, i)
            if end is None:
                return
            i = end + 1
            continue
        i += 1


def _class_head(values, tokens, i, stop):
    """(name, index of '{') for a class definition starting at I, or None for a forward or elaborated use."""
    if i > 0 and values[i - 1] in ("enum", "<", ",", "template", "friend"):
        return None
    j = i + 1
    name = ""
    depth = 0
    while j < stop:
        v = values[j]
        if v in ("(", "<", "["):
            depth += 1
        elif v in (")", ">", "]"):
            depth -= 1
        elif depth == 0 and v == "{":
            return name.split("<", 1)[0], j
        elif depth == 0 and v in (";", "=", ")", ",", "*", "&") and not name.endswith("::"):
            return None
        elif depth == 0 and v == ":" :
            k = j + 1
            while k < stop and values[k] not in ("{", ";"):
                k += 1
            return (name, k) if k < stop and values[k] == "{" else None
        elif depth == 0 and tokens[j].kind == "word" and v not in ("__declspec", "final", "alignas"):
            if name and not name.endswith("::"):
                if values[j - 1] != "::":
                    name = v
                else:
                    name += v
            else:
                name += v
        elif depth == 0 and v == "::":
            name += "::"
        j += 1
    return None


def _scan_class(path, tokens, values, start, stop, owner, access, members, group=""):
    statement = []
    i = start
    while i < stop:
        v = values[i]
        if v in ACCESS and i + 1 < stop and values[i + 1] == ":":
            access = v
            statement = []
            i += 2
            continue
        if v == "{":
            end = matching(values, i)
            if end is None:
                return
            words = [values[k] for k in statement]
            key = next((w for w in words if w in CLASS_KEYS), None)
            lead = next((w for w in words if w not in ("const", "volatile", "mutable", "static", "typedef")), None)
            if key and lead in CLASS_KEYS and "(" not in words:
                is_typedef = "typedef" in words[:words.index(key)]
                after = words[words.index(key) + 1:]
                name = next((w for w in after if w not in ("__declspec",) and re.match(r"^[A-Za-z_]\w*$", w)), "")
                if name and ":" in after and after.index(name) > after.index(":"):
                    name = ""
                inner_access = "private" if key == "class" else "public"
                if name and not is_typedef:
                    _scan_class(path, tokens, values, i + 1, end, f"{owner}::{name}", inner_access, members)
                else:
                    _scan_class(path, tokens, values, i + 1, end, owner, inner_access, members,
                                f"{group}/{key}@{tokens[i].line}:{i}")
                # Declarators after the closing brace (`} m_x;`) are members of the aggregate's type.
                k = end + 1
                decl = []
                while k < stop and values[k] != ";":
                    decl.append(k)
                    k += 1
                if not is_typedef:
                    type_text = f"{key} {name}".strip()
                    for name_index, is_array in _declarator_names(values, decl, require_type=False):
                        members.append(Member(owner, values[name_index], type_text, access, path,
                                              tokens[name_index].line, is_array, False, group))
                statement = []
                i = k + 1
                continue
            # enum body, function body, or brace initializer: skip it.
            words = [values[k] for k in statement]
            if "enum" in words:
                k = end + 1
                decl = []
                while k < stop and values[k] != ";":
                    decl.append(k)
                    k += 1
                if decl and "typedef" not in words:
                    type_text = " ".join(words)
                    for name_index, is_array in _declarator_names(values, decl, require_type=False):
                        members.append(Member(owner, values[name_index], type_text, access, path,
                                              tokens[name_index].line, is_array, False, group))
                statement = []
                i = k + 1
                continue
            i = end + 1
            if "=" in words:
                continue
            statement = []
            if i < stop and values[i] == ";":
                i += 1
            continue
        if v == ";":
            _record_statement(path, tokens, values, statement, owner, access, members, group)
            statement = []
            i += 1
            continue
        statement.append(i)
        i += 1


SKIP_LEADS = frozenset({"typedef", "using", "friend", "template", "static_assert", "static", "virtual",
                        "operator", "explicit", "inline", "__forceinline", "public", "private", "protected"})


def _record_statement(path, tokens, values, statement, owner, access, members, group=""):
    if not statement:
        return
    words = [values[k] for k in statement]
    if words[0] in SKIP_LEADS or words[0] == "~" or "operator" in words:
        return
    if words[0] == "enum" and len(words) <= 2:
        return
    if "(" in words:
        # Only a pointer to function or member, `T (*name)(...)` / `T (C::*name)(...)`, is a data member.
        for a in range(len(words) - 2):
            if words[a] == "(" and "*" in words[a + 1:a + 4]:
                star = words.index("*", a + 1)
                if star + 1 < len(words) and re.match(r"^[A-Za-z_]\w*$", words[star + 1]) and words[star + 1] != "const":
                    idx = statement[star + 1]
                    members.append(Member(owner, values[idx], " ".join(words[:a]), access, path,
                                          tokens[idx].line, False, False, group))
                    return
                if star + 2 < len(words) and words[star + 1] == "const":
                    idx = statement[star + 2]
                    members.append(Member(owner, values[idx], " ".join(words[:a]), access, path,
                                          tokens[idx].line, False, False, group))
                    return
        return
    names = _declarator_names(values, statement)
    if not names:
        return
    first = names[0][0]
    lead = [values[k] for k in statement if k < first and values[k] not in ("*", "&", "mutable", "volatile")]
    type_text = " ".join(lead)
    base_type = " ".join(w for w in lead if w not in ("const", "signed") or w == "signed")
    for name_index, is_array in names:
        pointer = any(values[k] in ("*", "&") for k in statement if k < name_index)
        byte_array = is_array and not pointer and (base_type.replace("const ", "") in BYTE_TYPES)
        members.append(Member(owner, values[name_index], type_text, access, path, tokens[name_index].line,
                              is_array, byte_array, group))


def _declarator_names(values, indices, *, require_type=True):
    """(index, is_array) for each top-level declarator name in a member statement."""
    groups, current, depth = [], [], 0
    for k in indices:
        v = values[k]
        if v in ("(", "[", "<"):
            depth += 1
        elif v in (")", "]", ">"):
            depth -= 1
        if v == "," and depth == 0:
            groups.append(current)
            current = []
        else:
            current.append(k)
    if current:
        groups.append(current)
    out = []
    for group in groups:
        cut = len(group)
        for n, k in enumerate(group):
            if values[k] in ("[", ":", "=") and n:
                cut = n
                break
        head = group[:cut]
        word = [k for k in head if re.match(r"^[A-Za-z_]\w*$", values[k])]
        if not word:
            continue
        name_index = word[-1]
        pos_in_head = head.index(name_index)
        if pos_in_head > 0 and values[head[pos_in_head - 1]] == "::":
            continue
        if values[name_index] in ("const", "volatile", "int", "char", "long", "short", "unsigned", "float", "double"):
            continue
        is_array = cut < len(group) and values[group[cut]] == "["
        out.append((name_index, is_array))
    if require_type:
        non_elaborated = [k for k in indices if re.match(r"^[A-Za-z_]\w*$", values[k])
                          and values[k] not in ("class", "struct", "union", "enum")]
        if out and len(non_elaborated) < 2 and len(out) == 1:
            return []
    return out


def class_access(members):
    """{(owner, name): access} for member lookups."""
    return {(m.owner, m.name): m.access for m in members}


# ---------------------------------------------------------------------------------------------------------------
# Enums


@dataclass
class Enum:
    name: str
    path: str
    line: int
    enumerators: list = field(default_factory=list)  # (name, value or None)
    resolved: bool = True

    @property
    def sentinel(self):
        return self.name in SENTINEL_ENUMS or any(SENTINEL_ENUMERATOR.match(n) for n, _ in self.enumerators)

    def lookup(self, value):
        return [n for n, v in self.enumerators if v == value]


def _evaluate(expr, known):
    """Evaluate an enumerator initializer of integer literals, earlier enumerators, unary - ~ + and binary
    * / % + - << >> & ^ | with C precedence. Anything else (casts, sizeof, macros) does not evaluate: None."""
    items = []
    for token in expr:
        if INT_LITERAL.match(token):
            items.append(int(token.rstrip("uUlL"), 0))
        elif re.match(r"^[A-Za-z_]\w*$", token):
            if known.get(token) is None:
                return None
            items.append(known[token])
        elif token in BINARY or token in ("~", "(", ")"):
            items.append(token)
        else:
            return None
    position = [0]

    def peek():
        return items[position[0]] if position[0] < len(items) else None

    def take():
        position[0] += 1
        return items[position[0] - 1]

    def unary():
        token = peek()
        if token in ("-", "+", "~"):
            take()
            value = unary()
            return None if value is None else (-value if token == "-" else ~value if token == "~" else value)
        if token == "(":
            take()
            value = binary(0)
            return value if take_if(")") else None
        if isinstance(token, int):
            return take()
        return None

    def take_if(token):
        if peek() == token:
            take()
            return True
        return False

    def binary(level):
        left = unary()
        while left is not None:
            token = peek()
            if not isinstance(token, str) or token not in BINARY or BINARY[token] < level:
                return left
            take()
            right = binary(BINARY[token] + 1)
            if right is None:
                return None
            if token in ("/", "%") and right == 0:
                return None
            if token in ("<<", ">>") and not 0 <= right < 64:
                return None
            left = {"*": lambda a, b: a * b, "/": lambda a, b: int(a / b), "%": lambda a, b: a - b * int(a / b),
                    "+": lambda a, b: a + b, "-": lambda a, b: a - b, "<<": lambda a, b: a << b,
                    ">>": lambda a, b: a >> b, "&": lambda a, b: a & b, "^": lambda a, b: a ^ b,
                    "|": lambda a, b: a | b}[token](left, right)
        return left

    value = binary(0)
    return value if value is not None and position[0] == len(items) else None


BINARY = {"|": 1, "^": 2, "&": 3, "<<": 4, ">>": 4, "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}


def _parse_enum_body(values, start, end):
    """(enumerators, resolved) for the tokens inside an enum's { ... } body."""
    known, current, resolved, enumerators = {}, -1, True, []
    body = values[start:end]
    pieces, part, depth = [], [], 0
    for value in body:
        if value == "(":
            depth += 1
        elif value == ")":
            depth -= 1
        if value == "," and depth == 0:
            pieces.append(part)
            part = []
        else:
            part.append(value)
    if part:
        pieces.append(part)
    for piece in pieces:
        if not piece or not re.match(r"^[A-Za-z_]\w*$", piece[0]):
            continue
        label = piece[0]
        if len(piece) > 2 and piece[1] == "=":
            current = _evaluate(piece[2:], known)
        else:
            current = None if current is None else current + 1
        if current is None:
            resolved = False
        known[label] = current
        enumerators.append((label, current))
    return enumerators, resolved


def _scan_enums(path, tokens, values, start, stop, prefix, found):
    i = start
    while i < stop:
        v = values[i]
        if v == "namespace" and i + 1 < stop:
            j = i + 1
            name = values[j] if tokens[j].kind == "word" else ""
            while j < stop and values[j] not in ("{", ";"):
                j += 1
            if j < stop and values[j] == "{":
                end = matching(values, j)
                if end is None:
                    return
                _scan_enums(path, tokens, values, j + 1, end, f"{prefix}{name}::" if name else prefix, found)
                i = end + 1
                continue
        if v in CLASS_KEYS:
            head = _class_head(values, tokens, i, stop)
            if head is not None:
                cname, body = head
                end = matching(values, body)
                if end is None:
                    return
                next_prefix = f"{prefix}{cname}::" if cname else prefix
                _scan_enums(path, tokens, values, body + 1, end, next_prefix, found)
                i = end + 1
                continue
        if v == "enum":
            j = i + 1
            tag = ""
            if j < stop and tokens[j].kind == "word" and values[j] not in ("class", "struct"):
                tag = values[j]
                j += 1
            if j < stop and values[j] == "{":
                end = matching(values, j)
                if end is None:
                    return
                alias = ""
                if i > start and values[i - 1] == "typedef" and end + 1 < stop and tokens[end + 1].kind == "word":
                    alias = values[end + 1]
                names = []
                if alias:
                    names.append(alias)
                if tag and tag != alias:
                    names.append(tag)
                if names:
                    enumerators, resolved = _parse_enum_body(values, j + 1, end)
                    for nm in names:
                        found.append(Enum(f"{prefix}{nm}", path, tokens[i].line, list(enumerators), resolved))
                i = end + 1
                continue
        if v == "{":
            end = matching(values, i)
            if end is None:
                return
            i = end + 1
            continue
        i += 1


def enums(path, source):
    tokens = _code_tokens(source)
    values = [t.value for t in tokens]
    found = []
    _scan_enums(path, tokens, values, 0, len(values), "", found)
    return found


# ---------------------------------------------------------------------------------------------------------------
# Per-file detectors


def _comment_lines(source):
    for token in source.comments:
        body = token.value[2:-2] if token.kind == "block" and token.value.endswith("*/") else token.value[2:]
        for offset, text in enumerate(body.split("\n")):
            line = token.line + offset
            physical = source.lines[line - 1] if line - 1 < len(source.lines) else ""
            if ANNOTATION.match(physical) or COMPILER_DIRECTIVE.match(physical):
                continue
            yield line, text


def hex_comment_rows(path, source):
    return [Row("hex_comment", path, line, "address", HEX_ADDRESS.search(text).group(0))
            for line, text in _comment_lines(source) if HEX_ADDRESS.search(text)]


def declspec_rows(path, source):
    rows = []
    values = source.ordered
    for i, v in enumerate(values):
        if v in ("__declspec", "_declspec") and i + 2 < len(values) and values[i + 1] == "(" and values[i + 2] in ("dllimport", "nothrow", "dllexport"):
            rows.append(Row("declspec", path, source.tokens[i].line, values[i + 2]))
    return rows


def address_identifier_rows(path, source, policy, ledger_names=frozenset()):
    pattern = policy.address_pattern
    rows, seen = [], set()
    for token in source.tokens:
        if token.kind != "word" or not ADDRESS_RUN.search(token.value):
            continue
        name = token.value
        if pattern.match(name) or name in ledger_names or (name, token.line) in seen:
            continue
        seen.add((name, token.line))
        rows.append(Row("address_identifier", path, token.line, "evades_g8", name))
    return rows


def line_frozen_rows(path, source):
    rows = []
    for token in source.tokens:
        if token.value == "__LINE__":
            rows.append(Row("line_frozen", path, token.line, "__LINE__"))
    for start, end in source.directives():
        t = source.tokens[start:end]
        if len(t) > 1 and t[1].value == "line":
            rows.append(Row("line_frozen", path, t[0].line, "#line"))
    return rows


def emission_forcer_rows(path, source):
    tokens = _code_tokens(source)
    values = [t.value for t in tokens]
    word_uses = Counter(v for t, v in zip(tokens, values) if t.kind == "word")
    rows = []
    depth = 0
    statement = []
    for i, v in enumerate(values):
        if v == "{":
            depth += 1
            statement = []
            continue
        if v == "}":
            depth = max(0, depth - 1)
            statement = []
            continue
        if depth:
            # namespace bodies are scanned like file scope; function bodies are not.
            continue
        if v != ";":
            statement.append(i)
            continue
        words = [values[k] for k in statement]
        statement = []
        if "=" not in words or "(" not in words:
            continue
        eq = words.index("=")
        left, right = words[:eq], words[eq + 1:]
        if not right or "&" not in right[:3]:
            continue
        member = "::" in left and "*" in left and left[left.index("*") - 1] == "::"
        pointer = ("(" in left and "*" in left[left.index("("):])
        if not (member or pointer):
            continue
        star = left.index("*", left.index("(")) if "(" in left else left.index("*")
        name_at = star + 1
        if name_at < len(left) and left[name_at] == "const":
            name_at += 1
        if name_at >= len(left) or not re.match(r"^[A-Za-z_]\w*$", left[name_at]):
            continue
        name = left[name_at]
        if word_uses[name] > 1:
            continue
        dead = left[0] == "static" and member and "const" in left[star:name_at + 1]
        rows.append(Row("emission_forcer", path, tokens[statement_start(tokens, values, i)].line,
                        "DEAD_NOOP" if dead else "EMITTED", name))
    return rows


def statement_start(tokens, values, end):
    k = end - 1
    while k > 0 and values[k - 1] not in (";", "{", "}"):
        k -= 1
    return k


CAST_KINDS = ("c_pointer_cast", "named_pointer_cast", "pointer_typedef_cast", "cast_helper_call", "cast_macro_call")
VOID_KINDS = ("void_pointer", "void_alias")
# Kinds that duplicate another cohort (fieldparse, enum_cast) are left out of the stand-in rows.
DUPLICATE_KINDS = frozenset({"fieldparse_literal_offset", "enum_literal_cast"})


def pointer_aliases(source):
    """({pointer typedef names}, {void pointer typedef names}) declared in SOURCE, plus the SDK spellings."""
    values = source.ordered
    pointers, voids = set(POINTER_TYPEDEF_CASTS), set(VOID_ALIASES)
    for i, v in enumerate(values):
        if v == "typedef":
            end = i
            while end < len(values) and values[end] != ";":
                end += 1
            decl = values[i + 1:end]
            if len(decl) >= 3 and decl[-2] == "*" and re.match(r"^[A-Za-z_]\w*$", decl[-1]):
                if [w for w in decl[:-2] if w not in ("const", "volatile")] == ["void"]:
                    voids.add(decl[-1])
                elif "(" not in decl:
                    pointers.add(decl[-1])
    return pointers, voids


def cast_helpers(source):
    """{name: (first line, last line)} of functions whose whole body returns a pointer cast of their input:
    static Foo *asFoo(Bar *b) { return (Foo *)b; }."""
    tokens = _code_tokens(source)
    values = [t.value for t in tokens]
    pointers, _ = pointer_aliases(source)
    found = {}
    for i, v in enumerate(values):
        if v != "{" or i < 3 or values[i - 1] not in (")", "const"):
            continue
        close = matching(values, i)
        if close is None:
            continue
        body = values[i + 1:close]
        if len(body) < 4 or body[0] != "return" or body[-1] != ";" or body.count(";") != 1:
            continue
        paren_close = i - 1 if values[i - 1] == ")" else i - 2
        opening = next((k for k in range(paren_close, -1, -1) if values[k] == "(" and matching(values, k) == paren_close),
                       None)
        if opening is None or opening == 0 or tokens[opening - 1].kind != "word":
            continue
        cast = body[1]
        is_cast = (cast in ("static_cast", "const_cast", "reinterpret_cast") and "*" in body[:body.index(">")]
                   if ">" in body else False)
        if cast == "(" and ")" in body:
            target = body[2:body.index(")")]
            is_cast = "*" in target or (len(target) == 1 and target[0] in pointers)
        elif cast in pointers and body[2:3] == ["("]:
            is_cast = True
        if is_cast:
            found[values[opening - 1]] = (tokens[i].line, tokens[close].line)
    return found


def cast_macros(source):
    """{name: (first line, last line)} of function-like macros whose replacement casts to a pointer."""
    groups = ratchets.group_ends(source.ordered)
    found = {}
    spans = dict(source.directives())
    for start in ratchets.cast_wrapper_macros(source, groups):
        found[source.ordered[start + 2]] = (source.tokens[start].line, source.tokens[spans[start] - 1].end_line)
    return found


def stand_in_rows(path, source, policy, *, helpers=None, macros=None):
    """ratchets.counts() kinds plus the scoring-only cast and void disguises: named pointer casts,
    pointer-typedef casts, calls of cast helpers and cast macros (whose own bodies are then not counted again),
    and void-pointer aliases. HELPERS and MACROS name the helpers and macros of the other changed files."""
    first_party = not policy.vendored_path(path)
    counts = ratchets.counts(source, first_party=first_party)
    local_helpers, local_macros = cast_helpers(source), cast_macros(source)
    hidden = [span for span in (*local_helpers.values(), *local_macros.values())]
    helper_names = set(local_helpers) | set(helpers or ())
    macro_names = set(local_macros) | set(macros or ())

    def inside(line):
        return any(first <= line <= last for first, last in hidden)

    rows = [Row("stand_in", path, line, kind) for kind, lines in counts.items() if kind not in DUPLICATE_KINDS
            for line in lines if not (kind in CAST_KINDS + ("reinterpret_cast",) and inside(line))]
    rows += [Row("stand_in", path, line, "named_pointer_cast") for line in ratchets.named_pointer_casts(source)
             if not inside(line)]
    values = source.ordered
    pointers, voids = pointer_aliases(source)
    directive = {k for start, end in source.directives() for k in range(start, end)}
    for i, v in enumerate(values):
        line = source.tokens[i].line
        if (v == "(" and i + 2 < len(values) and values[i + 2] == ")" and values[i + 1] in pointers
                and (i == 0 or source.tokens[i - 1].kind != "word" or values[i - 1] in ("return", "case"))):
            if not inside(line):
                rows.append(Row("stand_in", path, line, "pointer_typedef_cast", values[i + 1]))
        elif v in pointers and i + 1 < len(values) and values[i + 1] == "(" and v not in POINTER_TYPEDEF_CASTS \
                and (i == 0 or values[i - 1] not in ("typedef",)):
            if not inside(line):
                rows.append(Row("stand_in", path, line, "pointer_typedef_cast", v))
        elif v in voids and source.tokens[i].kind == "word" and (i == 0 or values[i - 1] != "typedef"):
            rows.append(Row("stand_in", path, line, "void_alias", v))
        elif (v in helper_names or v in macro_names) and values[i + 1:i + 2] == ("(",) and i not in directive \
                and not inside(line) and (i == 0 or values[i - 1] not in (".", "->", "::")):
            rows.append(Row("stand_in", path, line, "cast_helper_call" if v in helper_names else "cast_macro_call", v))
    return rows


def cohort_scores(stand_ins):
    """The joint scoring cohorts; per-kind G4 counts stay exactly what ratchets.counts() reports."""
    kinds = Counter(r.kind for r in stand_ins)
    return {
        "cast_cohort": sum(kinds[k] for k in CAST_KINDS),
        "void_cohort": sum(kinds[k] for k in VOID_KINDS),
        "by_kind": dict(sorted(kinds.items())),
    }


def disguises(files):
    """{name} of the pointer and void typedefs, cast helpers and cast macros that FILES ({path: text}) declare."""
    found = set()
    for path, text in files.items():
        if not kind_of(path):
            continue
        source = lex(text)
        pointers, voids = pointer_aliases(source)
        found |= {f"typedef:{n}" for n in (pointers - POINTER_TYPEDEF_CASTS) | (voids - VOID_ALIASES)}
        found |= {f"helper:{n}" for n in cast_helpers(source)}
        found |= {f"macro:{n}" for n in cast_macros(source)}
    return found


def score_delta(base_files, head_files, paths, *, policy=None, evidence=()):
    """Class B scoring of a change: the joint cast and void cohort deltas over PATHS and the credit they earn.

    Evidence rule: a removal is credited only when the change retypes the declaration and that retype is
    evidenced (EVIDENCE: declarations proven by a ledger-mangled signature, an H5 retype atom or a counterfactual
    compile error). A change that adds a pointer or void typedef, a cast helper or a cast macro earns no credit at
    all. The gate supplies no evidence, so every removal it sees stays uncredited (advisory)."""
    policy = policy or Policy.from_config()
    sides = {}
    every = {**base_files, **head_files}
    helpers = {n for p, t in every.items() if kind_of(p) for n in cast_helpers(lex(t))}
    macros = {n for p, t in every.items() if kind_of(p) for n in cast_macros(lex(t))}
    for side, files in (("base", base_files), ("head", head_files)):
        rows = []
        for path in paths:
            text = files.get(path)
            if text is not None and kind_of(path) == "source" and not policy.vendored_path(path):
                rows += stand_in_rows(path, lex(text), policy, helpers=helpers, macros=macros)
            elif text is not None and kind_of(path) == "header" and not policy.vendored_path(path):
                rows += stand_in_rows(path, lex(text), policy, helpers=helpers, macros=macros)
        sides[side] = cohort_scores(rows)
    added = sorted(disguises({p: head_files[p] for p in paths if p in head_files})
                   - disguises({p: base_files[p] for p in paths if p in base_files}))
    cast = sides["head"]["cast_cohort"] - sides["base"]["cast_cohort"]
    void = sides["head"]["void_cohort"] - sides["base"]["void_cohort"]
    removed = max(0, -cast) + max(0, -void)
    credited = 0 if added else min(removed, len(set(evidence)))
    return {"cast_cohort": cast, "void_cohort": void, "removed": removed, "class_b_credit": credited,
            "uncredited": removed - credited, "disguises_added": added}


# ---------------------------------------------------------------------------------------------------------------
# FieldParse and enum casts (Class A)


@dataclass(frozen=True)
class FieldParseTable:
    name: str
    path: str
    line: int
    entries: tuple  # (line, token values of field 4)


def fieldparse_tables(path, source):
    tokens = _code_tokens(source)
    values = [t.value for t in tokens]
    tables = []
    for i, v in enumerate(values):
        if v != "FieldParse" or i + 4 >= len(values):
            continue
        k_name = i + 1
        parts = []
        while k_name < len(values) and (tokens[k_name].kind == "word" or values[k_name] == "::"):
            parts.append(values[k_name])
            k_name += 1
        if not parts or parts[-1] == "::":
            continue
        name = "".join(parts)
        if k_name >= len(values) or values[k_name] != "[":
            continue
        close_sq = matching(values, k_name)
        if close_sq is None or close_sq + 2 >= len(values) or values[close_sq + 1] != "=" or values[close_sq + 2] != "{":
            continue
        brace = close_sq + 2
        end = matching(values, brace)
        if end is None:
            continue
        entries = []
        k = brace + 1
        while k < end:
            if values[k] == "{":
                close = matching(values, k)
                if close is None:
                    break
                fields, part, depth = [], [], 0
                for m in range(k + 1, close):
                    w = values[m]
                    if w in ("(", "[", "{"):
                        depth += 1
                    elif w in (")", "]", "}"):
                        depth -= 1
                    if w == "," and depth == 0:
                        fields.append(part)
                        part = []
                    else:
                        part.append(m)
                fields.append(part)
                if len(fields) >= 4 and fields[3]:
                    entries.append((tokens[fields[3][0]].line, tuple(values[m] for m in fields[3]),
                                    tokens[fields[0][0]].line if fields[0] else tokens[k].line))
                k = close + 1
            else:
                k += 1
        tables.append(FieldParseTable(name, path, tokens[i].line, tuple(entries)))
    return tables


def classify_offset(field_values):
    """zero | named | stride | bare | arithmetic."""
    f = list(field_values)
    if len(f) == 1 and INT_LITERAL.match(f[0]):
        return "zero" if int(f[0].rstrip("uUlL"), 0) == 0 else "bare"
    if f and f[0] == "offsetof" and f[1:2] == ["("] and matching(f, 1) == len(f) - 1:
        return "named"
    if len(f) >= 5 and INT_LITERAL.match(f[0]) and f[1] == "*" and f[2] == "sizeof" and f[3] == "(" \
            and matching(f, 3) == len(f) - 1:
        return "stride"
    if len(f) >= 5 and f[0] == "sizeof" and f[1] == "(" and matching(f, 1) == len(f) - 3 and f[-2] == "*" \
            and INT_LITERAL.match(f[-1]):
        return "stride"
    return "arithmetic"


def _first_arg_name(args):
    """Name (possibly qualified `Class::table`) in the first argument before `,`, or None."""
    head = args[:args.index(",")] if "," in args else args
    if head and all(w == "::" or re.match(r"^[A-Za-z_]\w*$", w) for w in head) and head[-1] != "::":
        return "".join(head)
    return None


def table_owners(source):
    """{table: [(owner class, offset field tokens)]} from `X::buildFieldParse` bodies' `<p>.add(table, off)` calls."""
    tokens = _code_tokens(source)
    values = [t.value for t in tokens]
    owners = defaultdict(list)
    adds = Counter()
    for i in range(len(values) - 5):
        if values[i] in (".", "->") and values[i + 1] == "add" and values[i + 2] == "(":
            close = matching(values, i + 2)
            if close is None:
                continue
            args = values[i + 3:close]
            tname = _first_arg_name(args)
            if tname:
                adds[tname] += 1
                if "::" in tname:
                    adds[tname.rsplit("::", 1)[-1]] += 1
    for i in range(len(values) - 3):
        if values[i + 1:i + 3] == ["::", "buildFieldParse"] and tokens[i].kind == "word":
            owner = values[i]
            j = i + 3
            while j < len(values) and values[j] != "{" and values[j] != ";":
                j += 1
            if j >= len(values) or values[j] != "{":
                continue
            end = matching(values, j)
            if end is None:
                continue
            k = j
            while k < end:
                if values[k] in (".", "->") and values[k + 1:k + 3] == ["add", "("]:
                    close = matching(values, k + 2)
                    if close is not None:
                        args = values[k + 3:close]
                        if "," in args:
                            comma = args.index(",")
                            tname = _first_arg_name(args[:comma])
                            if tname:
                                off = tuple(args[comma + 1:])
                                owners[tname].append((owner, off, adds[tname]))
                                if "::" not in tname:
                                    owners[f"{owner}::{tname}"].append((owner, off, adds[tname]))
                        k = close
                k += 1
    return owners


def fieldparse_rows(path, source, *, offset_asserts=None, members_by_owner=None, line_frozen=False):
    rows = []
    owners = table_owners(source)
    for table in fieldparse_tables(path, source):
        claims = owners.get(table.name, [])
        owner, why = None, ""
        if len(claims) != 1:
            why = "table is not added by exactly one buildFieldParse" if not claims else "shared table"
        elif claims[0][2] != 1:
            why = "table is added more than once"
        elif list(claims[0][1]) != ["0"]:
            why = "sub-object table (non-zero add offset)"
        else:
            owner = claims[0][0]
        for line, offset, _name_line in table.entries:
            kind = classify_offset(offset)
            if kind in ("zero", "named"):
                continue
            if kind == "stride":
                rows.append(Row("fieldparse", path, line, "stride", f"{table.name}:{' '.join(offset)}", False,
                                "proven array-element stride (not debt)"))
                continue
            detail = " ".join(offset)
            eligible, reason = False, why
            if kind == "bare" and owner and not why:
                eligible, reason = _bare_eligible(owner, int(offset[0].rstrip("uUlL"), 0), offset_asserts or {},
                                                  members_by_owner or {}, line_frozen)
            elif kind != "bare":
                reason = "not a bare literal"
            rows.append(Row("fieldparse", path, line, kind, f"{table.name}:{detail}", eligible,
                            reason if not eligible else f"{owner}::{reason}"))
    return rows


def _bare_eligible(owner, value, offset_asserts, members_by_owner, line_frozen):
    if line_frozen:
        return False, "line-frozen file"
    candidates = [m for (cls, m), v in offset_asserts.items() if cls == owner and v == value]
    if not candidates:
        return False, f"{owner} has no offset assertion for 0x{value:X}"
    if len(candidates) > 1:
        return False, f"{owner} asserts {len(candidates)} members at 0x{value:X}"
    member = candidates[0]
    access = members_by_owner.get(owner, {}).get(member)
    if access is None:
        return False, f"{owner}::{member} is not declared directly in {owner}"
    if access != "public":
        return False, f"{owner}::{member} is {access}"
    return True, member


def offset_asserts(text):
    found = {}
    for m in OFFSET_ASSERT.finditer(text):
        owner = re.sub(r"\s+", "", m.group(1)).lstrip(":")
        found[(owner.rsplit("::", 1)[-1], m.group(2))] = int(m.group(3), 0)
    return found


LITERAL_TAIL = ("*", "/", "%", "<<", ">>", ".", "[", "->")


def _literal_at(values, k):
    """(value, index after the literal) for an optionally negated integer literal at K, or None."""
    negative = values[k:k + 1] == ["-"]
    k += negative
    if k >= len(values) or not INT_LITERAL.match(values[k]):
        return None
    if k + 1 < len(values) and values[k + 1] in LITERAL_TAIL:
        return None
    return int(values[k].rstrip("uUlL"), 0) * (-1 if negative else 1), k + 1


def _member_initializer(values, i):
    """Whether the call at I sits in a constructor's member-initializer list: Thing::Thing() : m_mode(Mode(0))."""
    depth = 0
    k = i - 1
    while k >= 0:
        v = values[k]
        if v == ")":
            depth += 1
        elif v == "(":
            depth -= 1
            if depth < 0:
                depth = 0
                k -= 1
                while k >= 0 and values[k] not in (":", ",", ";", "{", "}"):
                    k -= 1
                continue
        elif depth == 0 and v in (";", "{", "}"):
            return False
        elif depth == 0 and v == ":" and k > 0 and values[k - 1] in (")", "const", "throw")                 and not _ternary(values, k):
            return True
        k -= 1
    return False


def _ternary(values, colon):
    """Whether the ':' at COLON closes a conditional expression's '?' in the same statement."""
    depth = 0
    for k in range(colon - 1, -1, -1):
        v = values[k]
        if v in (")", "]"):
            depth += 1
        elif v in ("(", "["):
            depth -= 1
            if depth < 0:
                return False
        elif depth == 0 and v == "?":
            return True
        elif depth == 0 and v in (";", "{", "}"):
            return False
    return False


def enum_literal_casts(source):
    """(line, type name, value) for each cast of an integer literal to a named type: (E)N, (E)-N, (E)(N),
    static_cast<E>(N) and the functional E(N) outside a member-initializer list. Whether E is an enum, and
    which enumerator the value names, is decided against the enum definitions (resolve_enum_cast)."""
    tokens = _code_tokens(source)
    values = [t.value for t in tokens]
    found = []
    for i, v in enumerate(values):
        if v == "(" and i + 2 < len(values) and tokens[i + 1].kind == "word":
            k = i + 1
            while k + 2 < len(values) and values[k + 1] == "::" and tokens[k + 2].kind == "word":
                k += 2
            if values[k + 1:k + 2] != [")"]:
                continue
            prev = tokens[i - 1] if i else None
            if prev is not None and (prev.kind == "word" and prev.value not in ("return", "case", "else", "throw")
                                     or prev.value in (")", "]")):
                continue
            after = k + 2
            literal = _literal_at(values, after)
            if literal is None and values[after:after + 1] == ["("]:
                inner = _literal_at(values, after + 1)
                if inner is not None and values[inner[1]:inner[1] + 1] == [")"]:
                    literal = inner
            if literal is not None and not _member_initializer(values, i):
                found.append((tokens[i].line, values[k], literal[0]))
        elif v == "static_cast" and values[i + 1:i + 2] == ["<"]:
            end = ratchets.named_target_end(tuple(values), i)
            if end is None or values[end + 1:end + 2] != ["("]:
                continue
            target = values[i + 2:end]
            if not target or not all(w == "::" or re.match(r"^[A-Za-z_]\w*$", w) for w in target):
                continue
            literal = _literal_at(values, end + 2)
            if (literal is not None and values[literal[1]:literal[1] + 1] == [")"]
                    and not _member_initializer(values, i)):
                found.append((tokens[i].line, target[-1], literal[0]))
        elif (tokens[i].kind == "word" and values[i + 1:i + 2] == ["("] and re.match(r"^[A-Z]", v)
              and (not i or values[i - 1] not in (".", "->", "enum", "~", "operator"))):
            literal = _literal_at(values, i + 2)
            if literal is None or values[literal[1]:literal[1] + 1] != [")"]:
                continue
            if i and (tokens[i - 1].kind == "word" and values[i - 1] not in ("return", "case", "else", "throw")):
                continue  # a declaration, Thing x(3)
            if _member_initializer(values, i):
                continue
            found.append((tokens[i].line, v, literal[0]))
    return found


def resolve_enum_cast(definitions, value):
    """('fire', enumerator) when VALUE names exactly one non-placeholder enumerator of the single non-sentinel
    enum in DEFINITIONS whose initializers all evaluate; ('advisory', reason) when it cannot be decided;
    ('exempt', reason) otherwise (not an enum, a sentinel or opaque enum, an ambiguous or placeholder value)."""
    if not definitions:
        return "exempt", "not an enum"
    if len(definitions) != 1:
        return "advisory", f"{len(definitions)} definitions"
    enum = definitions[0]
    if enum.sentinel:
        return "exempt", "sentinel or opaque enum"
    if not enum.resolved:
        return "advisory", "an enumerator initializer does not evaluate"
    hits = enum.lookup(value)
    if len(hits) != 1:
        return "exempt", f"{len(hits)} enumerators have value {value}"
    if PLACEHOLDER_ENUMERATOR.search(hits[0]):
        return "exempt", "only a placeholder enumerator has this value"
    return "fire", hits[0]


def enum_cast_rows(path, source, enum_index):
    rows = []
    values = source.ordered
    tokens = source.tokens
    for i in range(1, len(values) - 3):
        if values[i] != "(" or values[i + 2] != ")" or values[i + 1] not in enum_index:
            continue
        prev = tokens[i - 1]
        if prev.kind == "word" and prev.value not in ("return", "case", "else", "throw"):
            continue
        if prev.value in (")", "]"):
            continue
        k = i + 3
        negative = values[k] == "-"
        if negative:
            k += 1
        if k >= len(values) or not INT_LITERAL.match(values[k]):
            continue
        if k + 1 < len(values) and values[k + 1] in ("*", "/", "%", "<<", ">>", ".", "["):
            continue
        value = int(values[k].rstrip("uUlL"), 0) * (-1 if negative else 1)
        name = values[i + 1]
        candidates = enum_index[name]
        eligible, reason, detail = False, "", f"({name}){'-' if negative else ''}{values[k]}"
        if len(candidates) != 1:
            reason = f"{len(candidates)} definitions of {name}"
        else:
            enum = candidates[0]
            if enum.sentinel:
                reason = "sentinel or opaque enum"
            elif name in CLASS_A_ENUM_SKIP:
                reason = "excluded enum"
            elif not enum.resolved:
                reason = "an enumerator initializer does not evaluate"
            else:
                hits = enum.lookup(value)
                real = [h for h in hits if not PLACEHOLDER_ENUMERATOR.search(h)]
                if len(hits) != 1:
                    reason = f"{len(hits)} enumerators have value {value}"
                elif not real:
                    reason = "only a placeholder enumerator has this value"
                else:
                    eligible, reason = True, real[0]
        rows.append(Row("enum_cast", path, tokens[i].line, "cast", detail, eligible, reason))
    return rows


# ---------------------------------------------------------------------------------------------------------------
# Draft headers


def resolve_include(path, spelling, quoted, present):
    spelling = spelling.replace("\\", "/")
    if quoted:
        local = posixpath.normpath(posixpath.join(posixpath.dirname(path), spelling))
        if local in present:
            return local
    target = posixpath.normpath(posixpath.join("include", spelling))
    return target if target in present else None


def draft_rows(includes):
    """INCLUDES: {path: set(included paths)}. Classifies every Draft header."""
    drafts = sorted(p for p in includes if p.startswith(DRAFT))
    direct = defaultdict(set)
    for includer, targets in includes.items():
        for target in targets:
            if target.startswith(DRAFT):
                direct[target].add(includer)
    active = {d for d in drafts if any(not i.startswith(DRAFT) for i in direct[d])}
    reached = set(active)
    frontier = list(active)
    while frontier:
        current = frontier.pop()
        for target in includes.get(current, ()):
            if target.startswith(DRAFT) and target not in reached:
                reached.add(target)
                frontier.append(target)
    rows = []
    for d in drafts:
        name = PurePosixPath(d).name
        outside = sorted(i for i in direct[d] if not i.startswith(DRAFT))
        if d in active:
            kind = "active"
        elif d in reached:
            kind = "draft_only"
        else:
            kind = "unused"
        address = bool(RVA_HEADER.match(name))
        rows.append(Row("draft", d, 1, kind, json.dumps({"includers": outside, "address_named": address}),
                        eligible=(kind == "active" and not address and len(outside) <= 3),
                        reason=("deferred zero-impact maintainer retirement" if kind == "unused" else
                                "address-named: maintainers only" if address else
                                "maintainer-approved PROMOTE" if kind == "active" else "reached only through Drafts")))
    return rows


# ---------------------------------------------------------------------------------------------------------------
# Whole-tree inventory


def scan_file(path, text, policy, *, enum_index=None, asserts=None, members_by_owner=None, ledger_names=frozenset()):
    """Rows for one file. Pure: reads only TEXT."""
    source = lex(text)
    rows = []
    vendored = policy.vendored_path(path)
    rows += hex_comment_rows(path, source) if not vendored else []
    if not vendored:
        rows += declspec_rows(path, source)
        rows += address_identifier_rows(path, source, policy, ledger_names)
    kind = kind_of(path)
    frozen = line_frozen_rows(path, source) if not vendored else []
    rows += frozen
    if kind == "source" and not vendored:
        rows += stand_in_rows(path, source, policy)
        rows += emission_forcer_rows(path, source)
        rows += fieldparse_rows(path, source, offset_asserts=asserts, members_by_owner=members_by_owner,
                                line_frozen=bool(frozen))
        if enum_index:
            rows += enum_cast_rows(path, source, enum_index)
    if kind == "header" and not path.startswith(DRAFT) and not vendored:
        classes = sorted(set(RVA_CLASS.findall(source.code)))
        if classes or RVA_HEADER.match(PurePosixPath(path).name):
            rows.append(Row("rva_header", path, 1, "address_named" if RVA_HEADER.match(PurePosixPath(path).name)
                            else "address_classes", " ".join(classes)))
    return rows


def inventory(files, *, policy=None, ledger_names=frozenset()):
    """Inventory a {path: text} mapping of `src/` and `include/` files. Reads nothing else."""
    policy = policy or Policy.from_config()
    paths = sorted(p for p in files if kind_of(p))
    sources = {p: lex(files[p]) for p in paths}
    members = []
    enum_index = defaultdict(list)
    asserts = {}
    includes = {}
    present = set(paths)
    for p in paths:
        src = sources[p]
        if not policy.vendored_path(p):
            members.extend(class_members(p, src))
            for e in enums(p, src):
                enum_index[e.name].append(e)
                leaf = e.name.rsplit("::", 1)[-1]
                if leaf != e.name:
                    enum_index[leaf].append(e)
            asserts.update(offset_asserts(src.code))
        includes[p] = {t for _, s, q in include_sites(src) if (t := resolve_include(p, s, q, present))}
    members_by_owner = defaultdict(dict)
    for m in members:
        members_by_owner[m.owner.rsplit("::", 1)[-1]].setdefault(m.name, m.access)
    rows = []
    for p in paths:
        rows += scan_file(p, files[p], policy, enum_index=enum_index, asserts=asserts,
                          members_by_owner=members_by_owner, ledger_names=ledger_names)
    for m in members:
        if m.offset_shaped:
            rows.append(Row("offset_member", m.path, m.line, "typed" if m.typed else "byte_array",
                            f"{m.owner}::{m.name}"))
    rows += draft_rows(includes)
    return Inventory(rows)


@dataclass
class Inventory:
    rows: list

    def by_cohort(self, cohort):
        return [r for r in self.rows if r.cohort == cohort]

    def summary(self):
        out = {}
        for cohort in sorted({r.cohort for r in self.rows}):
            rows = self.by_cohort(cohort)
            out[cohort] = {"rows": len(rows), "files": len({r.path for r in rows}),
                           "kinds": dict(sorted(Counter(r.kind for r in rows).items())),
                           "class_a_eligible": sum(r.eligible for r in rows)}
        out["stand_in"] = {**out.get("stand_in", {}), **cohort_scores(self.by_cohort("stand_in"))}
        return out

    def as_dict(self):
        return {"schema": SCHEMA, "summary": self.summary(), "rows": [asdict(r) for r in self.rows]}

    @classmethod
    def from_dict(cls, data):
        if data.get("schema") != SCHEMA:
            raise ValueError("inventory schema mismatch")
        return cls([Row(**r) for r in data["rows"]])


def delta(base_files, head_files, paths, *, policy=None):
    """Per-cohort, per-kind count change over PATHS between two {path: text} mappings (head minus base)."""
    policy = policy or Policy.from_config()
    change = Counter()
    for path in paths:
        for side, files, sign in (("base", base_files, -1), ("head", head_files, 1)):
            text = files.get(path)
            if text is None or not kind_of(path):
                continue
            for row in scan_file(path, text, policy):
                change[(row.cohort, row.kind)] += sign
    return {f"{c}:{k}": v for (c, k), v in sorted(change.items()) if v}


# ---------------------------------------------------------------------------------------------------------------
# Git and cache


def git_tree_files(repo, revision, prefixes=("src/", "include/")):
    """{path: text} for regular files under PREFIXES at REVISION, read with `git cat-file --batch`."""
    listing = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "-z", revision, "--", *prefixes],
                             capture_output=True, check=True).stdout
    entries = []
    for item in filter(None, listing.split(b"\0")):
        meta, name = item.split(b"\t", 1)
        mode, kind, oid = meta.split()
        path = name.decode("utf-8", "surrogateescape")
        if kind == b"blob" and mode in (b"100644", b"100755") and kind_of(path):
            entries.append((path, oid.decode()))
    proc = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch"],
                          input=b"".join(oid.encode() + b"\n" for _, oid in entries), capture_output=True, check=True)
    data, files, at = proc.stdout, {}, 0
    for path, oid in entries:
        newline = data.index(b"\n", at)
        header = data[at:newline].split()
        size = int(header[2])
        body = data[newline + 1:newline + 1 + size]
        at = newline + 1 + size + 1
        files[path] = body.decode("utf-8", "replace")
    return files


def tree_oid(repo, revision):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", revision + "^{tree}"], capture_output=True,
                          text=True, check=True).stdout.strip()


def cache_dir():
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "bfme2-rebuild" / "debt-inventory"


def cached_inventory(repo, revision, *, cache=None, policy=None):
    """Inventory of REVISION's tree, cached by tree OID outside the checkout."""
    oid = tree_oid(repo, revision)
    module = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
    folder = Path(cache) if cache else cache_dir()
    path = folder / f"{oid}-{module}.json"
    if path.is_file():
        try:
            return oid, Inventory.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError, KeyError):
            pass
    inv = inventory(git_tree_files(repo, revision), policy=policy)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(inv.as_dict()), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass
    return oid, inv


# ---------------------------------------------------------------------------------------------------------------
# Optional retail enrichment (local picker and progress card only)


RETAIL_SHA256 = "f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640"
IMAGE_BASE = 0x400000


def retail_sections(baseline_path):
    """(name, rva, size) of each section of the retail image at the explicit BASELINE_PATH."""
    data = Path(baseline_path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != RETAIL_SHA256:
        raise ValueError(f"{baseline_path} is not the pinned retail image (SHA-256 {digest})")
    (pe,) = struct.unpack_from("<I", data, 0x3C)
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("retail image has no PE header")
    nsec, = struct.unpack_from("<H", data, pe + 6)
    optsize, = struct.unpack_from("<H", data, pe + 20)
    table = pe + 24 + optsize
    out = []
    for i in range(nsec):
        at = table + 40 * i
        name = data[at:at + 8].split(b"\0", 1)[0].decode("latin-1")
        vsize, rva = struct.unpack_from("<II", data, at + 8)
        out.append((name, rva, vsize))
    return out


def retail_enrichment(inv, baseline_path):
    """Tag address-carrying rows with the retail section their address falls in. Needs an explicit path."""
    if baseline_path is None:
        raise ValueError("retail enrichment needs an explicit baseline_path")
    sections = retail_sections(baseline_path)

    def where(value):
        rva = value - IMAGE_BASE if value >= IMAGE_BASE else value
        for name, start, size in sections:
            if start <= rva < start + size:
                return name
        return None

    counts = Counter()
    for row in inv.rows:
        text = row.detail if row.cohort in ("hex_comment", "address_identifier") else (
            PurePosixPath(row.path).stem if row.cohort == "rva_header" else "")
        m = re.search(r"(?:0[xX])?(00[0-9A-Fa-f]{6}|[0-9A-Fa-f]{6,8})", text or "")
        if not m:
            continue
        counts[(row.cohort, where(int(m.group(1), 16)) or "outside")] += 1
    return {f"{c}:{s}": n for (c, s), n in sorted(counts.items())}


# ---------------------------------------------------------------------------------------------------------------


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--rev", default="HEAD")
    parser.add_argument("--json", type=Path, help="write the full inventory here")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--baseline", type=Path, help="optional retail image for offline enrichment")
    args = parser.parse_args(argv)
    if args.no_cache:
        oid, inv = tree_oid(args.repo, args.rev), inventory(git_tree_files(args.repo, args.rev))
    else:
        oid, inv = cached_inventory(args.repo, args.rev)
    summary = inv.summary()
    if args.baseline:
        summary["retail"] = retail_enrichment(inv, args.baseline)
    print(json.dumps({"tree": oid, "summary": summary}, indent=2, sort_keys=True))
    if args.json:
        args.json.write_text(json.dumps({"tree": oid, **inv.as_dict()}, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
