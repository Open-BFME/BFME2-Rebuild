"""Retail and clean-room member-name harvesters for the progress worklists (Python standard library only).

Each harvester reads only what it is given: the pinned retail image `baseline/game.dat` (checked against its
SHA-256 before any byte is used), the source tree of the measured commit, and the in-repository Zero Hour
`reference/` tree. None of them reads ledger name evidence (`X:retail PE exports`, `X:proven`, `S:strong` or any
other family) as a member-name source.

  pe_exports        the retail export directory (names, ordinals, RVAs)
  modelconditions   the retail ModelConditionFlag name table (enum-name leads)
  fieldparse        retail FieldParse tables matched to source and reference tables
  accessors         [ecx+offset] getters and setters of true retail PE exports
  zh_matched_body   matched-body Zero Hour token differences on byte-matched functions

This module holds what they share: `SourceModel` (data members of every non-Draft, non-vendored class, the
offset-shaped placeholders keyed by their `0x` offset, offset assertions and enum names) and `aggregate()`, which
merges every candidate into one row per (declaring class, offset) interval after inheritance, collision and alias
filtering, and reports already-applied names, genuine conflicts and the members no harvester names.

A candidate is a dict: cls (declaring class as the harvester sees it), name (derived name), offset (int), width
(int bytes, "enum", or None), kind (source kind), locator (where the evidence is).
"""
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys

GATES = Path(__file__).resolve().parents[3] / "tools" / "gates"
if str(GATES) not in sys.path:
    sys.path.insert(1, str(GATES))
import debt_inventory  # noqa: E402  (tools/gates/debt_inventory.py, sealed in ci/progress/bundle.sha256)

COLUMNS = ("declaring_qualified_class", "derived_name", "offset", "width", "source_kind", "locator")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
HEX_NAME = re.compile(r"0x([0-9a-fA-F]+)$")
# A derived name that itself looks like a placeholder is never a name.
ADDRESSY = re.compile(r"(?i)(?:^|_)(?:unk|unknown|pad|field|gap|rva|vfunc|slot)_?(?:0x)?[0-9a-f]*$|0x[0-9a-f]")
WIDTHS = {
    1: ("char", "signed char", "unsigned char", "bool", "Bool", "Byte", "UnsignedByte", "BYTE", "Char",
        "UnsignedChar", "CHAR", "UCHAR", "uint8_t", "int8_t", "UINT8", "INT8"),
    2: ("short", "unsigned short", "short int", "Short", "UnsignedShort", "WORD", "WideChar", "wchar_t", "USHORT",
        "SHORT", "int16_t", "uint16_t", "UINT16", "INT16"),
    4: ("int", "unsigned", "unsigned int", "signed int", "long", "unsigned long", "long int", "Int", "UnsignedInt",
        "Real", "float", "DWORD", "UINT", "ULONG", "LONG", "BOOL", "Long", "UnsignedLong", "ObjectID",
        "DrawableID", "NameKeyType", "Int32", "UnsignedInt32", "uint32_t", "int32_t", "HRESULT", "HANDLE",
        "size_t", "UnsignedInt32", "Color", "AsciiString", "UnicodeString", "UpdateSleepTime"),
    8: ("double", "Real64", "__int64", "unsigned __int64", "Int64", "UnsignedInt64", "LARGE_INTEGER",
        "Coord2D", "ICoord2D", "Vector2"),
    12: ("Coord3D", "ICoord3D", "Vector3", "RGBColor"),
    16: ("Vector4", "Quaternion", "RGBAColorReal", "Region2D", "IRegion2D"),
}
WIDTH_OF = {name: size for size, names in WIDTHS.items() for name in names}


def placeholder_offset(name):
    """The offset a `0x`-hex offset-shaped member name spells, else None (decimal and bare-hex are ambiguous)."""
    if not debt_inventory.is_offset_shaped(name):
        return None
    m = HEX_NAME.search(name)
    return int(m.group(1), 16) if m else None


def lower_first(text):
    return text[:1].lower() + text[1:]


def member_name(stem):
    """`m_` + lowerCamel of an accessor or INI token stem; None when that is not a clean identifier."""
    stem = re.sub(r"[^A-Za-z0-9_]", "", stem or "")
    if not stem or not stem[0].isalpha():
        return None
    name = "m_" + lower_first(stem)
    return name if valid_name(name) else None


