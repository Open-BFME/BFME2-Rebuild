"""PR-3 acceptance fixtures: Tier-A G4 ratchets, scoring-only Class B anti-Goodhart, the G8 naming gate and its
base-tree name tables, named-enum G7, the wired debt inventory and the opt-in landed-history G4 replay."""

import builtins
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from cpp import Source
import debt_inventory
from definitions import definitions
import gate
from gate import report, verdict
from git_objects import Git
import name_table
import ratchets
from rules import Index, Policy
import rva_regions


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONFIG = json.loads((HERE / 'config.json').read_text())
SEED = 'src/subject.cpp'
HEADER = 'include/Thing.h'
MEMBERS = name_table.MEMBER_PATH
ENUMS = name_table.ENUM_PATH
MEMBER_HEAD = '\t'.join(name_table.MEMBER_HEADER) + '\n'
ENUM_HEAD = '\t'.join(name_table.ENUM_HEADER) + '\n'

OFFSET_POSITIVES = [
    "m_b4D", "m_f55C", "m_field8", "field8", "m_unkA1b", "Unrecovered20", "m_fieldA", "m_8", "m_C", "Field_108",
    "m_unk0x18", "m_reserved", "m_18c", "m_pad40E01", "m_unkC", "m_unknown0x20", "unk_1C", "m_pad", "padding",
    "m_unused", "m_gap0x10", "m_raw14", "m_opaque8", "field_0x30", "m_dummy", "m_unk3", "m_0x2C", "m_unkABCDE",
    "m_padding", "m_unrecovered",
]
OFFSET_NEGATIVES = [
    "m_zoneTag2C", "m_field1", "field_1", "m_fade", "m_fd", "padded", "m_a", "m_b", "m_c", "m_d", "m_e", "m_f",
    "m_bad", "m_face", "m_unkBits0", "m_reservedLevels", "m_health", "m_unknownCount", "m_padding_bytes",
    "m_fieldName", "m_unk0xZZ", "m_rawData",
]


def member_row(owner, name, offset, width=4, kind='fieldparse', locator='Thing.cpp:FieldParse'):
    return f'{owner}\t{name}\t{offset}\t{width}\t{kind}\t{locator}\n'


def counts(text, **flags):
    return {kind: lines for kind, lines in ratchets.counts(Source(text, raw_strings=False), **flags).items() if lines}


class Repo(unittest.TestCase):
    """A scratch repository: compare(old, new) writes the base tree, then applies NEW on top for the head."""

    LEDGER = [
        {'name': '?rva00123456@Class@@QAEHXZ', 'accepted_names': ['sub_00123457']},
        {'name': '?Known_00ABCDEF@Known@@QAEXXZ', 'accepted_names': []},
    ]

    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.git('init', '-q', '--template=')
        for key, value in (('user.name', 'Fixture'), ('user.email', 'fixture@example.invalid'),
                           ('core.autocrlf', 'false'), ('core.safecrlf', 'false')):
            self.git('config', key, value)

    def git(self, *args, data=None):
        return subprocess.check_output(['git', '-C', str(self.root), *args], input=data, stderr=subprocess.PIPE)

    def snapshot(self, additions):
        for name, content in additions.items():
            path = self.root / name
            if content is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content if isinstance(content, bytes) else content.encode())
        self.git('add', '-A')
        return self.git('write-tree').decode().strip()

    def trees(self, old, new):
        # Every comparison starts from an empty tree, so no file of an earlier comparison leaks into this base.
        for path in sorted(self.root.rglob('*'), reverse=True):
            if '.git' not in path.relative_to(self.root).parts:
                path.unlink() if path.is_file() else path.rmdir()
        base = self.snapshot({'config/map.json': json.dumps({'rows': self.LEDGER}), **old})
        return base, self.snapshot(new)

    def judge(self, base, head):
        policy = Policy(CONFIG)
        with Git(self.root) as repo:
            return verdict(repo, policy, Index(repo, policy), repo.tree_oid(base), repo.tree_oid(head))

    def compare(self, old, new):
        return self.judge(*self.trees(old, new))

    def assert_gate(self, label, expected, result):
        found = next(g for g in result['gates'] if g['id'] == label)
        self.assertEqual(expected, found['status'], report(result))
        return found['findings']


class OffsetShaped(unittest.TestCase):
    def test_52_sample_matrix(self):
        self.assertEqual((30, 22), (len(OFFSET_POSITIVES), len(OFFSET_NEGATIVES)))
        self.assertEqual([], [n for n in OFFSET_POSITIVES if not debt_inventory.is_offset_shaped(n)])
        self.assertEqual([], [n for n in OFFSET_NEGATIVES if debt_inventory.is_offset_shaped(n)])
        self.assertIs(name_table.offset_shaped, name_table.offset_shaped)  # one regex, in debt_inventory


