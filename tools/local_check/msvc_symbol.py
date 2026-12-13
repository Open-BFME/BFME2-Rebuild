"""Pure, fail-closed MSVC IA-32 and x86 C decorated function-name extractor.

Extracts verified simple C++ and C function identities from VC++ 7.1 decorated
symbol spellings without invoking an external demangler or guessing on
unsupported or malformed syntax.
"""
import re
from typing import NamedTuple

IDENT = re.compile(r"[A-Za-z_]\w*", re.ASCII)
ANON_NS = re.compile(r"\?A0x(?:[0-9A-Fa-f]+|HASH)", re.ASCII)
STDCALL = re.compile(r"_([A-Za-z_]\w*)@(0|[1-9]\d{0,5})", re.ASCII)
FASTCALL = re.compile(r"@([A-Za-z_]\w*)@(0|[1-9]\d{0,5})", re.ASCII)

MAX_INPUT_LEN = 16 * 1024
MAX_SCOPES = 64
MAX_DEPTH = 64
MAX_ARRAY_RANK = 16
MAX_HEX_DIGITS = 16

OP_SINGLE = {
    "2": "operator new", "3": "operator delete", "4": "operator=",
    "5": "operator>>", "6": "operator<<", "7": "operator!",
    "8": "operator==", "9": "operator!=", "A": "operator[]",
    "C": "operator->", "D": "operator*", "E": "operator++",
    "F": "operator--", "G": "operator-", "H": "operator+",
    "I": "operator&", "J": "operator->*", "K": "operator/",
    "L": "operator%", "M": "operator<", "N": "operator<=",
    "O": "operator>", "P": "operator>=", "Q": "operator,",
    "R": "operator()", "S": "operator~", "T": "operator^",
    "U": "operator|", "V": "operator&&", "W": "operator||",
    "X": "operator*=", "Y": "operator+=", "Z": "operator-=",
}
OP_EXT = {
    "_0": "operator/=", "_1": "operator%=", "_2": "operator>>=",
    "_3": "operator<<=", "_4": "operator&=", "_5": "operator|=",
    "_6": "operator^=", "_U": "operator new[]", "_V": "operator delete[]",
}
MSVC_OPERATORS = {
    **{f"?{code}": name for code, name in OP_SINGLE.items()},
    **{f"?{code}": name for code, name in OP_EXT.items()},
}
DELETING_DTORS = {
    "_G": ("`scalar deleting dtor'", "`scalar deleting destructor'"),
    "_E": ("`vector deleting dtor'", "`vector deleting destructor'"),
}

_PRIMITIVE_TYPES = frozenset("CDEFGHIJKMNOX")
_EXT_PRIMITIVE_TYPES = frozenset("DEFGHIJKNOW")
_CV_QUALS = frozenset("ABCD")
_MEMDATA_QUALS = frozenset("QRST")
_CALL_CONVS = frozenset("ABCDEFGHIJ")
_MEMBER_THIS_STORAGE = frozenset("ABEFIJMNRQUV")
_MEMBER_STATIC_STORAGE = frozenset("CDKLST")
_MEMBER_ADJUSTOR_STORAGE = frozenset("GHOPWX")
_GLOBAL_FUNC_STORAGE = frozenset("YZ")
_VTORDISP_ACCESS = frozenset("012345")


class ParsedSymbol(NamedTuple):
    kind: str
    decl_name: str
    search_names: tuple[str, ...]


class _ParseError(Exception):
    pass


def _decode_encoded_uint(s: str, i: int) -> tuple[int, int]:
    """Decode an unsigned MSVC encoded integer (returns (value, next_pos))."""
    n = len(s)
    if i >= n:
        raise _ParseError
    c = s[i]
    if "0" <= c <= "9":
        return ord(c) - ord("0") + 1, i + 1
    if c == "@":
        return 0, i + 1
    value = 0
    start = i
    while i < n and "A" <= s[i] <= "P":
        if i - start >= MAX_HEX_DIGITS:
            raise _ParseError
        value = (value << 4) | (ord(s[i]) - ord("A"))
        i += 1
    if i == start or i >= n or s[i] != "@":
        raise _ParseError
    return value, i + 1


