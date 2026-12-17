"""Advisory source checks. They never change a source rule's status.

Run as `advisory_checks.py REPOSITORY BASE HEAD`; prints one JSON object {"rows": [...]} with a row per check:
{"id", "label", "status": "ok" | "unavailable", "findings": [...]}. A check that fails reports
"unavailable" on its own row, so "No findings" always means the check ran and found nothing.

- G3a Force-inline: `__forceinline` newly added in src/ (existing uses are left alone).
- G4b Type swaps: shadow_types, a declaration whose evidenced type was swapped.
- G4c Enum casts: new casts of a number to an enum that the enum_literal_cast ratchet leaves alone: a value that
  names exactly one enumerator (use it), or one that cannot be decided (an initializer that does not evaluate,
  or more than one definition).
- G5a Address regions: new hex-address comments and address-run identifiers, by retail section (rva_regions).
- G8a Descriptive names: new descriptive members (`descriptive-unverified`) and new real enumerators, which
  the naming gate allows but the debt card never credits as named.
"""

from collections import Counter
import json
import re
import sys

from cpp import Source, decode
import debt_inventory
from git_objects import Git
import name_table
import rva_regions
import shadow_types

MAX_BYTES = 1 << 20
ROWS = (
    ('G3a', 'Force-inline'),
    ('G4b', 'Type swaps'),
    ('G4c', 'Enum casts'),
    ('G5a', 'Address regions'),
    ('G8a', 'Descriptive names'),
)
VENDORED = debt_inventory.DEFAULT_VENDORED
HEX = re.compile(r'0[xX]([0-9A-Fa-f]{6,8})')


def changed_sources(git, base, head):
    """(path, old Source or None, new Source or None) for each changed, readable source or header."""
    for delta in git.diff(base, head):
        if not debt_inventory.kind_of(delta.path) or delta.path.startswith(VENDORED):
            continue
        sides = []
        for entry in (delta.old, delta.new):
            if entry is None or not entry.regular:
                sides.append(None)
                continue
            raw = git.blob(entry.oid, MAX_BYTES)[1]
            try:
                sides.append(Source(decode(raw), raw_strings=False) if raw is not None else None)
            except UnicodeDecodeError:
                sides.append(None)
        yield delta.path, *sides


def added(old, new, key):
    """Items of NEW (each with a KEY) beyond their count in OLD."""
    seen = Counter(key(item) for item in old)
    out = []
    for item in new:
        if seen[key(item)]:
            seen[key(item)] -= 1
        else:
            out.append(item)
    return out


def force_inline(git, base, head, files):
    found = []
    for path, old, new in files:
        if new is None or not path.startswith('src/'):
            continue
        before = [t for t in (old.tokens if old else ()) if t.value == '__forceinline']
        after = [t for t in new.tokens if t.value == '__forceinline']
        for token in after[len(before):] if len(after) > len(before) else ():
            found.append({'path': path, 'line': token.line, 'detail': '__forceinline added in src/'})
    return found


def type_swaps(git, base, head, files):
    return shadow_types.measure(git, base, head)


def enum_definitions(git, head, names):
    """{name: [Enum]} for the enums NAMES in the head tree (one pass over the headers that spell them)."""
    found = {name: [] for name in names}
    needles = re.compile(rb'\benum\s+(' + b'|'.join(re.escape(n.encode('ascii')) for n in sorted(names)) + rb')\b'
                         rb'|\}\s*(' + b'|'.join(re.escape(n.encode('ascii')) for n in sorted(names)) + rb')\s*;')
    entries = [(path, entry) for path, entry in git.tree(head, 'include', 'src')
               if entry.regular and debt_inventory.kind_of(path) and not path.startswith(VENDORED)]
    for (path, _), (_, raw) in zip(entries, git.blobs((e.oid for _, e in entries), MAX_BYTES)):
        if raw is None or not needles.search(raw):
            continue
        try:
            source = Source(decode(raw), raw_strings=False)
        except UnicodeDecodeError:
            continue
        for enum in debt_inventory.enums(path, source):
            if enum.name in found:
                found[enum.name].append(enum)
    return found


def enum_casts(git, base, head, files):
    pending = []
    for path, old, new in files:
        if new is None:
            continue
        before = debt_inventory.enum_literal_casts(old) if old else []
        after = debt_inventory.enum_literal_casts(new)
        pending += [(path, *item) for item in added(before, after, lambda item: item[1:])]
    if not pending:
        return []
    definitions = enum_definitions(git, head, {name for _, _, name, _ in pending})
    found = []
    for path, line, name, value in pending:
        verdict, reason = debt_inventory.resolve_enum_cast(definitions.get(name, []), value)
        if verdict == 'advisory':
            found.append({'path': path, 'line': line, 'detail': f'({name}){value}: {reason}'})
        elif verdict == 'fire':
            found.append({'path': path, 'line': line, 'detail': f'({name}){value} names {reason}; use the enumerator'})
    return found


def address_regions(git, base, head, files):
    found = []
    for path, old, new in files:
        if new is None:
            continue
        before = debt_inventory.hex_comment_rows(path, old) if old else []
        rows = added(before, debt_inventory.hex_comment_rows(path, new), lambda row: row.detail)
        for row in rows:
            region = rva_regions.region(int(HEX.match(row.detail)[1], 16))
            found.append({'path': path, 'line': row.line,
                          'detail': f'comment address {row.detail} ({region or "outside the image"})'})
        old_words = {t.value for t in old.tokens} if old else set()
        for token in new.tokens:
            if token.kind == 'word' and token.value not in old_words and rva_regions.ADDRESS_RUN.search(token.value):
                for run, region in rva_regions.address_runs(token.value):
                    found.append({'path': path, 'line': token.line,
                                  'detail': f'identifier {token.value} embeds {run} ({region or "outside the image"})'})
                old_words.add(token.value)
    return found


def descriptive_names(git, base, head, files):
    before = name_table.members_by_owner({p: o for p, o, _ in files if o is not None})
    after = name_table.members_by_owner({p: n for p, _, n in files if n is not None})
    enums_before = name_table.enums_by_name({p: o for p, o, _ in files if o is not None})
    enums_after = name_table.enums_by_name({p: n for p, _, n in files if n is not None})
    _, advisories = name_table.analyse(before, after, name_table.Tables(git, base),
                                       enums_before=enums_before, enums_after=enums_after)
    return [{'path': path, 'line': line, 'detail': f'{kind}: {name}'}
            for kind, places in sorted(advisories.items()) for path, line, name in places]


CHECKS = {'G3a': force_inline, 'G4b': type_swaps, 'G4c': enum_casts, 'G5a': address_regions,
          'G8a': descriptive_names}


def run(git, base, head):
    files = list(changed_sources(git, base, head))
    rows = []
    for key, label in ROWS:
        try:
            findings = CHECKS[key](git, base, head, files)
            rows.append({'id': key, 'label': label, 'status': 'ok', 'findings': findings})
        except Exception as exc:  # One failed check must not hide the others.
            rows.append({'id': key, 'label': label, 'status': 'unavailable', 'findings': [],
                         'reason': type(exc).__name__})
    return {'rows': rows}


if __name__ == '__main__':
    repository, base, head = sys.argv[1:]
    with Git(repository) as repo:
        print(json.dumps(run(repo, repo.tree_oid(base), repo.tree_oid(head)), ensure_ascii=True, sort_keys=True))