class TierARatchets(unittest.TestCase):
    def test_scoring_kind_never_feeds_g4(self):
        self.assertNotIn('named_pointer_cast', ratchets.RULES)
        self.assertIn('named_pointer_cast', ratchets.SCORING_KINDS)
        text = 'void f(Base *b) { Derived *d = static_cast<Derived *>(b); const Thing &t = const_cast<const Thing &>(x); }'
        self.assertNotIn('named_pointer_cast', ratchets.counts(Source(text, raw_strings=False)))
        self.assertEqual([1, 1], ratchets.named_pointer_casts(Source(text, raw_strings=False)))
        for kind in ratchets.RULES:
            self.assertIn(kind, ratchets.FIXES)

    def test_member_address_arithmetic_keeps_element_addresses(self):
        found = counts('void f() { char *p = (char *)&m_x + 4; int *q = &obj.m_y + 1; char c = ((char *)&m_z)[4]; }')
        self.assertEqual([1, 1, 1], found['member_address_arithmetic'])
        self.assertNotIn('member_address_arithmetic', counts('void f() { Foo *r = &m_arr[i]; g(&m_w); h(&obj->m_v); '
                                                             'Foo *s = &m_list[0] + 2; }'))

    def test_reference_cast_is_non_const_only(self):
        self.assertEqual([1], counts('void f() { Foo &a = (Foo &)b; }')['reference_cast'])
        self.assertNotIn('reference_cast', counts('void f() { const Foo &c = (const Foo &)d; }'))

    def test_template_cast_wrapper(self):
        found = counts('template <class T> T *as(void *p) { return (T *)p; }\n'
                       'template <typename T> T &ref(Bar *b) { return static_cast<T &>(*b); }\n')
        self.assertEqual([1, 2], found['template_cast_wrapper'])
        self.assertNotIn('template_cast_wrapper', counts('template <class T> T max(T a, T b) { return a < b ? b : a; }\n'
                                                         'template <class T> T *typed(Int arg) { return (T *)arg; }\n'))

    def test_cast_wrapper_macro_and_the_four_grandfathered_sites(self):
        found = counts('#define AS_FOO(p) ((Foo *)(p))\n#define AS_BAR (Bar *)g\n#define CHK(x) assert(x)\n'
                       '#define ALLOC(type, n) ((type *)alloc(n))\n')
        self.assertEqual([1], found['cast_wrapper_macro'])
        sites = {
            'src/Code/GameEngine/Source/GameClient/Gui/GUICallbacks/Apt/AptLanLobby.cpp': 50,
            'src/Code/Libraries/Source/GameSpy/GameSpy/peer/peerPlayers.c': 55,
            'src/Code/Libraries/Source/Compression/EAC/huffdecode.cpp': 80,
            'src/Code/Libraries/Source/GameSpy/GameSpy/chat/chatCallbacks.c': 120,
        }
        for path, line in sites.items():
            file = ROOT / path
            if not file.is_file():
                self.skipTest('the source tree is not checked out')
            source = Source(file.read_text(encoding='utf-8').replace('\r\n', '\n'), raw_strings=False)
            self.assertIn(line, ratchets.counts(source)['cast_wrapper_macro'], path)

    def test_pointer_pun_union(self):
        self.assertEqual([1, 3], counts('union U { Foo *p; unsigned int bits; };\n'
                                        'struct S { union { Foo *a; Bar *b; }; };\n'
                                        'union V { void *p; DWORD d; };\n')['pointer_pun_union'])

    def test_two_step_slot_dispatch(self):
        found = counts('void f() { Fn *t; t = *(Fn **)dev; t[57](dev); }')
        self.assertEqual([1], found['two_step_slot_dispatch'])
        self.assertNotIn('two_step_slot_dispatch', counts('void f() { Fn *t; t = *(Fn **)dev; t[57](dev); }',
                                                          first_party=False))

    def test_void_round_trip_spellings(self):
        found = counts('void f() { Foo *a = (Foo *)(void *)b; Foo *c = static_cast<Foo *>((void *)d);'
                       ' Foo *e = static_cast<Foo *>(static_cast<void *>(g)); }')
        self.assertEqual(3, len(found['reinterpret_cast']))

    def test_this_offsets_through_functional_integer_casts(self):
        self.assertEqual(2, len(counts('void f() { int a = DWORD(this) + 4; char *b = (char *)this + 8; }')
                                ['this_arithmetic']))

    def test_byte_view_tightened(self):
        typed = 'void f(unsigned char *vb, int off) { Vector3 *p = reinterpret_cast<Vector3 *>(vb + off); }'
        self.assertNotIn('reinterpret_cast', counts(typed))
        self.assertIn('reinterpret_cast', counts(typed.replace('vb + off', 'vb + POSITION_OFFSET')))
        this_based = ('void C::f(int off) { unsigned char *vb = (unsigned char *)this; '
                      'Vector3 *p = reinterpret_cast<Vector3 *>(vb + off); }')
        self.assertIn('reinterpret_cast', counts(this_based))

    def test_fieldparse_literal_offset_and_stride_exemption(self):
        table = ('const FieldParse Thing::s_table[] = {\n'
                 '{ "A", p, 0, 0x14 },\n{ "B", p, 0, 0 },\n{ "C", p, 0, 2 * sizeof(Int) },\n'
                 '{ "D", p, 0, sizeof(Int) * 3 },\n{ "E", p, 0, offsetof(Thing, m_e) },\n{ "F", p, 0, 0x0 },\n'
                 '{ "G", p, 0, 00 },\n{ "H", p, 0, sizeof(Thing) },\n{ "I", p, 0, LOCAL_OFFSET },\n'
                 '{ "J", p, 0, 4 + 4 },\n};\n')
        self.assertEqual([2, 9, 10, 11], counts(table)['fieldparse_literal_offset'])
        self.assertNotIn('fieldparse_literal_offset', counts('int table[] = { 0x14, 8 };\n'))


