"""Base-tree name tables and the G8 naming rules that consult them.

`config/member_names.tsv` names offset-shaped members and `config/enum_names.tsv` names placeholder enumerators.
Both are read from the BASE tree only, as regular files of bounded size: a row a pull request adds to its own
head never authorizes that pull request. A missing table is an empty table; an invalid, duplicate or ambiguous
table authorizes nothing and every naming change that needs it is refused until a maintainer repairs it.

The naming rules compare the data members (and enumerators) of every class the change touches, before and after:

1. A new descriptive member in an existing non-Draft class is allowed and counted as `descriptive-unverified`.
2. A typed OFFSET_SHAPED member may leave its class (renamed, turned into a byte array, or overlaid by a new
   descriptive alias in an anonymous union) only when each exit pairs 1:1 with a distinct new name from the
   member table for that class (matching the 0x offset the old name spells), or when the class gains as many
   0x-hex OFFSET_SHAPED names as it loses and no other name (a layout-fix respelling).
3. include/Draft/ is frozen: a new member there must be OFFSET_SHAPED or a member-table row.
4. Replacing a placeholder enumerator (<ENUM>_0x<HEX>) needs an enum-table row for that value.
5. Retyping a member without renaming it is always allowed.
"""

from collections import defaultdict
from dataclasses import dataclass
import re

import debt_inventory
import rva_regions

MEMBER_PATH = 'config/member_names.tsv'
ENUM_PATH = 'config/enum_names.tsv'
MEMBER_HEADER = ('declaring_qualified_class', 'derived_name', 'offset', 'width', 'source_kind', 'locator')
ENUM_HEADER = ('enum_name', 'value', 'derived_enumerator', 'source_kind', 'locator')
MAX_TABLE_BYTES = 4 << 20
MAX_ROWS = 50000
# The PR-6 harvesters (and '+'-joined multi-source agreements): INI FieldParse leads, true retail PE-export
# accessors, retail ModelConditionFlag table, matched-body Zero Hour token diffs, plus short canonical labels.
SOURCE_KINDS = frozenset({
    'fieldparse', 'pe_export', 'zero_hour',
    'accessor:get', 'accessor:set',
    'fieldparse:zh-offsetof', 'fieldparse:ini-token',
    'retail:modelcondition-table', 'zh:matched-body',
})
QUALIFIED = re.compile(r'[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*')
IDENT = re.compile(r'[A-Za-z_]\w*')
OFFSET = re.compile(r'0x[0-9A-Fa-f]{1,8}')
WIDTH = re.compile(r'[1-9][0-9]{0,6}')
VALUE = re.compile(r'-?(?:0x[0-9A-Fa-f]{1,8}|[0-9]{1,10})')
LOCATOR = re.compile(r'[\x21-\x7e](?:[\x20-\x7e]{0,2046}[\x21-\x7e])?')
HEX_NAME = re.compile(r'0x([0-9A-Fa-f]+)')
PLACEHOLDER = debt_inventory.PLACEHOLDER_ENUMERATOR
DRAFT = 'include/Draft/'
OVERRIDE = ('If this is a struct merge or a base-class move that keeps every offset, ask a maintainer to review '
            'it as an override.')


class TableError(Exception):
    """A base-tree name table is not usable."""


@dataclass(frozen=True)
class MemberRow:
    owner: str
    name: str
    offset: int
    width: int
    source_kind: str
    locator: str


@dataclass(frozen=True)
class EnumRow:
    enum: str
    value: int
    name: str
    source_kind: str
    locator: str


def offset_shaped(name):
    return debt_inventory.is_offset_shaped(name)


def _lines(raw, path, header):
    if raw is None:
        raise TableError(f'{path} exceeds {MAX_TABLE_BYTES} bytes.')
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as error:
        raise TableError(f'{path} is not UTF-8.') from error
    if text.startswith('﻿') or '\r' in text or (text and not text.endswith('\n')):
        raise TableError(f'{path} must be LF-terminated UTF-8 without a byte-order mark.')
    lines = text.split('\n')[:-1]
    if not lines or tuple(lines[0].split('\t')) != header:
        raise TableError(f'{path} must start with the header line ' + '\\t'.join(header) + '.')
    if len(lines) - 1 > MAX_ROWS:
        raise TableError(f'{path} has more than {MAX_ROWS} rows.')
    for number, line in enumerate(lines[1:], 2):
        cells = line.split('\t')
        if len(cells) != len(header) or any(not cell or cell != cell.strip() for cell in cells):
            raise TableError(f'{path}:{number} must have {len(header)} non-empty tab-separated fields.')
        yield number, cells


