"""The retail ModelConditionFlag name table and the enumerators it names.

    python3 -B ci/progress/harvesters/modelconditions.py baseline/game.dat [ROOT]

Retail 1.06 keeps the 591 model-condition names as an array of C-string pointers at RVA 0x009BAA98 (file offset
0x009B9698), ended by a null pointer; index N names bit N of ModelConditionFlagType, starting with TOPPLED.
`names()` reads that array. `candidates()` proposes `MODELCONDITION_<retail name>` for each enumerator of the
source enum that is still named by its number (`MODELCONDITION_<digits>`), as enum-name leads.
"""
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import pe_exports  # noqa: E402

TABLE_RVA = 0x009BAA98
TABLE_FILE_OFFSET = 0x009B9698
COUNT = 591
FIRST = "TOPPLED"
ENUM = "ModelConditionFlagType"
PREFIX = "MODELCONDITION_"
NUMBERED = re.compile(r"^MODELCONDITION_(?:0x[0-9A-Fa-f]+|\d+)$")
NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")


def names(image):
    """The retail names, index = model-condition bit."""
    if image.offset(TABLE_RVA) != TABLE_FILE_OFFSET:
        raise ValueError(f"expected the ModelConditionFlag table at file offset {TABLE_FILE_OFFSET:#x}, "
                         f"found {image.offset(TABLE_RVA)}")
    out = []
    while True:
        pointer = image.u32(TABLE_RVA + 4 * len(out))
        if not pointer:
            break
        text = image.cstring(image.va_to_rva(pointer) or 0, limit=64)
        if text is None or not NAME.match(text):
            raise ValueError(f"ModelConditionFlag entry {len(out)}: expected an upper-case name, found {text!r}")
        out.append(text)
    if len(out) != COUNT or out[0] != FIRST:
        raise ValueError(f"expected {COUNT} model conditions starting {FIRST}, found {len(out)} starting "
                         f"{out[0] if out else None}")
    return out


def candidates(retail, enums):
    """Enum-name leads: rows (enum, derived name, value, width, source kind, locator) for numbered enumerators."""
    rows = []
    for enum in enums:
        if enum.name != ENUM:
            continue
        taken = {n for n, _ in enum.enumerators}
        for label, value in enum.enumerators:
            if not NUMBERED.match(label) or value is None or not 0 <= value < len(retail):
                continue
            derived = PREFIX + retail[value]
            rows.append({"cls": ENUM, "name": derived, "offset": value, "width": "enum",
                         "kind": "retail:modelcondition-table",
                         "locator": f"game.dat:{TABLE_RVA + 4 * value:#010x} ({enum.path}:{enum.line} {label})",
                         "current": label, "taken": derived in taken})
    return rows


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    found = names(pe_exports.Image.open(argv[0] if argv else "baseline/game.dat"))
    print(f"{len(found)} model conditions, first {found[0]}, last {found[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