class EnumLiteralCast(unittest.TestCase):
    ENUMS = (
        'enum ObjectID { INVALID_ID = 0, FORCE_OBJECTID_TO_LONG_SIZE = 0x7ffffff };\n'
        'enum NameKeyType { NAMEKEY_INVALID = 0, NK_UNKNOWN = 0, NAMEKEY_MAX = 1 << 23, FORCE_NAMEKEY_LONG = 0x7fffffff };\n'
        'enum UpdateSleepTime { UPDATE_SLEEP_INVALID = 0, UPDATE_SLEEP_NONE = 1, UPDATE_SLEEP_FOREVER = 0x3fffffff };\n'
        'enum Relationship { ENEMIES = 0, NEUTRAL = 1, ALLIES = 2 };\n'
        'enum GuardMode { GUARDMODE_NORMAL, GUARDMODE_GUARD_WITHOUT_PURSUIT, GUARDMODE_GUARD_FLYING_UNITS_ONLY };\n'
        'enum AICommandType { AICMD_NO_COMMAND = -1, AICMD_MOVE_TO_POSITION = 0x00, AICMD_MOVE_TO_OBJECT = 0x01 };\n'
        'enum ObjectStatusTypes { OBJECT_STATUS_NONE = 0, OBJECT_STATUS_DESTROYED = 0, OBJECT_STATUS_CAN_ATTACK = 1 };\n'
        'enum Opaque { OPAQUE_A = SOME_MACRO, OPAQUE_B };\n'
        'enum Placeholder { PLACEHOLDER_0x3 = 3, PLACEHOLDER_REAL = 4 };\n'
    )

    def resolve(self, name, value):
        index = {e.name: [e] for e in debt_inventory.enums('include/E.h', debt_inventory.lex(self.ENUMS))}
        return debt_inventory.resolve_enum_cast(index.get(name, []), value)

    def test_resolution_matrix(self):
        self.assertEqual('exempt', self.resolve('ObjectID', 0)[0])
        self.assertEqual('exempt', self.resolve('NameKeyType', 1)[0])
        self.assertEqual('exempt', self.resolve('UpdateSleepTime', 1)[0])
        self.assertEqual(('fire', 'ALLIES'), self.resolve('Relationship', 2))
        self.assertEqual(('fire', 'GUARDMODE_GUARD_WITHOUT_PURSUIT'), self.resolve('GuardMode', 1))
        self.assertEqual(('fire', 'AICMD_MOVE_TO_OBJECT'), self.resolve('AICommandType', 1))
        self.assertEqual('exempt', self.resolve('ObjectStatusTypes', 0)[0])  # two enumerators share 0
        self.assertEqual(('fire', 'OBJECT_STATUS_CAN_ATTACK'), self.resolve('ObjectStatusTypes', 1))
        self.assertEqual('advisory', self.resolve('Opaque', 1)[0])           # an initializer does not evaluate
        self.assertEqual('exempt', self.resolve('Placeholder', 3)[0])
        self.assertEqual('exempt', self.resolve('NotAnEnum', 3)[0])

    def test_cast_forms_and_member_initializers(self):
        source = debt_inventory.lex(
            'Foo::Foo() : m_mode(Mode(0)), Base(3), m_r((Relationship)1) {\n'
            'x = (Relationship)2; y = (GuardMode)(1); z = static_cast<AICommandType>(1); w = Mode(4);\n'
            'Thing t(3); f(a, Mode(7)); r = (Mode)3 * 2; q = c ? Mode(1) : Mode(2);\n}\n')
        self.assertEqual([(2, 'Relationship', 2), (2, 'GuardMode', 1), (2, 'AICommandType', 1), (2, 'Mode', 4),
                          (3, 'Mode', 7), (3, 'Mode', 1), (3, 'Mode', 2)],
                         debt_inventory.enum_literal_casts(source))