def _skip_encoded_int(s: str, i: int) -> int:
    n = len(s)
    if i >= n:
        raise _ParseError
    if s[i] == "?":
        i += 1
    _, nxt = _decode_encoded_uint(s, i)
    return nxt


def _skip_array_dims(s: str, i: int, depth: int) -> int:
    """Skip MSVC array rank + dimensions + element type after 'Y'."""
    rank, i = _decode_encoded_uint(s, i)
    if rank < 1 or rank > MAX_ARRAY_RANK:
        raise _ParseError
    for _ in range(rank):
        _, i = _decode_encoded_uint(s, i)
    return _skip_type(s, i, depth + 1, allow_bref=False)


def _skip_qual_name(s: str, i: int, depth: int) -> int:
    if depth > MAX_DEPTH:
        raise _ParseError
    n = len(s)
    count = 0
    while i < n:
        c = s[i]
        if c == "@":
            if count == 0:
                raise _ParseError
            return i + 1
        count += 1
        if count > MAX_SCOPES:
            raise _ParseError
        if s[i:i + 2] == "?$":
            i = _skip_template_id(s, i + 2, depth + 1)
        elif "0" <= c <= "9":
            i += 1
        elif c == "?":
            j = s.find("@", i)
            if j < 0 or not ANON_NS.fullmatch(s[i:j]):
                raise _ParseError
            i = j + 1
        else:
            j = s.find("@", i)
            if j < 0 or not IDENT.fullmatch(s[i:j]):
                raise _ParseError
            i = j + 1
    raise _ParseError


def _skip_template_id(s: str, i: int, depth: int) -> int:
    if depth > MAX_DEPTH or i >= len(s):
        raise _ParseError
    if s[i] == "?":
        if s[i + 1:i + 3] in OP_EXT:
            i += 3
        elif s[i + 1:i + 2] in OP_SINGLE or s[i + 1:i + 2] in ("0", "1", "B"):
            i += 2
        else:
            raise _ParseError
    else:
        j = s.find("@", i)
        if j < 0 or not IDENT.fullmatch(s[i:j]):
            raise _ParseError
        i = j + 1
    return _skip_template_args(s, i, depth + 1)


def _skip_func_sig(s: str, i: int, depth: int, *, allow_no_return: bool = False) -> int:
    """Skip calling convention, return type, parameter list, and throw spec."""
    if depth > MAX_DEPTH:
        raise _ParseError
    n = len(s)
    if i >= n or s[i] not in _CALL_CONVS:
        raise _ParseError
    i += 1
    if i < n and s[i] == "@":
        if not allow_no_return:
            raise _ParseError
        i += 1
    else:
        i = _skip_type(s, i, depth + 1, allow_bref=False)
    if i < n and s[i] == "X":
        i += 1
    elif i < n and s[i] == "Z":
        i += 1  # variadic-only '(...)'
    else:
        param_count = 0
        while i < n and s[i] not in ("@", "Z"):
            if s[i] == "X":
                raise _ParseError
            nxt = _skip_type(s, i, depth + 1, allow_bref=True)
            if nxt <= i:
                raise _ParseError
            i = nxt
            param_count += 1
        if i >= n or (s[i] == "@" and param_count == 0):
            raise _ParseError
        i += 1  # '@' (fixed param end) or 'Z' (variadic '...')
    if i >= n or s[i] != "Z":
        raise _ParseError
    return i + 1


