#!/usr/bin/env python3
"""Class A codemod: C-style `(Enum)N` casts of an integer literal -> the one enumerator with that value.

Consumes the `enum_cast` rows of tools/gates/debt_inventory.py (C-style casts only, so `Enum(0)` functional casts
and `: Type(0)` member initializers are never rows). The inventory already refuses enums with several definitions,
sentinel or opaque enums (`FORCE_*_LONG*`: `ObjectID`, `DrawableID`, `NameKeyType`, `ParticleSystemID`, ... and
`UpdateSleepTime`), `ModelConditionFlagType`, values held by zero or several enumerators (double zeros and
duplicate aliases) and values held only by a `_0x<HEX>` placeholder. On each eligible row this codemod also requires:

- every enumerator initializer of the enum is a literal constant expression (an initializer naming another
  enumerator or macro, as in `ObjectStatusTypes` or `AICommandType`, refuses the whole enum);
- the enum is defined at global scope (not inside a class, namespace or function), so its enumerators need no
  qualification, and no other enum or macro in the tree spells the same enumerator name;
- the defining header is in the translation unit's include closure through an include above the cast (or the
  enum is defined earlier in the same file), so the enumerator is in scope;
- the cast is outside preprocessor directives, sits on one line with nothing but spaces between its tokens, and
  the file is not line-frozen (`__LINE__` / `#line`) and has no line splices or trigraphs.

The rewrite replaces exactly the `(Enum)N` token span, so line count, comments and formatting are untouched.

  enum_literals.py [--rev REV] [--files PATH[:LINE] ...] [--batch-size N] [--dry-run|--apply] [--verify] [--json F]
"""

from collections import defaultdict
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import codemods  # noqa: E402
from codemods import Plan, Site, Spans, IncludeClosure, debt_inventory, lex, matching, directive_tokens  # noqa: E402

NAME = "enum_literals"
ENUM_BODY = re.compile(r"\benum\b\s*(?:\w+\s*)?\{([^{}]*)\}")
COMMENTS = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
DEFINE = re.compile(r"^[ \t]*#[ \t]*define[ \t]+(\w+)", re.M)
ENUMERATOR = re.compile(r"(?:^|,)\s*([A-Za-z_]\w*)")
CAST_TEXT = r"^\(\s*{name}\s*\)\s*(?:-\s*)?{literal}$"
REASONS = (
    (re.compile(r"^\d+ definitions of "), "enum has several definitions"),
    (re.compile(r"^0 enumerators have value "), "no enumerator has the value"),
    (re.compile(r"^\d+ enumerators have value "), "several enumerators have the value (duplicate or double zero)"),
)


def reason_class(reason):
    for pattern, label in REASONS:
        if pattern.match(reason):
            return label
    return reason


class TreeNames:
    """Every enumerator name and macro name spelled anywhere in the tree (a skip-only over-approximation)."""

    def __init__(self, files, policy=None):
        policy = policy or debt_inventory.Policy.from_config()
        self.enumerators = defaultdict(int)
        self.macros = set()
        for path, text in files.items():
            if debt_inventory.kind_of(path) is None:
                continue
            if "#" in text:
                self.macros.update(DEFINE.findall(text))
            if "enum" not in text:
                continue
            for body in ENUM_BODY.findall(COMMENTS.sub(" ", text)):
                # Drop initializers so only the declared names remain.
                flat = re.sub(r"=[^,]*", "", body)
                for name in ENUMERATOR.findall(flat):
                    self.enumerators[name] += 1


class EnumFacts:
    """Where and how one enum is defined."""

    def __init__(self, enum, literal, scope):
        self.enum = enum
        self.literal = literal  # every initializer is a literal constant expression
        self.scope = scope  # "global", "class", "namespace" or "local"


def enum_definition_facts(path, text, name):
    """EnumFacts for the single definition of enum NAME in PATH, or None."""
    source = lex(text)
    found = [e for e in debt_inventory.enums(path, source) if e.name == name or e.name.rsplit("::", 1)[-1] == name]
    if len(found) != 1:
        return None
    enum = found[0]
    skip = directive_tokens(source)
    idx = [i for i, t in enumerate(source.tokens) if i not in skip]
    values = [source.tokens[i].value for i in idx]
    kinds = [source.tokens[i].kind for i in idx]
    lines = [source.tokens[i].line for i in idx]
    start = None
    for k, v in enumerate(values):
        if v != "enum" or lines[k] != enum.line:
            continue
        j = k + 1
        if j < len(values) and values[j] == name:
            j += 1
        if j < len(values) and values[j] == "{":
            end = matching(values, j)
            if end is not None and (values[k + 1] == name or values[end + 1:end + 2] == [name]):
                start = (k, j, end)
                break
    if start is None:
        return None
    k, open_, close = start
    literal = True
    depth, after_eq = 0, False
    for m in range(open_ + 1, close):
        v = values[m]
        if v == "(":
            depth += 1
        elif v == ")":
            depth -= 1
        if v == "," and depth == 0:
            after_eq = False
        elif v == "=" and depth == 0:
            after_eq = True
        elif after_eq and kinds[m] == "word":
            literal = False
    return EnumFacts(enum, literal, _scope(values, kinds, k))