class GateFixtures(Repo):
    ENUM_HEADER = 'include/Common/GameType.h'

    def test_static_cast_downcast_passes_g4(self):
        before = 'void f(Base *b) {}\n'
        after = 'void f(Base *b) { Derived *d = static_cast<Derived *>(b); d->run(); }\n'
        self.assert_gate('G4', 'pass', self.compare({SEED: before}, {SEED: after}))

    def test_enum_literal_cast_refuses_a_number_that_replaces_its_name(self):
        enums = EnumLiteralCast.ENUMS
        named = 'void f(Object *o) { o->setRelation(ALLIES); o->guard(GUARDMODE_NORMAL); }\n'
        numbered = 'void f(Object *o) { o->setRelation((Relationship)2); o->guard(GUARDMODE_NORMAL); }\n'
        finding, = self.assert_gate('G4', 'fail', self.compare({self.ENUM_HEADER: enums, SEED: named},
                                                               {SEED: numbered}))
        self.assertIn('enum literal cast increased by 1', finding['message'])
        # New recovered code that writes the number is the G4c advisory's, not a refusal.
        fresh = named + 'void g(Object *o) { o->setRelation((Relationship)2); o->status((ObjectID)0); }\n'
        self.assert_gate('G4', 'pass', self.compare({self.ENUM_HEADER: enums, SEED: named}, {SEED: fresh}))
        # Sentinel enums never count.
        sentinel = 'void f(Object *o) { o->sleep(UPDATE_SLEEP_NONE); }\n'
        self.assert_gate('G4', 'pass', self.compare({self.ENUM_HEADER: enums, SEED: sentinel},
                                                    {SEED: sentinel.replace('UPDATE_SLEEP_NONE', '(UpdateSleepTime)1')}))

    def test_fieldparse_literal_offset_is_a_ratchet(self):
        table = 'static const FieldParse s_t[] = {\n{ "A", p, 0, offsetof(Thing, m_a) },\n};\n'
        bare = table.replace('offsetof(Thing, m_a)', '0x14')
        stride = table.replace('offsetof(Thing, m_a)', '2 * sizeof(Int)')
        self.assert_gate('G4', 'fail', self.compare({SEED: table}, {SEED: bare}))
        self.assert_gate('G4', 'pass', self.compare({SEED: table}, {SEED: stride}))
        self.assert_gate('G4', 'pass', self.compare({SEED: bare}, {SEED: bare + 'int counter;\n'}))

    def test_cross_file_laundering_and_injective_promotion(self):
        junk = 'include/Draft/Junk.h'
        # Deleting a Draft full of stand-ins never pays for stand-ins added elsewhere.
        laundering = self.compare({junk: 'struct Junk { void *a; void *b; };\n', SEED: 'int x;\n'},
                                  {junk: None, SEED: 'int x;\nvoid *y;\n'})
        finding, = self.assert_gate('G4', 'fail', laundering)
        self.assertEqual(SEED, finding['path'])
        self.assertEqual('fail', laundering['status'])

    def test_injective_draft_promotion_passes(self):
        draft, final = 'include/Draft/Gadget.h', 'include/Gadget.h'
        body = 'struct Gadget\n{\n\tvoid *m_unk0x4;\n};\n'
        result = self.compare({draft: body, SEED: '#include "Draft/Gadget.h"\nint x;\n'},
                              {draft: None, final: body.replace('void *m_unk0x4', 'void *m_unk0x4;\n\tvoid *m_unk0x8'),
                               SEED: '#include "Gadget.h"\nint x;\n'})
        self.assert_gate('G4', 'fail', result)  # the promoted pair gained a void *: one unit, still counted

    def test_injective_draft_promotion_passes_whole_gate(self):
        draft, final = 'include/Draft/Gadget.h', 'include/Gadget.h'
        body = 'struct Gadget\n{\n\tvoid *m_unk0x4;\n};\n'
        result = self.compare({draft: body, SEED: '#include "Draft/Gadget.h"\nint x;\n'},
                              {draft: None, final: body, SEED: '#include "Gadget.h"\nint x;\n'})
        self.assertEqual('pass', result['status'], report(result))

    # ---- G8 naming

    def header(self, body, name='Thing'):
        return f'class {name}\n{{\npublic:\n{body}}};\n'

    def test_gain_padding_carve_out_is_counted_not_refused(self):
        before = self.header('\tInt m_unk0x14;\n\tUnsignedByte m_unk0x18[4];\n')
        after = self.header('\tInt m_unk0x14;\n\tInt m_count;\n')
        result = self.compare({HEADER: before}, {HEADER: after})
        self.assert_gate('G8', 'pass', result)
        self.assertEqual(1, result['debt']['naming'].get('descriptive-unverified'))

    def test_typed_exit_without_a_row_is_refused(self):
        before = self.header('\tInt m_unk0x14;\n')
        finding, = self.assert_gate('G8', 'fail', self.compare({HEADER: before},
                                                               {HEADER: before.replace('m_unk0x14', 'm_health')}))
        self.assertIn('Thing::m_unk0x14 left the class', finding['message'])
        self.assertIn('maintainer', finding['remedy'])

    def test_retype_without_rename_passes(self):
        before = self.header('\tInt m_unk0x18;\n')
        self.assert_gate('G8', 'pass', self.compare({HEADER: before},
                                                    {HEADER: before.replace('Int m_unk0x18', 'Object *m_unk0x18')}))

    def test_draft_promotion_rename_is_refused(self):
        draft, final = 'include/Draft/Gadget.h', 'include/Gadget.h'
        result = self.compare({draft: 'struct Gadget\n{\n\tInt m_unk0x4;\n};\n',
                               SEED: '#include "Draft/Gadget.h"\nint x;\n'},
                              {draft: None, final: 'struct Gadget\n{\n\tInt m_guess;\n};\n',
                               SEED: '#include "Gadget.h"\nint x;\n'})
        finding, = self.assert_gate('G8', 'fail', result)
        self.assertIn('Gadget::m_unk0x4', finding['message'])

    def test_union_alias_overlap_needs_a_row(self):
        before = self.header('\tFoo *m_unk0x14;\n')
        after = self.header('\tunion\n\t{\n\t\tFoo *m_unk0x14;\n\t\tFoo *m_guess;\n\t};\n')
        finding, = self.assert_gate('G8', 'fail', self.compare({HEADER: before}, {HEADER: after}))
        self.assertIn('overlaid', finding['message'])
        table = MEMBER_HEAD + member_row('Thing', 'm_guess', '0x14')
        self.assert_gate('G8', 'pass', self.compare({HEADER: before, MEMBERS: table}, {HEADER: after}))

    def test_two_exits_cannot_share_one_row(self):
        before = self.header('\tInt m_unk0x14;\n\tInt m_unk0x18;\n')
        after = self.header('\tInt m_health;\n\tInt m_armor;\n')
        table = MEMBER_HEAD + member_row('Thing', 'm_health', '0x14')
        self.assertEqual(2, len(self.assert_gate('G8', 'fail',
                                                 self.compare({HEADER: before, MEMBERS: table}, {HEADER: after}))))

    def test_equal_count_hex_respelling_passes(self):
        before = self.header('\tInt m_unk0x18;\n')
        self.assert_gate('G8', 'pass', self.compare({HEADER: before},
                                                    {HEADER: before.replace('m_unk0x18', 'm_unk0x1C')}))

    def test_typed_exit_to_byte_array_is_refused(self):
        before = self.header('\tInt m_unk0x14;\n')
        finding, = self.assert_gate('G8', 'fail', self.compare(
            {HEADER: before}, {HEADER: before.replace('Int m_unk0x14;', 'UnsignedByte m_unk0x14[4];')}))
        self.assertIn('byte array', finding['message'])

    def test_draft_freeze(self):
        draft = 'include/Draft/Gadget.h'
        before = 'struct Gadget\n{\n\tInt m_unk0x4;\n};\n'
        finding, = self.assert_gate('G8', 'fail', self.compare(
            {draft: before}, {draft: before.replace('};', '\tInt m_guess;\n};')}))
        self.assertIn('frozen', finding['message'])
        self.assert_gate('G8', 'pass', self.compare({draft: before}, {draft: before.replace('};', '\tInt m_unk0x8;\n};')}))
        table = MEMBER_HEAD + member_row('Gadget', 'm_count', '0x8')
        self.assert_gate('G8', 'pass', self.compare({draft: before, MEMBERS: table},
                                                    {draft: before.replace('};', '\tInt m_count;\n};')}))

    def test_address_run_evasions_are_refused(self):
        for name in ('g_Va00123456', 'method_005C815B', 'BFME2_RVA00401000', 'Gen00654321'):
            with self.subTest(name=name):
                finding, = self.assert_gate('G8', 'fail', self.compare({SEED: 'int x;\n'},
                                                                       {SEED: f'int x;\nint {name};\n'}))
                self.assertIn(name, finding['message'])
        self.assertIn('.text', rva_regions.address_runs('method_005C815B')[0][1])
        # A ledger spelling, or a name the base tree already spells, adds no address name.
        self.assert_gate('G8', 'pass', self.compare({SEED: 'int x;\n'},
                                                    {SEED: 'int x;\nvoid Known::Known_00ABCDEF();\n'}))
        self.assert_gate('G8', 'pass', self.compare({SEED: 'int x;\n', 'src/other.cpp': 'int Gen00654321;\n'},
                                                    {SEED: 'int x;\nextern int Gen00654321;\n'}))

    def test_offset_macro_alias(self):
        finding, = self.assert_gate('G8', 'fail', self.compare({SEED: 'int x;\n'},
                                                               {SEED: 'int x;\n#define m_health m_unk28\n'}))
        self.assertIn('macro', finding['message'])
        existing = '#define TRACE() log(m_locomotorSet.m_unk0x18.str())\n'
        self.assert_gate('G8', 'pass', self.compare({SEED: existing}, {SEED: existing + 'int counter;\n'}))

    def test_table_backed_rename_lifecycle(self):
        table = MEMBER_HEAD + member_row('Thing', 'm_health', '0x14')
        pending = self.header('\tInt m_unk0x14;\n')
        applied = pending.replace('m_unk0x14', 'm_health')
        # pending -> applied on the PR route.
        base, head = self.trees({HEADER: pending, MEMBERS: table}, {HEADER: applied})
        self.assert_gate('G8', 'pass', self.judge(base, head))
        # The same change through a synthetic merge_group candidate (a two-parent merge of main and the PR).
        main = self.git('commit-tree', base, '-m', 'main').decode().strip()
        pr = self.git('commit-tree', head, '-p', main, '-m', 'pr').decode().strip()
        group = self.git('commit-tree', head, '-p', main, '-p', pr, '-m', 'merge group').decode().strip()
        self.assert_gate('G8', 'pass', self.judge(main, group))
        # applied -> unrelated edit.
        self.assert_gate('G8', 'pass', self.compare({HEADER: applied, MEMBERS: table},
                                                    {HEADER: applied.replace('};', '\tvoid update();\n};')}))
        # A 0x name must match the row's offset.
        wrong = MEMBER_HEAD + member_row('Thing', 'm_health', '0x18')
        self.assert_gate('G8', 'fail', self.compare({HEADER: pending, MEMBERS: wrong}, {HEADER: applied}))

    def test_head_only_missing_and_malformed_tables(self):
        pending = self.header('\tInt m_unk0x14;\n')
        applied = pending.replace('m_unk0x14', 'm_health')
        row = MEMBER_HEAD + member_row('Thing', 'm_health', '0x14')
        # Head-only authorization: the row exists only in the change itself.
        self.assert_gate('G8', 'fail', self.compare({HEADER: pending, MEMBERS: MEMBER_HEAD},
                                                    {HEADER: applied, MEMBERS: row}))
        # Missing table: empty. Empty table: nothing to authorize.
        self.assert_gate('G8', 'fail', self.compare({HEADER: pending}, {HEADER: applied}))
        self.assert_gate('G8', 'pass', self.compare({HEADER: pending, MEMBERS: MEMBER_HEAD},
                                                    {HEADER: pending.replace('Int', 'Real')}))
        # Malformed base table: refused with the table named, and no other change is affected.
        finding, = self.assert_gate('G8', 'fail', self.compare({HEADER: pending, MEMBERS: 'bad header\n'},
                                                               {HEADER: applied}))
        self.assertIn('cannot be used', finding['message'])
        self.assert_gate('G8', 'pass', self.compare({SEED: 'int x;\n', MEMBERS: 'bad header\n'},
                                                    {SEED: 'int y;\n'}))

    def test_placeholder_enumerator_needs_an_enum_row(self):
        before = 'enum Mode\n{\n\tMODE_A,\n\tMODE_0x1 = 1,\n};\n'
        after = before.replace('MODE_0x1', 'MODE_RUN')
        finding, = self.assert_gate('G8', 'fail', self.compare({HEADER: before}, {HEADER: after}))
        self.assertIn('MODE_0x1', finding['message'])
        table = ENUM_HEAD + 'Mode\t1\tMODE_RUN\tzero_hour\tAIUpdate.cpp:12\n'
        self.assert_gate('G8', 'pass', self.compare({HEADER: before, ENUMS: table}, {HEADER: after}))
        result = self.compare({HEADER: before}, {HEADER: before.replace('};', '\tMODE_WALK = 2,\n};')})
        self.assert_gate('G8', 'pass', result)
        self.assertEqual(1, result['debt']['naming'].get('new-enumerator'))

    # ---- G7

    def test_named_enum_g7(self):
        first = 'typedef enum\n{\n\tGHTTPFalse,\n\tGHTTPTrue\n} GHTTPBool;\n'
        finding, = self.assert_gate('G7', 'fail', self.compare({'include/A.h': first, 'include/B.h': 'int b;\n'},
                                                               {'include/B.h': 'int b;\n' + first}))
        self.assertIn('GHTTPBool', finding['message'])
        tagged = 'typedef enum Tag { T_A } Tagged;\n'
        self.assert_gate('G7', 'fail', self.compare({'include/A.h': tagged, 'include/B.h': ''},
                                                    {'include/B.h': 'typedef enum { T_B } Tagged;\n'}))
        # Anonymous-namespace, class-scope and function-local typedefs, and bare enums, are not shared names.
        local = ('namespace { typedef enum { L_A } GHTTPBool; }\nstruct S { typedef enum { L_B } GHTTPBool; };\n'
                 'void f() { typedef enum { L_C } GHTTPBool; }\nenum { L_D };\n')
        self.assert_gate('G7', 'pass', self.compare({'include/A.h': first, 'include/C.h': ''},
                                                    {'include/C.h': local}))
        # An existing duplicate (MainMenuUtils.cpp) stays while the rest of its file changes.
        unit = 'src/Code/GameEngine/Source/GameNetwork/GameSpy/MainMenuUtils.cpp'
        self.assert_gate('G7', 'pass', self.compare({'include/A.h': first, unit: first + 'int a;\n'},
                                                    {unit: first + 'int a;\nint b;\n'}))

    def test_main_menu_utils_lines_are_the_grandfathered_pair(self):
        path = ROOT / 'src/Code/GameEngine/Source/GameNetwork/GameSpy/MainMenuUtils.cpp'
        if not path.is_file():
            self.skipTest('the source tree is not checked out')
        found = [d for d in definitions(Source(path.read_text(encoding='utf-8'), raw_strings=False))
                 if d.kind == 'type' and d.name.startswith('GHTTP')]
        self.assertEqual([22, 28], sorted(d.line for d in found))