def _skip_func_encoding(
    s: str,
    i: int,
    depth: int,
    *,
    has_scopes: bool,
    is_cdtor: bool,
    is_deleting: bool,
) -> int:
    """Skip a full MSVC function storage class, thunk metadata, CV-qual, and signature."""
    if depth > MAX_DEPTH:
        raise _ParseError
    n = len(s)
    if i >= n:
        raise _ParseError
    c = s[i]
    if c in _GLOBAL_FUNC_STORAGE:
        if is_cdtor or is_deleting:
            raise _ParseError
        return _skip_func_sig(s, i + 1, depth + 1, allow_no_return=False)
    if not has_scopes:
        raise _ParseError
    if c in _MEMBER_STATIC_STORAGE:
        if is_cdtor or is_deleting:
            raise _ParseError
        return _skip_func_sig(s, i + 1, depth + 1, allow_no_return=False)
    if c in _MEMBER_THIS_STORAGE:
        i += 1
        if i >= n or s[i] not in _CV_QUALS:
            raise _ParseError
        return _skip_func_sig(s, i + 1, depth + 1, allow_no_return=is_cdtor)
    if c in _MEMBER_ADJUSTOR_STORAGE:
        _, i = _decode_encoded_uint(s, i + 1)
        if i >= n or s[i] not in _CV_QUALS:
            raise _ParseError
        return _skip_func_sig(s, i + 1, depth + 1, allow_no_return=is_cdtor)
    if c == "$" and i + 1 < n:
        c2 = s[i + 1]
        if c2 in _VTORDISP_ACCESS:
            _, i = _decode_encoded_uint(s, i + 2)
            _, i = _decode_encoded_uint(s, i)
            if i >= n or s[i] not in _CV_QUALS:
                raise _ParseError
            return _skip_func_sig(s, i + 1, depth + 1, allow_no_return=is_cdtor)
        if c2 == "R" and i + 2 < n and s[i + 2] in _VTORDISP_ACCESS:
            i += 3
            for _ in range(4):
                _, i = _decode_encoded_uint(s, i)
            if i >= n or s[i] not in _CV_QUALS:
                raise _ParseError
            return _skip_func_sig(s, i + 1, depth + 1, allow_no_return=is_cdtor)
    raise _ParseError


def _skip_nttp_symbol(s: str, i: int, depth: int) -> int:
    """Skip a full mangled data or function symbol referenced inside a template arg."""
    if depth > MAX_DEPTH:
        raise _ParseError
    n = len(s)
    if i >= n:
        raise _ParseError
    if s[i:i + 2] == "?$":
        i = _skip_template_id(s, i + 2, depth + 1)
    elif s[i] == "?":
        if s[i + 1:i + 3] in OP_EXT:
            i += 3
        elif s[i + 1:i + 2] in OP_SINGLE:
            i += 2
        else:
            raise _ParseError
    else:
        j = s.find("@", i)
        if j < 0 or not IDENT.fullmatch(s[i:j]):
            raise _ParseError
        i = j + 1

    scope_count = 0
    while i < n and s[i] != "@":
        scope_count += 1
        if scope_count > MAX_SCOPES:
            raise _ParseError
        if s[i:i + 2] == "?$":
            i = _skip_template_id(s, i + 2, depth + 1)
        elif "0" <= s[i] <= "9":
            i += 1
        elif s[i] == "?":
            j = s.find("@", i)
            if j < 0 or not ANON_NS.fullmatch(s[i:j]):
                raise _ParseError
            i = j + 1
        else:
            j = s.find("@", i)
            if j < 0 or not IDENT.fullmatch(s[i:j]):
                raise _ParseError
            i = j + 1
    if i >= n or s[i] != "@":
        raise _ParseError
    i += 1
    if i >= n:
        raise _ParseError
    sc = s[i]
    if sc in "012345":
        if sc in "012" and scope_count == 0:
            raise _ParseError
        i += 1
        if i < n and s[i] == "Y":
            i = _skip_array_dims(s, i + 1, depth + 1)
        else:
            i = _skip_type(s, i, depth + 1, allow_bref=False)
        if i >= n or s[i] not in _CV_QUALS:
            raise _ParseError
        return i + 1
    return _skip_func_encoding(
        s,
        i,
        depth + 1,
        has_scopes=scope_count > 0,
        is_cdtor=False,
        is_deleting=False,
    )


