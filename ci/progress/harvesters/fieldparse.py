"""FieldParse tables: retail offsets and the INI tokens that name them.

    python3 -B ci/progress/harvesters/fieldparse.py baseline/game.dat [ROOT]

Retail 1.06 stores each INI field table as 16-byte records { const char *token; parse function; const void *user;
int offset; } ended by an all-zero record (the first, at RVA 0x009B4EA8, starts with `Animation` at offset 0x50).
`retail_tables()` finds every such run in .data and .rdata: a token pointer into .rdata naming an INI token, a
parse function inside .text and an offset below 0x10000.

`source_tables()` reads the `FieldParse X[] = { ... }` tables of a source tree with their owning class: the class
whose `buildFieldParse` body declares the table (or, for a table at file scope, adds it) with exactly one
`add(table, 0)`. A source table whose tokens equal one retail table, in order, takes its offsets from retail.

`candidates()` names the member at each retail offset of an owned table: from the Zero Hour reference table of the
same owner and token when that table spells `offsetof(Owner, m_name)` (`fieldparse:zh-offsetof`), else from the INI
token itself as `m_<token>` (`fieldparse:ini-token`, a lead for review).
"""
from collections import defaultdict
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
from harvesters import debt_inventory, member_name, pe_exports  # noqa: E402

FIRST_TABLE_RVA = 0x009B4EA8
TOKEN = re.compile(r"^[A-Za-z_][A-Za-z0-9_:.\- ]{0,63}$")
REFERENCE = "reference/CnC_Generals_Zero_Hour/GeneralsMD/Code/"


def retail_tables(image):
    """[(rva, [(token, offset), ...])] for every retail FieldParse table, in address order."""
    text, rdata = image.section(".text"), image.section(".rdata")
    base = image.base

    def entry(rva):
        words = [image.u32(rva + 4 * i) for i in range(4)]
        if None in words:
            return None
        name, parse, _user, offset = words
        if not (rdata.rva + base <= name < rdata.rva + base + rdata.vsize):
            return None
        if not (text.rva + base <= parse < text.rva + base + text.vsize) or offset >= 0x10000:
            return None
        token = image.cstring(name - base, limit=64)
        return (token, offset) if token is not None and TOKEN.match(token) else None

    tables = []
    for name in (".data", ".rdata"):
        section = image.section(name)
        rva, end = section.rva, section.rva + min(section.rawsize, section.vsize) - 16
        while rva < end:
            first = entry(rva)
            if not first:
                rva += 4
                continue
            start, rows = rva, []
            while True:
                found = entry(rva)
                if not found:
                    break
                rows.append(found)
                rva += 16
            if image.bytes_at(rva, 16) == b"\0" * 16:
                tables.append((start, rows))
    return tables


def _string(token):
    m = re.match(r'^(?:L)?"((?:\\.|[^"\\])*)"$', token)
    return m.group(1) if m else None


def _builders(values, tokens):
    """[(owner, body start, body end)] for every `X::buildFieldParse(...) { ... }` body."""
    found = []
    for i in range(len(values) - 3):
        if values[i + 1:i + 3] == ["::", "buildFieldParse"] and tokens[i].kind == "word":
            j = i + 3
            while j < len(values) and values[j] not in ("{", ";"):
                j += 1
            if j < len(values) and values[j] == "{":
                end = debt_inventory.matching(values, j)
                if end is not None:
                    found.append((values[i], j, end))
    return found


def _adds(values, start, stop):
    """{table name: [offset tokens]} of `.add(table, offset)` / `->add(...)` calls in [start, stop)."""
    adds = defaultdict(list)
    for k in range(start, stop - 3):
        if values[k] in (".", "->") and values[k + 1:k + 3] == ["add", "("]:
            close = debt_inventory.matching(values, k + 2)
            if close is None:
                continue
            args = values[k + 3:close]
            comma = args.index(",") if "," in args else len(args)
            head = args[:comma]
            if head and all(w == "::" or re.match(r"^\w+$", w) for w in head):
                # `p.add(table)` (Zero Hour's default argument) adds the table at offset 0.
                adds["".join(head).rsplit("::", 1)[-1]].append(tuple(args[comma + 1:]) or ("0",))
    return adds


def source_tables(path, text):
    """[(owner or None, table name, line, [(token, offset tokens, line)])] for every FieldParse table in TEXT."""
    source = debt_inventory.lex(text)
    tokens = debt_inventory._code_tokens(source)
    values = [t.value for t in tokens]
    builders = _builders(values, tokens)
    file_adds = _adds(values, 0, len(values))
    out = []
    for table in debt_inventory.fieldparse_tables(path, source):
        name = table.name.rsplit("::", 1)[-1]
        at = next((i for i, t in enumerate(tokens) if t.line == table.line and t.value == "FieldParse"), None)
        enclosing = [b for b in builders if at is not None and b[1] < at < b[2]]
        owner = None
        if enclosing:
            adds = _adds(values, enclosing[0][1], enclosing[0][2]).get(name, [])
            if adds == [("0",)]:
                owner = enclosing[0][0]
        else:
            claims = [(o, off) for o, s, e in builders for off in _adds(values, s, e).get(name, [])]
            if len(claims) == 1 and claims[0][1] == ("0",) and len(file_adds.get(name, [])) == 1:
                owner = claims[0][0]
        entries = _entries(tokens, values, table)
        out.append((owner, name, table.line, entries))
    return out