class ClassBScoring(unittest.TestCase):
    PATH = 'src/a.cpp'
    BASE = 'void f(Bar *p) { Foo *x = (Foo *)p; }\n'

    def score(self, base, head):
        return debt_inventory.score_delta({self.PATH: base}, {self.PATH: head}, [self.PATH])

    def assert_no_credit(self, base, head, disguise=None):
        score = self.score(base, head)
        self.assertEqual((0, 0, 0), (score['cast_cohort'], score['void_cohort'], score['class_b_credit']), score)
        if disguise:
            self.assertIn(disguise, score['disguises_added'])
        # And g4's per-kind counts are what ratchets.counts() reports, untouched by the scoring kinds.
        for text in (base, head):
            self.assertFalse(set(ratchets.SCORING_KINDS) & set(ratchets.counts(Source(text, raw_strings=False))))

    def test_respellings_earn_no_credit(self):
        self.assert_no_credit(self.BASE, 'void f(Bar *p) { Foo *x = static_cast<Foo *>(p); }\n')
        self.assert_no_credit(self.BASE, 'typedef Foo *FooPtr;\nvoid f(Bar *p) { Foo *x = (FooPtr)p; }\n',
                              'typedef:FooPtr')
        self.assert_no_credit(self.BASE, 'typedef Foo *FooPtr;\nvoid f(Bar *p) { Foo *x = FooPtr(p); }\n',
                              'typedef:FooPtr')
        self.assert_no_credit('void f(void *p) { g((unsigned char *)p); }\n', 'void f(void *p) { g((LPBYTE)p); }\n')
        self.assert_no_credit(self.BASE, 'static Foo *asFoo(Bar *b) { return (Foo *)b; }\n'
                                         'void f(Bar *p) { Foo *x = asFoo(p); }\n', 'helper:asFoo')
        self.assert_no_credit(self.BASE, '#define AS_FOO(p) ((Foo *)(p))\nvoid f(Bar *p) { Foo *x = AS_FOO(p); }\n',
                              'macro:AS_FOO')
        self.assert_no_credit('void f(void *p);\n', 'void f(LPVOID p);\n')

    def test_real_removal_needs_evidence(self):
        typed = 'void f(Foo *p) { Foo *x = p; }\n'
        score = self.score(self.BASE, typed)
        self.assertEqual((-1, 1, 0, 1), (score['cast_cohort'], score['removed'], score['class_b_credit'],
                                         score['uncredited']))
        evidenced = debt_inventory.score_delta({self.PATH: self.BASE}, {self.PATH: typed}, [self.PATH],
                                               evidence={'f'})
        self.assertEqual(1, evidenced['class_b_credit'])
        disguised = debt_inventory.score_delta(
            {self.PATH: self.BASE}, {self.PATH: 'typedef void *Handle;\n' + typed}, [self.PATH], evidence={'f'})
        self.assertEqual(0, disguised['class_b_credit'])