def _common(path, number, source_kind, locator):
    parts = source_kind.split('+')
    if not parts or any(part not in SOURCE_KINDS for part in parts) or len(parts) != len(set(parts)):
        raise TableError(f'{path}:{number} has an unknown source_kind {source_kind!r}.')
    if not LOCATOR.fullmatch(locator):
        raise TableError(f'{path}:{number} has an invalid locator.')


def _clean_name(path, number, name):
    if (not IDENT.fullmatch(name) or offset_shaped(name) or PLACEHOLDER.search(name)
            or debt_inventory.Policy().address_pattern.match(name) or rva_regions.ADDRESS_RUN.search(name)):
        raise TableError(f'{path}:{number} names {name!r}, which is not a descriptive identifier.')


def parse_members(raw, path=MEMBER_PATH):
    rows, by_name, by_offset = [], {}, {}
    for number, (owner, name, offset, width, source_kind, locator) in _lines(raw, path, MEMBER_HEADER):
        if not QUALIFIED.fullmatch(owner):
            raise TableError(f'{path}:{number} has an invalid declaring_qualified_class.')
        _clean_name(path, number, name)
        if not OFFSET.fullmatch(offset) or not WIDTH.fullmatch(width):
            raise TableError(f'{path}:{number} needs a 0x offset and a decimal width.')
        _common(path, number, source_kind, locator)
        row = MemberRow(owner, name, int(offset, 16), int(width), source_kind, locator)
        if (owner, name) in by_name:
            raise TableError(f'{path}:{number} repeats {owner}::{name}.')
        if (owner, row.offset) in by_offset:
            raise TableError(f'{path}:{number} gives {owner} offset {offset} a second name (ambiguous).')
        by_name[owner, name] = by_offset[owner, row.offset] = row
        rows.append(row)
    return tuple(rows)


def parse_enums(raw, path=ENUM_PATH):
    rows, by_name, by_value = [], set(), set()
    for number, (enum, value, name, source_kind, locator) in _lines(raw, path, ENUM_HEADER):
        if not QUALIFIED.fullmatch(enum) or not VALUE.fullmatch(value):
            raise TableError(f'{path}:{number} needs an enum name and an integer value.')
        _clean_name(path, number, name)
        _common(path, number, source_kind, locator)
        magnitude = value.lstrip('-')
        parsed = int(magnitude, 16) if magnitude.lower().startswith('0x') else int(magnitude, 10)
        row = EnumRow(enum, -parsed if value.startswith('-') else parsed, name, source_kind, locator)
        if (enum, name) in by_name:
            raise TableError(f'{path}:{number} repeats {enum}::{name}.')
        if (enum, row.value) in by_value:
            raise TableError(f'{path}:{number} gives {enum} value {value} a second name (ambiguous).')
        by_name.add((enum, name))
        by_value.add((enum, row.value))
        rows.append(row)
    return tuple(rows)


def _blob(repo, tree, path):
    """The bytes of the regular file PATH in TREE (None when absent), bounded by MAX_TABLE_BYTES."""
    entry = dict(repo.tree(tree, path)).get(path)
    if entry is None:
        return b''
    if not entry.regular:
        raise TableError(f'{path} is not a regular file.')
    return repo.blob(entry.oid, MAX_TABLE_BYTES)[1]