def _scope(values, kinds, at):
    """Innermost non-linkage brace scope enclosing token AT: global, class, namespace or local."""
    stack = []
    for m in range(at):
        v = values[m]
        if v == "{":
            back = m - 1
            words = []
            while back >= 0 and values[back] not in (";", "{", "}"):
                words.append(values[back])
                back -= 1
            if "namespace" in words:
                stack.append("namespace")
            elif any(w in ("class", "struct", "union") for w in words) and "enum" not in words and ")" not in words:
                stack.append("class")
            elif "extern" in words and not any(w == ")" for w in words):
                stack.append("linkage")
            elif "enum" in words or "=" in words:
                stack.append("init")
            else:
                stack.append("local")
        elif v == "}" and stack:
            stack.pop()
    for kind in reversed(stack):
        if kind != "linkage":
            return "class" if kind == "class" else "namespace" if kind == "namespace" else "local"
    return "global"


def definition_files(files, name):
    pattern = re.compile(r"\benum\s+" + re.escape(name) + r"\b|\}\s*" + re.escape(name) + r"\s*;")
    return [p for p, t in files.items() if debt_inventory.kind_of(p) and name in t and pattern.search(t)]


def cast_tokens(source, line, name, literal, negative):
    """Indices of `(` for every `( NAME ) [-] LITERAL` on LINE."""
    values = source.ordered
    out = []
    for i, t in enumerate(source.tokens):
        if t.line != line or values[i] != "(" or i + 3 >= len(values):
            continue
        if values[i + 1] != name or values[i + 2] != ")":
            continue
        k = i + 3
        if negative:
            if values[k] != "-":
                continue
            k += 1
        if k < len(values) and values[k] == literal:
            out.append((i, k))
    return out


def build_plan(files, inv, *, names=None, closure=None, policy=None):
    plan = Plan(NAME)
    rows = inv.by_cohort("enum_cast")
    plan.lexical_hits = len(rows)
    names = names or TreeNames(files, policy)
    closure = closure or IncludeClosure(files)
    facts_cache, lexed, frozen = {}, {}, {}

    def facts(name):
        if name not in facts_cache:
            defs = [(p, f) for p in definition_files(files, name)
                    if (f := enum_definition_facts(p, files[p], name)) is not None]
            facts_cache[name] = defs[0] if len(defs) == 1 else (None, len(defs))
        return facts_cache[name]

    def source_of(path):
        if path not in lexed:
            lexed[path] = lex(files[path])
            frozen[path] = bool(debt_inventory.line_frozen_rows(path, lexed[path]))
        return lexed[path]

    groups = defaultdict(list)
    for row in rows:
        groups[(row.path, row.line, row.detail)].append(row)
    for (path, line, detail), group in sorted(groups.items()):
        eligible = [r for r in group if r.eligible]
        for row in group:
            if not row.eligible:
                plan.skip(reason_class(row.reason) or "not eligible", row)
        if not eligible:
            continue
        m = re.match(r"^\((\w+)\)(-?)(\S+)$", detail)
        if not m:
            for row in eligible:
                plan.skip("inventory row is malformed", row)
            continue
        name, negative, literal = m.group(1), bool(m.group(2)), m.group(3)
        enumerator = eligible[0].reason

        def skip_all(reason):
            for row in eligible:
                plan.skip(reason, row)

        where, enum_facts = facts(name)
        if where is None:
            skip_all("enum definition not found exactly once")
            continue
        if not enum_facts.literal:
            skip_all("an enumerator initializer is not a literal (names another enumerator or macro)")
            continue
        if enum_facts.scope != "global":
            skip_all(f"enum is defined inside a {enum_facts.scope} scope (enumerators need qualification)")
            continue
        if names.enumerators.get(enumerator, 0) != 1:
            skip_all("another enum in the tree spells the same enumerator name")
            continue
        if enumerator in names.macros:
            skip_all("a macro in the tree has the enumerator's name")
            continue
        text = files[path]
        source = source_of(path)
        if frozen[path]:
            skip_all("line-frozen file")
            continue
        if not (where in closure.reach(path, before_line=line)
                or (where == path and enum_facts.enum.line < line)):
            skip_all("the enum's header is not included above the cast (enumerator not in scope)")
            continue
        found = cast_tokens(source, line, name, literal, negative)
        if len(found) != len(group):
            skip_all("cast tokens on the line do not pair with the inventory rows")
            continue
        inside = directive_tokens(source)
        spans = Spans(text, source)
        pattern = re.compile(CAST_TEXT.format(name=re.escape(name), literal=re.escape(literal)))
        for row, (first, last) in zip(group, found):
            if not row.eligible:
                continue
            if first in inside:
                plan.skip("cast is inside a preprocessor directive", row)
                continue
            if source.tokens[first].line != source.tokens[last].line:
                plan.skip("cast spans lines", row)
                continue
            span = spans.tokens(first, last)
            if span is None:
                plan.skip("file has line splices or trigraphs", row)
                continue
            start, stop = span
            old = text[start:stop]
            if not pattern.match(old):
                plan.skip("cast text holds something other than its tokens and spaces", row)
                continue
            plan.sites.append(Site(path, line, start, stop, old, enumerator, detail))
    return plan


def main(argv=None):
    return codemods.main(NAME, build_plan, argv)


if __name__ == "__main__":
    sys.exit(main())