class NameTables(unittest.TestCase):
    def parse(self, text, enums=False):
        return (name_table.parse_enums if enums else name_table.parse_members)(text.encode('utf-8'))

    def test_valid_and_empty(self):
        self.assertEqual((), self.parse(MEMBER_HEAD))
        row, = self.parse(MEMBER_HEAD + member_row('ns::Thing', 'm_health', '0x14', 4))
        self.assertEqual(('ns::Thing', 'm_health', 0x14, 4), (row.owner, row.name, row.offset, row.width))
        enum, = self.parse(ENUM_HEAD + 'Mode\t-1\tMODE_NONE\tzero_hour\tx.cpp:1\n', enums=True)
        self.assertEqual(-1, enum.value)
        # Every PR-6 harvester source_kind (including '+'-joined combinations and multi-function locators >256 chars).
        long_locator = ';'.join(f'src/AIUpdate.cpp AIUpdateInterface::fn{i} m_unk0x160' for i in range(10))
        self.assertGreater(len(long_locator), 300)
        harvester_rows = self.parse(
            MEMBER_HEAD
            + member_row('AIUpdateInterface', 'm_pathTimestamp', '0x160', 4, 'zh:matched-body', long_locator)
            + member_row('Thing', 'm_speed', '0x18', 4, 'fieldparse:zh-offsetof+zh:matched-body', 'game.dat:0x009b4ea8')
            + member_row('Thing', 'm_flag', '0x1c', 1, 'accessor:get+accessor:set', 'export ?getFlag@Thing@@')
            + member_row('Thing', 'm_ini', '0x20', 4, 'fieldparse:ini-token', 'game.dat:0x009b4ea8')
        )
        self.assertEqual(4, len(harvester_rows))
        enum2, = self.parse(ENUM_HEAD + 'ModelConditionFlagType\t510\tMODELCONDITION_HERO\tretail:modelcondition-table\tgame.dat:0x009bb290\n', enums=True)
        self.assertEqual(510, enum2.value)
        # Duplicate enum error must report line number (3), not enum value (77).
        with self.assertRaisesRegex(name_table.TableError, r':3 gives Mode value 77'):
            self.parse(ENUM_HEAD + 'Mode\t77\tMODE_A\tzero_hour\tx\nMode\t77\tMODE_B\tzero_hour\ty\n', enums=True)
        # Duplicate source_kind part in '+'-joined kind must be refused.
        with self.assertRaises(name_table.TableError):
            self.parse(MEMBER_HEAD + member_row('Thing', 'm_x', '0x14', 4, 'zh:matched-body+zh:matched-body'))

    def test_malformed_tables_are_refused(self):
        bad = [
            'not the header\n',
            MEMBER_HEAD + 'Thing\tm_health\t0x14\t4\tfieldparse\n',
            MEMBER_HEAD + member_row('Thing', 'm_unk0x14', '0x14'),
            MEMBER_HEAD + member_row('Thing', 'method_005C815B', '0x14'),
            MEMBER_HEAD + member_row('Thing', 'm_health', '20'),
            MEMBER_HEAD + member_row('Thing', 'm_health', '0x14', kind='guess'),
            MEMBER_HEAD + member_row('Thing', 'm_health', '0x14') + member_row('Thing', 'm_health', '0x18'),
            MEMBER_HEAD + member_row('Thing', 'm_health', '0x14') + member_row('Thing', 'm_armor', '0x14'),
            MEMBER_HEAD.replace('\n', '\r\n'),
            MEMBER_HEAD + member_row('Thing', 'm_health', '0x14').rstrip('\n'),
        ]
        for text in bad:
            with self.subTest(text=text):
                with self.assertRaises(name_table.TableError):
                    self.parse(text)
        with self.assertRaises(name_table.TableError):
            self.parse(ENUM_HEAD + 'Mode\t1\tMODE_A\tzero_hour\tx\nMode\t1\tMODE_B\tzero_hour\ty\n', enums=True)
        with self.assertRaises(name_table.TableError):
            name_table.parse_members(None)  # over the size bound

    def test_committed_tables_are_valid(self):
        for path, parse in ((MEMBERS, name_table.parse_members), (ENUMS, name_table.parse_enums)):
            file = ROOT / path
            if not file.is_file():
                self.skipTest('the repository config is not checked out')
            parse(file.read_bytes(), path)

    def test_cli_validates(self):
        with TemporaryDirectory() as scratch:
            good = Path(scratch) / 'm.tsv'
            good.write_text(MEMBER_HEAD, encoding='utf-8', newline='\n')
            bad = Path(scratch) / 'e.tsv'
            bad.write_text('x\n', encoding='utf-8', newline='\n')
            with mock.patch('builtins.print') as shown:
                self.assertEqual(0, name_table.main(['--members', str(good)]))
                self.assertEqual(1, name_table.main(['--enums', str(bad)]))
            self.assertIn('must start with the header line', shown.call_args.args[0])


