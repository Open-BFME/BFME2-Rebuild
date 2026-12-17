"""`[ecx+offset]` getters and setters among the true retail PE exports.

    python3 -B ci/progress/harvesters/accessors.py baseline/game.dat

A member name comes ONLY from a function the retail export directory itself names: the export's own decorated
name gives the class and the method, the export's own RVA gives the body. Ledger rows are never a source here, and
in particular the `X:retail PE exports`, `X:proven` and `S:strong` name-evidence families are dropped as member-name
sources: they certify a class key or a placement, not a member's name.

Recognised bodies (thiscall, `this` in ecx), each ending in `ret` / `ret 4`:
  get   mov eax|al|ax,[ecx+d]; movzx eax,byte|word [ecx+d]; fld dword|qword [ecx+d]
  set   mov eax,[esp+4]; mov [ecx+d],eax      (and the al / fld-fstp forms)
The derived name is `m_` + the method name without its get / set / is / has prefix, lower camel case.
"""
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
from harvesters import member_name, pe_exports  # noqa: E402

MEMBER = re.compile(r"^\?([A-Za-z_]\w*)@((?:[A-Za-z_]\w*@)+)@[QAIUM][AB]E")
PREFIXES = ("get", "Get", "set", "Set", "is", "Is", "has", "Has")
# (opcode bytes before the ModRM byte, ModRM for [ecx+disp8], ModRM for [ecx+disp32], width, kind)
LOADS = ((b"\x8b", 0x41, 0x81, 4, "get"), (b"\x8a", 0x41, 0x81, 1, "get"), (b"\x66\x8b", 0x41, 0x81, 2, "get"),
         (b"\x0f\xb6", 0x41, 0x81, 1, "get"), (b"\x0f\xb7", 0x41, 0x81, 2, "get"),
         (b"\xd9", 0x41, 0x81, 4, "get"), (b"\xdd", 0x41, 0x81, 8, "get"))
STORES = ((b"\x8b\x44\x24\x04\x89", 0x41, 0x81, 4), (b"\x8a\x44\x24\x04\x88", 0x41, 0x81, 1),
          (b"\xd9\x44\x24\x04\xd9", 0x59, 0x99, 4))
RETURNS = (b"\xc3", b"\xc2\x04\x00")


def _disp(code, at, short, long_):
    """(displacement, length) of a [ecx+disp] ModRM at AT, or None."""
    if at >= len(code):
        return None
    if code[at] == short and at + 2 <= len(code):
        return code[at + 1], 2
    if code[at] == long_ and at + 5 <= len(code):
        return struct.unpack_from("<I", code, at + 1)[0], 5
    if code[at] == short - 0x40 and short in (0x41, 0x59):  # [ecx] with no displacement
        return 0, 1
    return None


def decode(code):
    """(kind, offset, width) when CODE is a plain member getter or setter, else None."""
    for opcode, short, long_, width, kind in LOADS:
        if code.startswith(opcode):
            found = _disp(code, len(opcode), short, long_)
            if found and code[len(opcode) + found[1]:].startswith(b"\xc3"):
                return kind, found[0], width
    for opcode, short, long_, width in STORES:
        if code.startswith(opcode):
            found = _disp(code, len(opcode), short, long_)
            if found and code[len(opcode) + found[1]:].startswith(RETURNS[1]):
                return "set", found[0], width
    return None


def split(name):
    """(class, method) of a member function's decorated name, else None."""
    m = MEMBER.match(name)
    if not m:
        return None
    scopes = [s for s in m.group(2).split("@") if s]
    return "::".join(reversed(scopes)), m.group(1)


def stem(method):
    for prefix in PREFIXES:
        if method.startswith(prefix) and len(method) > len(prefix) and method[len(prefix)].isupper():
            return method[len(prefix):]
    return None


def candidates(image):
    """Candidates from every recognised accessor export, plus counts."""
    rows, decoded = [], 0
    found = pe_exports.exports(image)
    members = 0
    for export in found:
        parts = split(export.name)
        if not parts:
            continue
        members += 1
        code = image.bytes_at(export.rva, 16)
        shape = decode(code) if code else None
        if not shape:
            continue
        decoded += 1
        kind, offset, width = shape
        derived = member_name(stem(parts[1]) or "")
        if not derived:
            continue
        rows.append({"cls": parts[0], "name": derived, "offset": offset, "width": width,
                     "kind": f"accessor:{kind}", "locator": f"export {export.name} @ {export.rva:#010x}"})
    return rows, {"exports": len(found), "member_exports": members, "accessor_bodies": decoded,
                  "named_accessors": len(rows)}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    rows, counts = candidates(pe_exports.Image.open(argv[0] if argv else "baseline/game.dat"))
    print(counts)
    for row in rows:
        print(row["cls"], row["name"], hex(row["offset"]), row["width"], row["kind"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
