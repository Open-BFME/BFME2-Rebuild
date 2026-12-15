#!/usr/bin/env python3
"""Class A codemod: bare `FieldParse` offsets -> `offsetof(Owner, member)`.

Consumes the `fieldparse` rows of tools/gates/debt_inventory.py. The inventory already decides the owner (the only
`X::buildFieldParse` that calls `<p>.add(table, 0)` / `<p>->add(table, 0)` exactly once, token-matched, so
`parse.add(T,0)`, `Class::table` arguments and qualified `FieldParse Class::table[] = {` definitions all count) and
refuses shared tables, sub-object tables added at a non-zero offset, numeric zero, `INT * sizeof(T)` strides, other
arithmetic, non-public members and line-frozen files. On each eligible row this codemod additionally requires:

- every offset assertion in the tree (any spelling: `typedef char X[(offsetof(C, m) == N) ? 1 : -1]`, unparenthesized,
  unspaced, `&&`-joined, multi-line, reversed `N == offsetof(...)`, dotted or indexed designators) names exactly one
  member of the owner at that offset, and that member has no conflicting assertion;
- the owner is not a nested class and its short name is defined once in the tree;
- an assertion for the member is visible to the translation unit before the table (in its include closure, or
  earlier in the file), which also proves `offsetof` and the class definition are in scope there;
- the literal is the whole fourth field of a brace entry on that line, in a file with no line splices or trigraphs.

The rewrite replaces only that literal token, so line count, comments and formatting are untouched.

  fieldparse_offsetof.py [--rev REV] [--files PATH[:LINE] ...] [--batch-size N] [--dry-run|--apply] [--verify] [--json F]
"""

from collections import defaultdict
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import codemods  # noqa: E402
from codemods import Plan, Site, Spans, IncludeClosure, debt_inventory, lex, matching  # noqa: E402

NAME = "fieldparse_offsetof"
PILOT = ("src/Code/GameEngine/Source/GameLogic/Object/Contain/TransportContain.cpp", 210)
PILOT_LANDED = "offsetof(TransportContainModuleData, m_slots)"
CLASS_DEF = re.compile(r"\b(?:class|struct|union)\s+(?:__declspec\s*\([^)]*\)\s*)?(\w+)\s*(?=\{|:(?!:))")
REASONS = (
    (re.compile(r"^\w+ has no offset assertion for "), "owner has no offset assertion at the literal"),
    (re.compile(r"^\w+ asserts \d+ members at "), "owner asserts several members at the literal"),
    (re.compile(r"^\w+::\w+ is not declared directly in "), "member is not declared directly in the owner"),
    (re.compile(r"^\w+::\w+ is private$"), "member is private (C2248)"),
    (re.compile(r"^\w+::\w+ is protected$"), "member is protected (C2248)"),
)


def reason_class(reason):
    for pattern, label in REASONS:
        if pattern.match(reason):
            return label
    return reason


# ---------------------------------------------------------------------------------------------------------------
# Offset assertions (every spelling)


def assertions(path, source):
    """[(owner, short owner, designator, value, line)] for every `offsetof(C, d) == N` / `N == offsetof(C, d)` in
    SOURCE's code tokens (comments are not tokens; preprocessor lines count)."""
    tokens = source.tokens
    values = source.ordered
    found = []
    for i, v in enumerate(values):
        if v != "offsetof" or i + 1 >= len(values) or values[i + 1] != "(":
            continue
        close = matching(values, i + 1)
        if close is None:
            continue
        inner = list(range(i + 2, close))
        depth, comma = 0, None
        for k in inner:
            w = values[k]
            if w in ("(", "[", "<"):
                depth += 1
            elif w in (")", "]", ">"):
                depth -= 1
            elif w == "," and depth == 0:
                comma = k
                break
        if comma is None:
            continue
        owner = "".join(values[k] for k in range(i + 2, comma))
        designator = "".join(values[k] for k in range(comma + 1, close))
        value = None
        if close + 2 < len(values) and values[close + 1] == "==" and debt_inventory.INT_LITERAL.match(values[close + 2]):
            value = values[close + 2]
        elif i >= 2 and values[i - 1] == "==" and debt_inventory.INT_LITERAL.match(values[i - 2]):
            value = values[i - 2]
        if value is None or not owner or not designator:
            continue
        stripped = codemods.normalize_qualified(owner)
        short = stripped.split("<", 1)[0].rsplit("::", 1)[-1]
        found.append((stripped, short, designator, int(value.rstrip("uUlL"), 0), tokens[i].line))
    return found


class AssertIndex:
    """Every offset assertion of a tree, by short owner name."""

    def __init__(self, files, policy=None):
        policy = policy or debt_inventory.Policy.from_config()
        self.by_owner = defaultdict(list)  # short owner -> [(designator, value, path, line)]
        self.class_defs = defaultdict(set)  # short class name -> {path}
        for path, text in files.items():
            if debt_inventory.kind_of(path) is None or policy.vendored_path(path):
                continue
            if "offsetof" in text:
                for _owner, short, designator, value, line in assertions(path, lex(text)):
                    self.by_owner[short].append((designator, value, path, line))
            for name in CLASS_DEF.findall(text):
                self.class_defs[name].add(path)

    def at(self, owner, value):
        return sorted({d for d, v, _, _ in self.by_owner.get(owner, ()) if v == value})

    def values(self, owner, member):
        return sorted({v for d, v, _, _ in self.by_owner.get(owner, ()) if d == member})

    def sites(self, owner, member):
        return [(p, line) for d, _, p, line in self.by_owner.get(owner, ()) if d == member]