class RetailRegions(unittest.TestCase):
    def test_table_matches_the_retail_image_when_present(self):
        image = ROOT / 'baseline/game.dat'
        if not image.is_file():
            self.skipTest('baseline/game.dat is not present')
        sections = debt_inventory.retail_sections(image)
        names = {name for name, _, _ in rva_regions.SECTIONS}
        self.assertEqual(list(rva_regions.SECTIONS), [tuple(s) for s in sections if s[0] in names])
        self.assertEqual('.text', rva_regions.region(0x005C815B))
        self.assertEqual('.rdata', rva_regions.region(0x00BC815B))  # above the image size: a VA
        self.assertIsNone(rva_regions.region(0x00F00000))


class Advisories(Repo):
    def run_checks(self, old, new):
        import advisory_checks
        base, head = self.trees(old, new)
        with Git(self.root) as repo:
            return {row['id']: row for row in advisory_checks.run(repo, repo.tree_oid(base), repo.tree_oid(head))['rows']}

    def test_rows(self):
        header = 'class Thing\n{\npublic:\n\tInt m_unk0x14;\n\tUnsignedByte m_unk0x18[4];\n};\n'
        enums = 'enum Relationship { ENEMIES = 0, NEUTRAL = 1, ALLIES = 2 };\nenum Opaque { O_A = MACRO };\n'
        rows = self.run_checks(
            {HEADER: header, 'include/E.h': enums, SEED: 'int x;\n'},
            {HEADER: header.replace('UnsignedByte m_unk0x18[4];', 'Int m_count;'),
             SEED: 'int x;\n// From 0x005C815B.\n__forceinline int f() { return (Relationship)2 + (Opaque)1; }\n'})
        self.assertEqual({'G3a', 'G4b', 'G4c', 'G5a', 'G8a'}, set(rows))
        self.assertTrue(all(row['status'] == 'ok' for row in rows.values()), rows)
        self.assertEqual(1, len(rows['G3a']['findings']))
        self.assertEqual(['(Relationship)2 names ALLIES; use the enumerator', '(Opaque)1: an enumerator initializer '
                          'does not evaluate'], [f['detail'] for f in rows['G4c']['findings']])
        self.assertIn('.text', rows['G5a']['findings'][0]['detail'])
        self.assertEqual(['descriptive-unverified: Thing::m_count'], [f['detail'] for f in rows['G8a']['findings']])

    def test_a_failing_check_is_unavailable_not_empty(self):
        import advisory_checks
        with mock.patch.dict(advisory_checks.CHECKS, {'G8a': mock.Mock(side_effect=ValueError)}):
            rows = self.run_checks({SEED: 'int x;\n'}, {SEED: 'int y;\n'})
        self.assertEqual('unavailable', rows['G8a']['status'])
        self.assertEqual('ok', rows['G4b']['status'])