class Tables:
    """Both name tables of one base tree, read lazily. An absent file reads as a header-only table."""

    def __init__(self, repo=None, tree=None, *, members=None, enums=None):
        self.repo, self.tree = repo, tree
        self._members, self._enums = members, enums
        self._errors = {}

    @classmethod
    def from_text(cls, members='', enums=''):
        tables = cls()
        for kind, text, parse, header in (('members', members, parse_members, MEMBER_HEADER),
                                          ('enums', enums, parse_enums, ENUM_HEADER)):
            raw = (text or '\t'.join(header) + '\n').encode('utf-8')
            try:
                setattr(tables, '_' + kind, parse(raw))
            except TableError as error:
                tables._errors[kind] = str(error)
        return tables

    def _load(self, kind):
        if kind in self._errors:
            raise TableError(self._errors[kind])
        value = getattr(self, '_' + kind)
        if value is None:
            path, parse, header = ((MEMBER_PATH, parse_members, MEMBER_HEADER) if kind == 'members'
                                   else (ENUM_PATH, parse_enums, ENUM_HEADER))
            try:
                raw = _blob(self.repo, self.tree, path) if self.repo is not None else b''
                value = parse(raw if raw != b'' else ('\t'.join(header) + '\n').encode('ascii'), path)
            except TableError as error:
                self._errors[kind] = str(error)
                raise
            setattr(self, '_' + kind, value)
        return value

    def members(self):
        return self._load('members')

    def enums(self):
        return self._load('enums')

    def member_rows(self, owner, owners):
        """Rows naming OWNER: its exact qualified name, or its unqualified name when no other class the change
        touches shares that name (a unique declaring class)."""
        leaf = owner.rsplit('::', 1)[-1]
        unique = sum(o.rsplit('::', 1)[-1] == leaf for o in owners) == 1
        return {row.name: row for row in self.members()
                if row.owner == owner or (unique and '::' not in row.owner and row.owner == leaf)}

    def enum_rows(self, enum):
        leaf = enum.rsplit('::', 1)[-1]
        return [row for row in self.enums() if row.enum in (enum, leaf)]


@dataclass(frozen=True)
class Block:
    path: str
    line: int
    message: str
    remedy: str


def _hex(name):
    match = HEX_NAME.search(name)
    return int(match[1], 16) if match else None


def _pair(exits, gained, rows):
    """Pair each exit with a distinct gained table name; an exit spelling 0x<hex> needs that row's offset."""
    free = [name for name in gained if name in rows]
    for member in sorted(exits, key=lambda m: _hex(m.name) is None):
        wanted = _hex(member.name)
        match = next((name for name in free if wanted is None or rows[name].offset == wanted), None)
        if match is None:
            return False
        free.remove(match)
    return True


def members_by_owner(sides):
    """{owner: {name: Member}} over the classes in SIDES ({path: Source}), first declaration of a name kept."""
    found = defaultdict(dict)
    for path, source in sides.items():
        for member in debt_inventory.class_members(path, source):
            found[member.owner].setdefault(member.name, member)
    return found


def enums_by_name(sides):
    found = {}
    for path, source in sides.items():
        for enum in debt_inventory.enums(path, source):
            found.setdefault(enum.name, enum)
    return found


def _same_union_overlay(g1, g2):
    """True when two anonymous-aggregate group paths overlay each other inside a shared anonymous union."""
    if '/union@' not in g1 or '/union@' not in g2:
        return False
    p1 = [p for p in g1.split('/') if p]
    p2 = [p for p in g2.split('/') if p]
    shared = 0
    while shared < len(p1) and shared < len(p2) and p1[shared] == p2[shared]:
        shared += 1
    if shared == 0:
        return False
    # They overlay iff they share a union segment where either one sits directly in that union
    # or they branch into different child arms immediately under that union.
    for idx in range(shared):
        if p1[idx].startswith('union@'):
            if idx == len(p1) - 1 or idx == len(p2) - 1:
                return True
            if idx == shared - 1:
                return True
    return False