def _entries(tokens, values, table):
    """(token string, offset tokens, line) for each initializer of TABLE, read again with its first field."""
    start = next(i for i, t in enumerate(tokens) if t.line == table.line and t.value == "FieldParse")
    k = start
    while values[k] != "=":
        k += 1
    brace = k + 1
    end = debt_inventory.matching(values, brace)
    rows, k = [], brace + 1
    while end is not None and k < end:
        if values[k] != "{":
            k += 1
            continue
        close = debt_inventory.matching(values, k)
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
        if len(fields) >= 4 and len(fields[0]) == 1:
            token = _string(values[fields[0][0]])
            if token is not None:
                rows.append((token, tuple(values[m] for m in fields[3]), tokens[fields[0][0]].line))
        k = close + 1
    return rows


def offsetof_member(offset_tokens):
    """(class, member) of `offsetof(C, m)`, else None."""
    f = list(offset_tokens)
    if len(f) >= 6 and f[0] == "offsetof" and f[1] == "(" and f[-1] == ")" and "," in f:
        comma = f.index(",")
        member = f[comma + 1:-1]
        if len(member) == 1 and re.match(r"^\w+$", member[0]):
            return "".join(f[2:comma]).rsplit("::", 1)[-1], member[0]
    return None


def reference_names(root):
    """{(owner, token): {member}} from the Zero Hour reference tables that spell offsetof(Owner, member)."""
    names = defaultdict(set)
    base = Path(root) / REFERENCE
    if not base.is_dir():
        return names
    for path in sorted(base.rglob("*.cpp")):
        text = path.read_bytes().decode("latin-1")
        if "FieldParse" not in text:
            continue
        rel = path.relative_to(root).as_posix()
        for owner, _name, _line, entries in source_tables(rel, text):
            for token, offset, _ in entries:
                found = offsetof_member(offset)
                if found and owner and found[0] == owner:
                    names[(owner, token)].add(found[1])
    return names


def matched(source, retail):
    """{source table index: retail offsets} for owned source tables whose token sequence equals retail tables that
    all agree on the offsets."""
    by_tokens = defaultdict(set)
    for rva, rows in retail:
        by_tokens[tuple(t for t, _ in rows)].add((tuple(o for _, o in rows), rva))
    out = {}
    for n, (_path, owner, _name, _line, entries) in enumerate(source):
        if not owner or not entries:
            continue
        found = by_tokens.get(tuple(t for t, _, _ in entries), set())
        offsets = {o for o, _ in found}
        if len(offsets) == 1:
            out[n] = (next(iter(offsets)), min(rva for _, rva in found))
    return out


def candidates(files, root, image):
    """Member-name candidates from every source table matched to a retail table, plus counts."""
    retail = retail_tables(image) if image is not None else []
    source = []
    for path in sorted(files):
        if path.startswith("src/") and path.endswith(".cpp") and "FieldParse" in files[path]:
            for owner, name, line, entries in source_tables(path, files[path]):
                source.append((path, owner, name, line, entries))
    zh = reference_names(root)
    pairs = matched(source, retail)
    rows = []
    for n, (offsets, rva) in sorted(pairs.items()):
        path, owner, name, line, entries = source[n]
        for (token, written, at), offset in zip(entries, offsets):
            if offset == 0 and written in (("0",), ()):
                continue
            locator = f"game.dat:{rva:#010x} {token} ({path}:{at})"
            for member in sorted(zh.get((owner, token), ())):
                rows.append({"cls": owner, "name": member, "offset": offset, "width": None,
                             "kind": "fieldparse:zh-offsetof", "locator": locator})
            derived = member_name(token)
            if derived and not zh.get((owner, token)):
                rows.append({"cls": owner, "name": derived, "offset": offset, "width": None,
                             "kind": "fieldparse:ini-token", "locator": locator})
    counts = {"retail_tables": len(retail), "retail_entries": sum(len(r) for _, r in retail),
              "source_tables": len(source), "owned_source_tables": sum(1 for s in source if s[1]),
              "matched_tables": len(pairs), "zh_named_tokens": len(zh)}
    return rows, counts


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    image = pe_exports.Image.open(argv[0] if argv else "baseline/game.dat")
    tables = retail_tables(image)
    first = next((rows for rva, rows in tables if rva == FIRST_TABLE_RVA), None)
    print(f"{len(tables)} retail FieldParse tables, {sum(len(r) for _, r in tables)} entries; "
          f"first at {FIRST_TABLE_RVA:#x}: {first[0] if first else None}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