def _skip_type(s: str, i: int, depth: int, *, allow_bref: bool = False) -> int:
    if depth > MAX_DEPTH:
        raise _ParseError
    n = len(s)
    if i >= n:
        raise _ParseError
    c = s[i]
    if c in _PRIMITIVE_TYPES:
        return i + 1
    if "0" <= c <= "9":
        if not allow_bref:
            raise _ParseError
        return i + 1
    if c == "_":
        if i + 1 >= n or s[i + 1] not in _EXT_PRIMITIVE_TYPES:
            raise _ParseError
        return i + 2
    if c == "$":
        if i + 1 >= n:
            raise _ParseError
        nxt = s[i + 1]
        if nxt == "0":
            return _skip_encoded_int(s, i + 2)
        if nxt == "$":
            if i + 3 >= n:
                raise _ParseError
            c2, c3 = s[i + 2], s[i + 3]
            if c2 == "A" and c3 == "6":
                return _skip_func_sig(s, i + 4, depth + 1)
            if c2 == "A" and c3 == "8":
                k = _skip_qual_name(s, i + 4, depth + 1)
                if k >= n or s[k] not in _CV_QUALS:
                    raise _ParseError
                return _skip_func_sig(s, k + 1, depth + 1)
            if c2 == "B" and c3 == "Y":
                return _skip_array_dims(s, i + 4, depth + 1)
            if c2 == "C" and c3 in _CV_QUALS:
                if i + 4 < n and s[i + 4] == "Y":
                    return _skip_array_dims(s, i + 5, depth + 1)
                return _skip_type(s, i + 4, depth + 1, allow_bref=False)
            raise _ParseError
        if nxt in ("1", "E"):
            if i + 2 < n and s[i + 2] == "?":
                return _skip_nttp_symbol(s, i + 3, depth + 1)
            raise _ParseError
        if nxt in ("H", "I", "J"):
            if i + 2 >= n or s[i + 2] != "?":
                raise _ParseError
            k = _skip_nttp_symbol(s, i + 3, depth + 1)
            for _ in range({"H": 1, "I": 2, "J": 3}[nxt]):
                k = _skip_encoded_int(s, k)
            return k
        if nxt in ("F", "G"):
            k = _skip_encoded_int(s, i + 2)
            k = _skip_encoded_int(s, k)
            return _skip_encoded_int(s, k) if nxt == "G" else k
        raise _ParseError
    if c in "PQRSAB":
        i += 1
        if i >= n:
            raise _ParseError
        q = s[i]
        if q == "6":
            return _skip_func_sig(s, i + 1, depth + 1)
        if q == "8":
            k = _skip_qual_name(s, i + 1, depth + 1)
            if k >= n or s[k] not in _CV_QUALS:
                raise _ParseError
            return _skip_func_sig(s, k + 1, depth + 1)
        if q in _MEMDATA_QUALS and c in "PQRS":
            k = _skip_qual_name(s, i + 1, depth + 1)
            if k < n and s[k] == "Y":
                return _skip_array_dims(s, k + 1, depth + 1)
            return _skip_type(s, k, depth + 1, allow_bref=False)
        if q not in _CV_QUALS:
            raise _ParseError
        i += 1
        if i < n and s[i] == "Y":
            return _skip_array_dims(s, i + 1, depth + 1)
        return _skip_type(s, i, depth + 1, allow_bref=False)
    if c in "TUVY":
        return _skip_qual_name(s, i + 1, depth + 1)
    if c == "W":
        if i + 1 >= n or s[i + 1] not in "01234567":
            raise _ParseError
        return _skip_qual_name(s, i + 2, depth + 1)
    if c == "?":
        if i + 1 >= n or s[i + 1] not in _CV_QUALS:
            raise _ParseError
        if i + 2 < n and s[i + 2] == "Y":
            return _skip_array_dims(s, i + 3, depth + 1)
        return _skip_type(s, i + 2, depth + 1, allow_bref=False)
    raise _ParseError


def _skip_template_args(s: str, i: int, depth: int) -> int:
    if depth > MAX_DEPTH:
        raise _ParseError
    n = len(s)
    while i < n:
        if s[i] == "@":
            return i + 1
        nxt = _skip_type(s, i, depth + 1, allow_bref=True)
        if nxt <= i:
            raise _ParseError
        i = nxt
    raise _ParseError