def valid_name(name):
    return bool(name and IDENT.match(name) and not debt_inventory.is_offset_shaped(name)
                and not ADDRESSY.search(name))


class SourceModel:
    """Data members of the non-Draft, non-vendored classes of a {path: text} tree."""

    def __init__(self, files, policy=None):
        policy = policy or debt_inventory.Policy.from_config()
        self.files = files
        self.members = defaultdict(list)       # class leaf -> [Member]
        self.owners = defaultdict(set)         # class leaf -> {qualified owner}
        self.asserts = {}                      # (class leaf, member) -> offset
        self.enum_names = set()
        self.enums = []
        for path in sorted(files):
            if not debt_inventory.kind_of(path) or policy.vendored_path(path) or path.startswith(debt_inventory.DRAFT):
                continue
            text = files[path]
            if "class" not in text and "struct" not in text and "enum" not in text and "offsetof" not in text:
                continue
            source = debt_inventory.lex(text)
            for m in debt_inventory.class_members(path, source):
                leaf = m.owner.rsplit("::", 1)[-1]
                self.members[leaf].append(m)
                self.owners[leaf].add(m.owner)
            if "enum" in text:
                for e in debt_inventory.enums(path, source):
                    self.enums.append(e)
                    self.enum_names.add(e.name)
            if "offsetof" in text:
                self.asserts.update(debt_inventory.offset_asserts(source.code))

    def leaf(self, cls):
        return cls.rsplit("::", 1)[-1]

    def declared(self, cls):
        return self.members.get(self.leaf(cls), [])

    def owner(self, cls):
        """The one qualified owner of CLS's leaf name, or None when unknown or ambiguous."""
        found = self.owners.get(self.leaf(cls), set())
        return next(iter(found)) if len(found) == 1 else None

    def placeholders(self, cls, offset):
        return [m for m in self.declared(cls) if placeholder_offset(m.name) == offset]

    def has_name(self, cls, name):
        return any(m.name == name for m in self.declared(cls))

    def pointer(self, member):
        lines = self.files.get(member.path, "").split("\n")
        text = lines[member.line - 1] if 0 < member.line <= len(lines) else ""
        return bool(re.search(r"[*&]\s*(?:const\s+)?" + re.escape(member.name) + r"\b", text))

    def width(self, member):
        if member.array:
            return None
        if self.pointer(member):
            return 4
        base = " ".join(w for w in member.type.split() if w not in ("const", "volatile", "mutable", "static"))
        if base in WIDTH_OF:
            return WIDTH_OF[base]
        if base.startswith("enum ") or base in self.enum_names:
            return 4
        return None


def tree_files(root, revision="HEAD", prefixes=("src/", "include/")):
    return debt_inventory.git_tree_files(root, revision, prefixes)


