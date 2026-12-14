"""Calling-convention facts of MSVC x86 decorated function names, for name bridges.

A bridge makes the linker resolve one name with another name's definition. When the two disagree on how many
argument bytes the callee pops (`__thiscall` and `__stdcall` callees pop their own arguments, `ret N`), every call
through the bridge leaves the stack off by the difference, and the caller's saved registers come back shifted by a
slot: the hybrid image's first in-game crash (`Object::getProductionUpdateInterface(bool)` bridged to the
no-argument overload) was exactly that.
"""

_SIZE = {c: 4 for c in "CDEFGHIJKM"}
_SIZE.update({"N": 8, "O": 8})
_CONV = {"A": "cdecl", "B": "cdecl", "E": "thiscall", "F": "thiscall", "G": "stdcall", "H": "stdcall",
         "I": "fastcall", "J": "fastcall"}
_MEMBER = "ABEFIJMNQRUV"
_STATIC = "CDKLST"
_GLOBAL = "YZ"


class _Unknown(Exception):
    pass


class _Reader:
    def __init__(self, text):
        self.t, self.i, self.names, self.types = text, 0, 0, []

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ""

    def take(self):
        c = self.peek()
        if not c:
            raise _Unknown("end of name")
        self.i += 1
        return c

    def number(self):
        c = self.take()
        if c == "?":
            c = self.take()
        if c.isdigit():
            return
        while c != "@":
            if not "A" <= c <= "P":
                raise _Unknown("number")
            c = self.take()

    def fragment(self):
        c = self.peek()
        if c.isdigit():
            self.i += 1
        elif c == "?" and self.peek(1) == "$":
            self.i += 2
            self.simple()
            self.template_args()
        elif c == "?":
            raise _Unknown("nested name")
        else:
            self.simple()

    def simple(self):
        j = self.t.find("@", self.i)
        if j < 0:
            raise _Unknown("unterminated name")
        self.i = j + 1

    def qualified(self):
        while self.peek() != "@":
            self.fragment()
        self.i += 1

    def template_args(self):
        while self.peek() != "@":
            if self.peek() == "$" and self.peek(1) in "0":
                self.i += 2
                self.number()
            else:
                self.type()
        self.i += 1

    def type(self):
        """Bytes the type takes as a by-value argument; None when that depends on a class's layout."""
        c = self.take()
        if c in _SIZE:
            return _SIZE[c]
        if c == "X":
            return 0
        if c == "_":
            d = self.take()
            if d in "JK":
                return 8
            if d in "DEFGHINW":
                return 4
            raise _Unknown("_" + d)
        if c in "PQRSA" or (c == "$" and self.peek() == "$" and self.peek(1) in "AB"):
            if c == "$":
                self.i += 2
                return self.type()
            q = self.take()
            if q == "6":
                self.function_type()
                return 4
            if q not in "ABCD":
                raise _Unknown("pointer cv " + q)
            self.type()
            return 4
        if c in "TUV":
            self.qualified()
            return None
        if c == "Y":
            dim = self.number_value()
            for _ in range(dim):
                self.number()
            self.type()
            return None
        if c == "W":
            self.take()
            self.qualified()
            return 4
        raise _Unknown("type " + c)

    def number_value(self):
        c = self.take()
        if c.isdigit():
            return int(c) + 1
        val = 0
        while c != "@":
            if not "A" <= c <= "P":
                raise _Unknown("number")
            val = (val << 4) | (ord(c) - ord("A"))
            c = self.take()
        return val

    def function_type(self):
        self.take()
        self.returns()
        self.params()
        self.take()

    def returns(self):
        """Return register kind: 'void', 'int8' (AL), 'int16' (AX), 'int32' (EAX), 'int64' (EDX:EAX),
        'float' (ST(0)), or 'class:<raw>'."""
        if self.peek() == "?":
            self.i += 2
        start = self.i
        size = self.type()
        raw = self.t[start:self.i]
        if size is None:
            return "class:" + raw
        if size == 0:
            return "void"
        if raw in ("M", "N", "O"):
            return "float"
        if raw in ("_N", "C", "D", "E"):
            return "int8"
        if raw in ("F", "G", "_W"):
            return "int16"
        if raw in ("_J", "_K"):
            return "int64"
        return "int32"

    def params(self):
        """List of (size_bytes_or_None, reg_eligible_for_fastcall) pairs."""
        out = []
        if self.peek() == "X":
            self.i += 1
            return out
        while True:
            c = self.peek()
            if c == "@":
                self.i += 1
                return out
            if c == "Z":
                self.i += 1
                out.append((None, False))
                return out
            if c.isdigit():
                self.i += 1
                k = int(c)
                if k >= len(self.types):
                    raise _Unknown("type back-reference")
                out.append(self.types[k])
                continue
            start = self.i
            size = self.type()
            raw = self.t[start:self.i]
            tag = size if size is not None else ("udt:" + raw)
            item = (tag, size == 4 and raw != "M")
            if self.i - start > 1 and len(self.types) < 10:
                self.types.append(item)
            out.append(item)


UNREAD = ("?", "?", [None])
_UNREAD_DETAIL = ("?", "?", [(None, False)])