def _parse_cpp_mangled(s: str) -> ParsedSymbol | None:
    n = len(s)
    i = 1
    brefs: list[str] = []
    deleting_leaves: tuple[str, ...] | None = None
    leaf: str | None = None
    is_ctor = is_dtor = False

    if s.startswith("??$"):
        if s.startswith("??$?"):
            if s[4:6] in OP_EXT:
                leaf = OP_EXT[s[4:6]]
                i = 6
            elif s[4:5] == "0":
                is_ctor = True
                i = 5
            elif s[4:5] in OP_SINGLE:
                leaf = OP_SINGLE[s[4:5]]
                i = 5
            else:
                return None
        else:
            j = s.find("@", 3)
            if j < 0 or not IDENT.fullmatch(s[3:j]):
                return None
            leaf = s[3:j]
            i = j + 1
        i = _skip_template_args(s, i, 1)
    elif s.startswith("??"):
        if s.startswith("??__"):
            return None
        if s[2:4] in OP_EXT:
            leaf = OP_EXT[s[2:4]]
            i = 4
        elif s[2:4] in DELETING_DTORS:
            deleting_leaves = DELETING_DTORS[s[2:4]]
            i = 4
        elif s[2:3] == "0":
            is_ctor = True
            i = 3
        elif s[2:3] == "1":
            is_dtor = True
            i = 3
        elif s[2:3] in OP_SINGLE:
            leaf = OP_SINGLE[s[2:3]]
            i = 3
        else:
            return None
    else:
        j = s.find("@", 1)
        if j < 0 or not IDENT.fullmatch(s[1:j]):
            return None
        leaf = s[1:j]
        brefs.append(leaf)
        i = j + 1

    scopes: list[str] = []
    while i < n and s[i] != "@":
        if len(scopes) >= MAX_SCOPES:
            return None
        c = s[i]
        if s[i:i + 2] == "?$":
            j = s.find("@", i + 2)
            if j < 0 or not IDENT.fullmatch(s[i + 2:j]):
                return None
            tname = s[i + 2:j]
            i = _skip_template_args(s, j + 1, 1)
            if len(brefs) < 10:
                brefs.append(tname)
            scopes.append(tname)
        elif "0" <= c <= "9":
            idx = ord(c) - ord("0")
            if idx >= len(brefs):
                return None
            scopes.append(brefs[idx])
            i += 1
        elif c == "?":
            j = s.find("@", i)
            if j < 0 or not ANON_NS.fullmatch(s[i:j]):
                return None
            anon = "`anonymous namespace'"
            if len(brefs) < 10:
                brefs.append(anon)
            scopes.append(anon)
            i = j + 1
        else:
            j = s.find("@", i)
            if j < 0 or not IDENT.fullmatch(s[i:j]):
                return None
            part = s[i:j]
            if len(brefs) < 10:
                brefs.append(part)
            scopes.append(part)
            i = j + 1

    if i >= n or s[i] != "@":
        return None
    end_pos = _skip_func_encoding(
        s,
        i + 1,
        1,
        has_scopes=bool(scopes),
        is_cdtor=(is_ctor or is_dtor),
        is_deleting=(deleting_leaves is not None),
    )
    if end_pos != n:
        return None

    prefix = list(reversed(scopes))
    if deleting_leaves is not None:
        if not prefix:
            return None
        scope = "::".join(prefix)
        return ParsedSymbol(
            "deleting_dtor",
            "",
            tuple(f"{scope}::{form}" for form in deleting_leaves),
        )
    if is_ctor:
        if not scopes:
            return None
        leaf = scopes[0]
    elif is_dtor:
        if not scopes:
            return None
        leaf = "~" + scopes[0]
    if not leaf:
        return None
    qualified = "::".join([*prefix, leaf])
    return ParsedSymbol("cpp", qualified, (qualified,))


def parse_symbol(spelling: str) -> ParsedSymbol | None:
    """Parse a VC++ 7.1 C++ mangled or x86 stdcall/fastcall decorated symbol."""
    if not spelling or len(spelling) > MAX_INPUT_LEN or not spelling.isascii():
        return None
    first = spelling[0]
    if first == "?":
        try:
            return _parse_cpp_mangled(spelling)
        except _ParseError:
            return None
    if first == "_":
        match = STDCALL.fullmatch(spelling)
        if match and int(match[2]) % 4 == 0:
            name = match[1]
            return ParsedSymbol("stdcall", name, (name, spelling))
        return None
    if first == "@":
        match = FASTCALL.fullmatch(spelling)
        if match and int(match[2]) % 4 == 0:
            name = match[1]
            return ParsedSymbol("fastcall", name, (name, spelling))
        return None
    return None


def mangled_name(spelling: str) -> str:
    """Return the C/C++ declaration name of a decorated symbol, or '' if unsupported."""
    parsed = parse_symbol(spelling)
    return parsed.decl_name if parsed is not None else ""