def aggregate(candidates, model):
    """(ready rows, report). Ready rows are COLUMNS tuples, one per unique (declaring class, offset) interval."""
    filtered = Counter()
    applied, conflicts, kept = [], [], []
    for c in candidates:
        width = c.get("width")
        if width == "enum":
            kept.append(dict(c, owner=c["cls"], member=c.get("current")))
            continue
        owner = model.owner(c["cls"])
        if owner is None:
            filtered["class not declared once outside Draft/" if not model.owners.get(model.leaf(c["cls"]))
                     else "class name declared by several classes"] += 1
            continue
        name, offset = c["name"], c["offset"]
        if not valid_name(name):
            filtered["derived name is not a clean identifier"] += 1
            continue
        asserted = model.asserts.get((model.leaf(owner), name))
        holes = model.placeholders(owner, offset)
        if model.has_name(owner, name):
            row = {"class": owner, "name": name, "offset": offset, "kind": c["kind"], "locator": c["locator"]}
            if asserted == offset or (asserted is None and not holes):
                applied.append(dict(row, interval="same" if asserted == offset else "unproven"))
            else:
                conflicts.append(dict(row, conflict="name already declared at another interval" if holes or
                                      asserted is not None else "name already declared"))
            continue
        other = sorted(m for (cls, m), v in model.asserts.items() if cls == model.leaf(owner) and v == offset)
        if other:
            conflicts.append({"class": owner, "name": name, "offset": offset, "kind": c["kind"],
                              "locator": c["locator"], "conflict": f"interval already named {other[0]}"})
            continue
        if not holes:
            filtered["no 0x placeholder at the offset declared directly in the class (inherited or unplaced)"] += 1
            continue
        if len(holes) > 1:
            filtered["several placeholders at one offset (union alias)"] += 1
            continue
        member_width = model.width(holes[0])
        if member_width is None:
            filtered["placeholder width unknown (array, aggregate or unknown type)"] += 1
            continue
        if isinstance(width, int) and width != member_width:
            conflicts.append({"class": owner, "name": name, "offset": offset, "kind": c["kind"],
                              "locator": c["locator"],
                              "conflict": f"access width {width} differs from placeholder width {member_width}"})
            continue
        kept.append(dict(c, owner=owner, member=holes[0].name, width=member_width))
    by_interval, by_name = defaultdict(list), defaultdict(set)
    for c in kept:
        by_interval[(c["owner"], c["offset"], c["width"] == "enum")].append(c)
        by_name[(c["owner"], c["name"])].add(c["offset"])
    ready = []
    for (owner, offset, _), group in sorted(by_interval.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        names = sorted({c["name"] for c in group})
        if len(names) > 1:
            conflicts.append({"class": owner, "name": "|".join(names), "offset": offset,
                              "kind": "+".join(sorted({c["kind"] for c in group})),
                              "locator": ";".join(sorted({c["locator"] for c in group})),
                              "conflict": "sources disagree on the interval's name"})
            continue
        if len(by_name[(owner, names[0])]) > 1:
            filtered["one name proposed for several intervals (alias)"] += 1
            continue
        ready.append((owner, names[0], f"{offset:#x}" if group[0]["width"] != "enum" else str(offset),
                      str(group[0]["width"]), "+".join(sorted({c["kind"] for c in group})),
                      ";".join(sorted({c["locator"] for c in group}))))
    named = {(r[0], int(r[2], 16)) for r in ready if r[3] != "enum"}
    unknown = Counter()
    for leaf, members in model.members.items():
        for m in members:
            if debt_inventory.is_offset_shaped(m.name) and m.typed:
                off = placeholder_offset(m.name)
                if off is None or (m.owner, off) not in named:
                    unknown[m.owner] += 1
    report = {
        "candidates": len(candidates),
        "by_kind": dict(sorted(Counter(c["kind"] for c in candidates).items())),
        "ready": len(ready),
        "ready_by_kind": dict(sorted(Counter(r[4] for r in ready).items())),
        "filtered": dict(sorted(filtered.items())),
        "already_applied": sorted((a["class"], a["name"], a["offset"], a["interval"], a["kind"], a["locator"])
                                  for a in applied),
        "conflicts": sorted((c["class"], c["name"], c["offset"], c["conflict"], c["kind"], c["locator"])
                            for c in conflicts),
        "unknown_no_source": {"members": sum(unknown.values()), "classes": len(unknown),
                              "top_classes": sorted(unknown.items(), key=lambda kv: (-kv[1], kv[0]))[:50]},
    }
    return ready, report


def harvest(files, root, image, matched=()):
    """Run every harvester. FILES: {path: text} of src/ and include/ at the measured commit; ROOT: its checkout
    (for reference/); IMAGE: the pinned retail image (pe_exports.Image) or None when baseline/game.dat is absent;
    MATCHED: [(owning source file, decorated name)] of the owned functions whose verdict is MATCH.
    Returns (ready rows, report) with each harvester's counts in report["harvesters"]."""
    from harvesters import accessors, fieldparse, modelconditions, pe_exports, zh_matched_body
    model = SourceModel(files)
    found, counts = [], {}
    if image is not None:
        exports = pe_exports.exports(image)
        counts["pe_exports"] = {"names": len(exports), "distinct_rvas": len({e.rva for e in exports})}
        retail = modelconditions.names(image)
        rows = modelconditions.candidates(retail, model.enums)
        counts["modelconditions"] = {"names": len(retail), "numbered_enumerators": len(rows)}
        found += [r for r in rows if not r["taken"]]
        rows, counts["accessors"] = accessors.candidates(image)
        found += rows
    rows, counts["fieldparse"] = fieldparse.candidates(files, root, image)
    found += rows
    rows, counts["zh_matched_body"] = zh_matched_body.candidates(files, root, list(matched))
    found += rows
    ready, report = aggregate(found, model)
    report["harvesters"] = counts
    report["baseline"] = "pinned retail image" if image is not None else "absent: retail harvesters not run"
    return ready, report