def _signature_detail(name):
    if not name.startswith("?"):
        return None
    if name.startswith("??_") and not name.startswith(("??_G", "??_E")):
        return None
    r = _Reader(name)
    r.i = 1
    try:
        deleting = name.startswith(("??_G", "??_E"))
        special = (not deleting) and r.peek() == "?" and r.peek(1) != "$"
        if deleting:
            r.i = 4
        elif special:
            r.i += 2
        r.qualified()
        acc = r.take()
        if acc.isdigit():
            return None
        is_member = acc in _MEMBER
        if is_member:
            r.take()
        elif acc not in _STATIC and acc not in _GLOBAL:
            return _UNREAD_DETAIL
        conv = _CONV.get(r.take())
        if conv is None:
            return _UNREAD_DETAIL
        if special and name[2] in "01":
            r.take()
            ret = "void"
        else:
            ret = r.returns()
        params = r.params()
        if is_member and conv != "thiscall":
            params = [(4, True)] + params
    except _Unknown:
        return _UNREAD_DETAIL
    return conv, ret, params


def signature(name):
    """(convention, return kind, [argument bytes, None where unknown]) of a decorated function name; UNREAD for a
    function name this reader cannot follow; None for anything that is not a decorated function (data, vtables,
    undecorated C names)."""
    detail = _signature_detail(name)
    if detail is None:
        return None
    if detail is _UNREAD_DETAIL:
        return UNREAD
    conv, ret, params = detail
    return conv, ret, [sz if isinstance(sz, int) else None for sz, _ in params]


def _popped(conv, params):
    if conv == "cdecl":
        return 0
    if conv == "fastcall":
        regs, rest = 2, 0
        for sz, reg_ok in params:
            if regs and reg_ok:
                regs -= 1
            else:
                rest += sz
        return rest
    return sum(sz for sz, _ in params)


def _fastcall_placement(params):
    """For each parameter, True if assigned to ECX/EDX, False if placed on the stack."""
    regs, out = 2, []
    for _, reg_ok in params:
        if regs and reg_ok:
            regs -= 1
            out.append(True)
        else:
            out.append(False)
    return out


def _returns_compatible(ra, rb, evidence):
    """Compare caller return kind `ra` against callee return kind `rb`."""
    if evidence == "name":
        return ra == rb
    if ra == "?" or rb == "?":
        return True
    if (ra == "float") != (rb == "float"):
        return False
    # Calling a void callee when the caller consumes a return value leaves it undefined.
    if rb == "void" and ra != "void":
        return False
    if ra.startswith("class:") or rb.startswith("class:"):
        return True
    # A 64-bit caller reads EDX:EAX; any narrower callee leaves EDX undefined.
    if ra == "int64" and rb != "int64":
        return False
    # Narrow callee (AL/AX) leaves upper EAX bits undefined for a wider caller (int32/int64).
    if rb in ("int8", "int16") and ra != rb:
        return False
    # Narrow caller (AL/AX) calling a wider retail int32 (EAX) placeholder body is safe when tied by address/rebind.
    if ra in ("int8", "int16") and rb not in (ra, "int32"):
        return False
    return True


def _params_compatible_rva(conv_a, pa, conv_b, pb):
    if conv_a == "fastcall" and conv_b == "fastcall":
        if _fastcall_placement(pa) != _fastcall_placement(pb):
            return False
    udts_a = sorted(sz for sz, _ in pa if isinstance(sz, str))
    udts_b = sorted(sz for sz, _ in pb if isinstance(sz, str))
    if udts_a != udts_b:
        return True
    if udts_a and (conv_a == "cdecl") != (conv_b == "cdecl"):
        return False
    known_a = [(sz, ok) for sz, ok in pa if isinstance(sz, int)]
    known_b = [(sz, ok) for sz, ok in pb if isinstance(sz, int)]
    return _popped(conv_a, known_a) == _popped(conv_b, known_b)


def compatible(name, target, evidence):
    """Whether calls made through `name` are ABI-safe against `target`'s body. evidence "rva" (both names are the
    original program's names of one address) or "rebind" (an input that cites the original's call to the target):
    the address ties them, so differing unknown aggregate sizes are accepted while any proven difference in
    callee-popped bytes, fastcall register placement, or incompatible return register is refused.
    evidence "name": nothing but the spelling ties them, so both signatures must be fully known and agree on
    convention, exact parameter register/stack layout, and return kind. A name that is not a decorated function
    (data, C names) is not judged here."""
    a, b = _signature_detail(name), _signature_detail(target)
    if evidence in ("rva", "rebind"):
        if a is None or b is None:
            return True
        if not _returns_compatible(a[1], b[1], evidence):
            return False
        hidden = [r.startswith("class:") for r in (a[1], b[1])]
        if any(hidden) and a[1] != b[1]:
            return True
        return _params_compatible_rva(a[0], a[2], b[0], b[2])
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if any(not isinstance(sz, int) for sz, _ in a[2]) or any(not isinstance(sz, int) for sz, _ in b[2]):
        return False
    return a[0] == b[0] and a[1] == b[1] and a[2] == b[2]


def describe(name):
    """A short text of what signature() read, for reports."""
    s = signature(name)
    if s is None:
        return "not a decorated function"
    if s is UNREAD:
        return "unread"
    conv, ret, params = s
    size = "?" if None in params else str(sum(params))
    return f"{conv}, {size} argument bytes, returns {ret}"