def analyse(before, after, tables, *, enums_before=None, enums_after=None, renames=None):
    """(blocks, advisories) for the member maps BEFORE and AFTER ({owner: {name: Member}}).

    RENAMES maps a promoted Draft class name to its permanent name. ADVISORIES counts
    `descriptive-unverified` member births and new real enumerators, with their places."""
    renames = renames or {}
    before = {renames.get(owner, owner): members for owner, members in before.items()}
    blocks, advisories = [], defaultdict(list)
    owners = set(before) | set(after)
    for owner in sorted(owners):
        old, new = before.get(owner, {}), after.get(owner, {})
        if not new:
            continue  # The class left the edited files entirely.
        gained = [name for name in new if name not in old]
        named = [name for name in gained if not offset_shaped(name)]
        exits = [m for name, m in old.items() if offset_shaped(name) and m.typed
                 and (name not in new or new[name].byte_array)]
        for name, member in new.items():
            # union { T *m_unk0x14; T *m_guess; } or union { T *m_unk0x14; struct { T *m_guess; }; }:
            # a new descriptive alias over an existing typed offset member in an anonymous union.
            if (name in old and offset_shaped(name) and member.typed and old[name].typed and '/union@' in member.group
                    and any(_same_union_overlay(member.group, other.group) and other.name in named
                            for other in new.values())):
                exits.append(member)
        draft_births = [name for name in named if new[name].path.startswith(DRAFT)]
        rows = {}
        if exits or draft_births:
            try:
                rows = tables.member_rows(owner, owners)
            except TableError as error:
                for member in exits or [new[n] for n in draft_births]:
                    blocks.append(Block(member.path, member.line, f'The base name table cannot be used: {error}',
                                        'Ask a maintainer to repair the table on main.'))
                continue
        if exits:
            backed = [name for name in named if name in rows]
            table_ok = len(backed) == len(named) and len(backed) >= len(exits) and _pair(exits, backed, rows)
            respelled = (not named and all(not new[name].byte_array for name in gained if _hex(name) is not None)
                         and sum(1 for name in gained if offset_shaped(name) and _hex(name) is not None) == len(exits))
            if not (table_ok or respelled):
                anchor = new[gained[0]] if gained else min(new.values(), key=lambda m: (m.path, m.line))
                for member in exits:
                    where = ('became a byte array' if member.name in new and new[member.name].byte_array else
                             'is overlaid by a new name in a union' if member.name in new else 'left the class')
                    place = new.get(member.name, anchor)
                    blocks.append(Block(
                        place.path, place.line,
                        f'Typed offset member {owner}::{member.name} {where} without a matching '
                        f'{MEMBER_PATH} row.',
                        'Retype the member and keep its name (int m_unk0x18 -> Object *m_unk0x18), respell only '
                        f'its 0x offset, or use a name that {MEMBER_PATH} on main records for this class and '
                        f'offset, one table name per member. {OVERRIDE}'))
        for name in draft_births:
            if name not in rows:
                member = new[name]
                blocks.append(Block(member.path, member.line,
                                    f'include/Draft/ is frozen: new member {owner}::{name} is neither offset-shaped '
                                    f'nor a {MEMBER_PATH} row.',
                                    'Keep the offset-shaped name (m_unk0x<offset>) in the Draft header, or promote '
                                    'the class to a permanent header first.'))
        if old:
            for name in named:
                member = new[name]
                if not member.path.startswith(DRAFT) and name not in rows:
                    advisories['descriptive-unverified'].append((member.path, member.line, f'{owner}::{name}'))
        else:
            for name in named:
                member = new[name]
                if not member.path.startswith(DRAFT):
                    advisories['descriptive-unverified'].append((member.path, member.line, f'{owner}::{name}'))
    blocks.extend(_enum_blocks(enums_before or {}, enums_after or {}, tables, advisories))
    return blocks, advisories


def _enum_blocks(before, after, tables, advisories):
    blocks = []
    for name in sorted(after):
        new = after[name]
        old = before.get(name)
        new_names = dict(new.enumerators)
        if old is None:
            continue
        old_names = dict(old.enumerators)
        gained = [n for n, _ in new.enumerators if n not in old_names and not PLACEHOLDER.search(n)]
        replaced = [n for n, _ in old.enumerators if PLACEHOLDER.search(n) and n not in new_names]
        used = set()
        if replaced:
            try:
                rows = tables.enum_rows(name)
            except TableError as error:
                rows = None
                blocks.append(Block(new.path, new.line, f'The base name table cannot be used: {error}',
                                    'Ask a maintainer to repair the table on main.'))
            for placeholder in replaced if rows is not None else ():
                value = old_names[placeholder]
                if value is None:
                    value = _hex(placeholder)
                match = next((row for row in rows if row.value == value and row.name in gained
                              and row.name not in used and new_names.get(row.name) in (None, value)), None)
                if match is None:
                    blocks.append(Block(new.path, new.line,
                                        f'Placeholder enumerator {name}::{placeholder} was replaced without a '
                                        f'matching {ENUM_PATH} row.',
                                        f'Keep the placeholder, or use the name {ENUM_PATH} on main records for '
                                        'this enum and value.'))
                else:
                    used.add(match.name)
        for enumerator in gained:
            if enumerator not in used and not new.path.startswith(DRAFT):
                advisories['new-enumerator'].append((new.path, new.line, f'{name}::{enumerator}'))
    return blocks


def main(argv=None):
    """Validate committed tables: name_table.py [--members PATH] [--enums PATH]. Exit 1 on the first error."""
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument('--members', type=Path)
    parser.add_argument('--enums', type=Path)
    args = parser.parse_args(argv)
    try:
        for path, parse in ((args.members, parse_members), (args.enums, parse_enums)):
            if path is not None:
                raw = path.read_bytes()
                parse(raw if len(raw) <= MAX_TABLE_BYTES else None, path.as_posix())
    except (OSError, TableError) as error:
        print(f'name table: {error}')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
