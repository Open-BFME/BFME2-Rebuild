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
        """Return register kind: 'void', 'int32' (EAX), 'int64' (EDX:EAX), 'float' (ST(0)), or 'class:<raw>'."""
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
        if raw in ("_J", "_K"):
            return "int64"
        return "int32"

    def params(self):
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
                out.append(None)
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
            if self.i - start > 1 and len(self.types) < 10:
                self.types.append(size)
            out.append(size)


UNREAD = ("?", "?", [None])


def signature(name):
    """(convention, return kind, [argument bytes, None where unknown]) of a decorated function name; UNREAD for a
    function name this reader cannot follow; None for anything that is not a decorated function (data, vtables,
    undecorated C names)."""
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
            return UNREAD
        conv = _CONV.get(r.take())
        if conv is None:
            return UNREAD
        if special and name[2] in "01":
            r.take()
            ret = "void"
        else:
            ret = r.returns()
        params = r.params()
        if is_member and conv != "thiscall":
            params = [4] + params
    except _Unknown:
        return UNREAD
    return conv, ret, params


def _popped(conv, params):
    if conv == "cdecl":
        return 0
    if conv == "fastcall":
        regs, rest = 2, 0
        for p in params:
            if regs and p == 4:
                regs -= 1
            else:
                rest += p
        return rest
    return sum(params)


def compatible(name, target, evidence):
    """Whether calls made through `name` are ABI-safe against `target`'s body. evidence "rva" (both names are the
    original program's names of one address) or "rebind" (an input that cites the original's call to the target):
    the address ties them, so an unknown signature is accepted and only a proven difference in the bytes the callee
    pops is refused. evidence "name": nothing but the spelling ties them, so both signatures must be fully known and
    agree on convention, argument bytes and return kind. A name that is not a decorated function (data, C names) is
    not judged here."""
    a, b = signature(name), signature(target)
    if evidence in ("rva", "rebind"):
        if a is None or b is None or None in a[2] or None in b[2]:
            return True
        if (a[1] == "float") != (b[1] == "float"):
            return False
        hidden = [r.startswith("class:") for r in (a[1], b[1])]
        if any(hidden) and a[1] != b[1]:
            return True
        return _popped(a[0], a[2]) == _popped(b[0], b[2])
    if a is None and b is None:
        return True
    if a is None or b is None or None in a[2] or None in b[2]:
        return False
    return (a[0] == b[0] and _popped(a[0], a[2]) == _popped(b[0], b[2])
            and sum(a[2]) == sum(b[2]) and a[1] == b[1])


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