class WiredInventory(Repo):
    def test_policy_digest_covers_the_new_modules(self):
        for name in ('debt_inventory.py', 'name_table.py', 'rva_regions.py'):
            self.assertIn(name, gate.POLICY_FILES)
        self.assertEqual(len(gate.POLICY_FILES), len(set(gate.POLICY_FILES)))
        self.assertNotIn('G9', [g['id'] for g in self.compare({SEED: 'int x;\n'}, {SEED: 'int y;\n'})['gates']])

    def test_gate_never_reads_the_retail_image(self):
        base, head = self.trees({SEED: 'void f(Bar *p) { Foo *x = (Foo *)p; }\n'},
                                {SEED: 'void f(Foo *p) { Foo *x = p; }\n'})
        real_open, real_read = builtins.open, Path.read_bytes

        def guarded_open(file, *args, **kwargs):
            if 'game.dat' in str(file):
                raise AssertionError('the gate opened the retail image')
            return real_open(file, *args, **kwargs)

        def guarded_read(path):
            if 'game.dat' in str(path):
                raise AssertionError('the gate read the retail image')
            return real_read(path)

        self.assertFalse((self.root / 'baseline/game.dat').exists())
        out = self.root.parent / f'{self.root.name}-gate.json'
        self.addCleanup(lambda: out.unlink(missing_ok=True))
        with mock.patch('builtins.open', guarded_open), mock.patch.object(Path, 'read_bytes', guarded_read):
            code = gate.main([str(self.root), base, head, '--json', str(out), '--report', os.devnull])
        result = json.loads(out.read_text(encoding='utf-8'))
        self.assertEqual(0, code, report(result))
        self.assertEqual('ok', result['debt']['status'])
        self.assertEqual(-1, result['debt']['scores']['cast_cohort'])
        self.assertEqual(0, result['debt']['scores']['class_b_credit'])

    def _empty_tables(self):
        return type('EmptyTables', (), {'member_rows': lambda s, *a: {}, 'enum_rows': lambda s, *a: ()})()

    def test_elaborated_enum_member_in_draft_is_blocked(self):
        old = {'include/Draft/Foo.h': Source('struct Foo { int m_unk0x00; };\n', raw_strings=False)}
        for decl in (
            'enum MyEnum m_invented;',
            'enum { A = 1 } m_invented;',
            'enum Tag { A = 1 } m_invented;',
            'struct { int m_unk0x04; } m_invented;',
            'struct S { int m_unk0x04; } m_invented;',
            'const struct { int m_unk0x04; } m_invented;',
            'mutable struct S { int m_unk0x04; } m_invented;',
            'volatile union { int m_unk0x04; } m_invented;',
        ):
            with self.subTest(decl=decl):
                new = {'include/Draft/Foo.h': Source(f'struct Foo {{ int m_unk0x00; {decl} }};\n', raw_strings=False)}
                before = name_table.members_by_owner(old)
                after = name_table.members_by_owner(new)
                self.assertIn('m_invented', after['Foo'])
                blocks, _ = name_table.analyse(before, after, self._empty_tables())
                self.assertTrue(blocks, f'{decl} in frozen Draft header must be blocked')

    def test_nested_anon_struct_in_union_overlay_is_blocked_but_sequential_arm_siblings_allowed(self):
        old = {'include/A.h': Source('struct A { union { int m_unk0x14; }; };\n', raw_strings=False)}
        for arm in (
            'struct { int m_invented; };',
            'enum { A = 1 } m_invented;',
            'struct S { int x; } m_invented;',
            'struct { int m_unk0x00; } m_invented;',
            'const struct { int m_unk0x00; } m_invented;',
        ):
            with self.subTest(arm=arm):
                new_bad = {'include/A.h': Source(f'struct A {{ union {{ int m_unk0x14; {arm} }}; }};\n',
                                                 raw_strings=False)}
                blocks, _ = name_table.analyse(name_table.members_by_owner(old), name_table.members_by_owner(new_bad),
                                               self._empty_tables())
                self.assertTrue(blocks, f'{arm} overlaying m_unk0x14 in union must be blocked')
        # Sequential sibling inside the SAME struct arm does not overlay m_unk0x14.
        old_arm = {'include/A.h': Source('struct A { union { struct { int m_unk0x14; }; int m_all; }; };\n',
                                         raw_strings=False)}
        new_arm = {'include/A.h': Source('struct A { union { struct { int m_unk0x14; int m_next; }; int m_all; }; };\n',
                                         raw_strings=False)}
        blocks_arm, _ = name_table.analyse(name_table.members_by_owner(old_arm), name_table.members_by_owner(new_arm),
                                           self._empty_tables())
        self.assertEqual([], blocks_arm)

    def test_same_named_nested_enums_are_scope_qualified_and_typedef_keeps_tag(self):
        old = {'include/E.h': Source(
            'class A { enum Flags { A_0x1 = 1 }; };\n'
            'class B { enum Flags { B_0x1 = 1 }; };\n'
            'typedef enum RawTag { RT_0x1 = 1 } RawAlias;\n', raw_strings=False)}
        new = {'include/E.h': Source(
            'class A { enum Flags { A_0x1 = 1 }; };\n'
            'class B { enum Flags { B_INVENTED = 1 }; };\n'
            'typedef enum RawTag { RT_0x1 = 1 } RawAlias;\n', raw_strings=False)}
        eb = name_table.enums_by_name(old)
        ea = name_table.enums_by_name(new)
        self.assertIn('A::Flags', eb)
        self.assertIn('B::Flags', eb)
        self.assertIn('RawTag', eb)
        self.assertIn('RawAlias', eb)
        blocks, _ = name_table.analyse({}, {}, self._empty_tables(), enums_before=eb, enums_after=ea)
        self.assertTrue(blocks, 'renaming B::Flags::B_0x1 without enum_names.tsv evidence must be blocked')


@unittest.skipUnless(os.environ.get('BFME_G4_REPLAY'), 'set BFME_G4_REPLAY=1 (and fetch-depth >= 401) to replay '
                                                        'landed history')
class LandedHistoryReplay(unittest.TestCase):
    """Replays the first-parent history: every pair G4 passed with the tools at BFME_G4_REPLAY_TOOLS (default
    the merge base with origin/main) must still pass G4 with these tools."""

    def test_no_g4_passing_landed_commit_is_newly_refused(self):
        repo = ROOT
        count = int(os.environ.get('BFME_G4_REPLAY_COUNT', '400'))
        tools = os.environ.get('BFME_G4_REPLAY_TOOLS', 'HEAD~1')
        commits = subprocess.run(['git', '-C', str(repo), 'rev-list', '--first-parent', '-n', str(count), tools],
                                 capture_output=True, text=True, check=True).stdout.split()
        with TemporaryDirectory() as scratch:
            old = Path(scratch) / 'old'
            old.mkdir()
            archive = subprocess.run(['git', '-C', str(repo), 'archive', tools, 'tools/gates'],
                                     capture_output=True, check=True).stdout
            subprocess.run(['tar', '-x', '-C', str(old)], input=archive, check=True)
            results = {}
            for label, directory in (('old', old / 'tools/gates'), ('new', HERE)):
                code = ('import json, subprocess, sys\n'
                        'from git_objects import Git\nfrom rules import Comparison, Index, Policy, g1, g4\n'
                        'policy = Policy(json.load(open("config.json")))\nout = {}\n'
                        'with Git(sys.argv[1]) as git:\n'
                        '    index = Index(git, policy)\n'
                        '    for commit in sys.argv[2:]:\n'
                        '        parent = subprocess.run(["git", "-C", sys.argv[1], "rev-parse", commit + "^@"],'
                        ' capture_output=True, text=True).stdout.split()\n'
                        '        if not parent: continue\n'
                        '        ctx = Comparison(git, policy, index, git.tree_oid(parent[0]), git.tree_oid(commit))\n'
                        '        list(g1(ctx))\n'
                        '        out[commit] = len(set(g4(ctx)))\n'
                        'print(json.dumps(out))\n')
                done = subprocess.run([sys.executable, '-B', '-c', code, str(repo), *commits], cwd=directory,
                                      capture_output=True, text=True, check=True)
                results[label] = json.loads(done.stdout)
        passing = [c for c, n in results['old'].items() if n == 0]
        refused = [c for c in passing if results['new'].get(c)]
        print(f'G4 replay: {len(results["old"])} pairs, {len(passing)} G4-passing, {len(refused)} newly refused')
        self.assertEqual([], refused)


if __name__ == '__main__':
    unittest.main()