def audit(files, policy=None):
    """Coverage of debt_inventory.OFFSET_ASSERT against the token-level scan: plain `offsetof(C, m) == N`
    assertions the inventory regex misses (dotted, indexed and template designators are not plain members)."""
    policy = policy or debt_inventory.Policy.from_config()
    total, plain, missed = 0, 0, []
    for path, text in sorted(files.items()):
        if debt_inventory.kind_of(path) is None or policy.vendored_path(path) or "offsetof" not in text:
            continue
        source = lex(text)
        regex = debt_inventory.offset_asserts(source.code)
        for owner, short, designator, value, line in assertions(path, source):
            total += 1
            if not re.match(r"^[A-Za-z_]\w*$", designator) or "<" in owner:
                continue
            plain += 1
            if regex.get((short, designator)) is None:
                missed.append((path, line, f"offsetof({owner}, {designator}) == 0x{value:X}"))
    return {"assertions": total, "plain": plain, "missed_by_inventory": missed}


# ---------------------------------------------------------------------------------------------------------------
# Site location


def field_four_token(source, line, literal):
    """Index into source.tokens of the single token LITERAL on LINE that is the whole fourth field of a brace
    entry nested directly in a `... [] = {` table, or (None, reason)."""
    tokens, values = source.tokens, source.ordered
    found = []
    for idx, tok in enumerate(tokens):
        if tok.line != line or tok.value != literal:
            continue
        depth, open_ = 0, None
        for k in range(idx - 1, -1, -1):
            w = values[k]
            if w in (")", "]", "}"):
                depth += 1
            elif w in ("(", "["):
                if depth == 0:
                    break
                depth -= 1
            elif w == "{":
                if depth == 0:
                    open_ = k
                    break
                depth -= 1
        if open_ is None:
            continue
        close = matching(values, open_)
        if close is None:
            continue
        fields, part, depth = [], [], 0
        for k in range(open_ + 1, close):
            w = values[k]
            if w in ("(", "[", "{"):
                depth += 1
            elif w in (")", "]", "}"):
                depth -= 1
            if w == "," and depth == 0:
                fields.append(part)
                part = []
            else:
                part.append(k)
        fields.append(part)
        if len(fields) < 4 or fields[3] != [idx]:
            continue
        # The entry must sit directly inside the table's `= {`.
        depth, outer = 0, None
        for k in range(open_ - 1, -1, -1):
            w = values[k]
            if w in (")", "]", "}"):
                depth += 1
            elif w in ("(", "[", "{"):
                if depth == 0:
                    outer = k if w == "{" else None
                    break
                depth -= 1
        if outer is None or outer < 1 or values[outer - 1] != "=":
            continue
        found.append(idx)
    if len(found) != 1:
        return None, ("literal is not the fourth field of exactly one table entry on its line" if not found else
                      "several identical fourth-field literals on one line")
    return found[0], ""


def nested_owner(source, owner):
    values = source.ordered
    for i in range(1, len(values) - 2):
        if values[i] == owner and values[i + 1:i + 3] == ("::", "buildFieldParse") and values[i - 1] == "::":
            return True
    return False


# ---------------------------------------------------------------------------------------------------------------
# Plan


def build_plan(files, inv, *, asserts=None, closure=None, policy=None):
    plan = Plan(NAME)
    rows = inv.by_cohort("fieldparse")
    plan.lexical_hits = len(rows)
    asserts = asserts or AssertIndex(files, policy)
    closure = closure or IncludeClosure(files)
    lexed = {}

    def source_of(path):
        if path not in lexed:
            lexed[path] = lex(files[path])
        return lexed[path]

    for row in sorted(rows, key=lambda r: (r.path, r.line)):
        if not row.eligible:
            plan.skip(reason_class(row.reason) or f"not eligible ({row.kind})", row)
            continue
        owner, _, member = row.reason.partition("::")
        literal = row.detail.rsplit(":", 1)[-1].strip()
        if not owner or not member or " " in literal:
            plan.skip("inventory row is malformed", row)
            continue
        value = int(literal.rstrip("uUlL"), 0)
        at = asserts.at(owner, value)
        if at != [member]:
            plan.skip(f"offset assertions name {len(at)} members of the owner at this offset", row)
            continue
        if asserts.values(owner, member) != [value]:
            plan.skip("conflicting offset assertions for the member", row)
            continue
        if len(asserts.class_defs.get(owner, ())) != 1:
            plan.skip("owner class name is defined more than once (or not found) in the tree", row)
            continue
        text = files[row.path]
        source = source_of(row.path)
        if nested_owner(source, owner):
            plan.skip("owner is a nested class", row)
            continue
        reach = closure.reach(row.path, before_line=row.line)
        visible = [(p, line) for p, line in asserts.sites(owner, member)
                   if p in reach or (p == row.path and line < row.line)]
        if not visible:
            plan.skip("no offset assertion for the member is visible to the TU before the table", row)
            continue
        idx, why = field_four_token(source, row.line, literal)
        if idx is None:
            plan.skip(why, row)
            continue
        span = Spans(text, source).tokens(idx, idx)
        if span is None:
            plan.skip("file has line splices or trigraphs", row)
            continue
        start, stop = span
        if text[start:stop] != literal:
            plan.skip("token span does not match the literal", row)
            continue
        plan.sites.append(Site(row.path, row.line, start, stop, literal, f"offsetof({owner}, {member})",
                               row.detail))
    return plan


def pilot_landed(files):
    return PILOT_LANDED in files.get(PILOT[0], "")


def main(argv=None):
    return codemods.main(NAME, build_plan, argv, pilot_landed=pilot_landed)


if __name__ == "__main__":
    sys.exit(main())
