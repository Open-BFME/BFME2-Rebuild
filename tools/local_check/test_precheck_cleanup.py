#!/usr/bin/env python3
"""Acceptance tests for the PR-0 cleanup oracle: coff_identity.py, precheck.py --cleanup / --gate-json /
--trusted-batch-preview / --pick-cleanup, and tools/gates/debt_inventory.py.

Live tests compile with the verified VC++ 7.1 toolchain (cl.exe 13.10.3077; natively on Windows, through Wine
elsewhere). Without a configured toolchain they are skipped; set BFME_REQUIRE_VC71=1 on a provisioned runner so
a missing compiler fails instead (a skipped compiler test is never compiler proof).
"""

import concurrent.futures
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools/gates"))
sys.dont_write_bytecode = True

import coff_identity  # noqa: E402
import precheck  # noqa: E402
import debt_inventory  # noqa: E402

PILOT_TU = "src/Code/GameEngine/Source/GameLogic/Object/Contain/TransportContain.cpp"
PILOT_OLD = '{ "Slots", INI::parseInt, 0, 0x98 },'
PILOT_NEW = '{ "Slots", INI::parseInt, 0, offsetof(TransportContainModuleData, m_slots) },'
PILOT_WRONG = '{ "Slots", INI::parseInt, 0, offsetof(TransportContainModuleData, m_exitPitchRate) },'
REQUIRE_VC71 = os.environ.get("BFME_REQUIRE_VC71") == "1"


# ---------------------------------------------------------------------------------------------------------------
# A small COFF writer for exact structural cases


def section_aux(length, nrel=0, checksum=0, number=0, selection=0):
    return struct.pack("<IHHIHB3x", length, nrel, 0, checksum, number, selection)


def build_obj(sections, symbols, *, machine=0x14C):
    """SECTIONS: dicts(name, data, chars, relocs=[(va, symbol key, type)], ovfl=False, size=None).
    SYMBOLS: dicts(key, name, value, section, type, cls, aux=b''). Relocation targets name a symbol key."""
    strtab = bytearray(4)

    def name8(name):
        raw = name.encode("latin-1")
        if len(raw) <= 8:
            return raw.ljust(8, b"\0")
        off = len(strtab)
        strtab.extend(raw + b"\0")
        return struct.pack("<II", 0, off)

    def section_name(name):
        raw = name.encode("latin-1")
        if len(raw) <= 8:
            return raw.ljust(8, b"\0")
        off = len(strtab)
        strtab.extend(raw + b"\0")
        return ("/%d" % off).encode().ljust(8, b"\0")

    index, at = {}, 0
    for sym in symbols:
        index[sym["key"]] = at
        at += 1 + len(sym.get("aux", b"")) // 18
    nsyms = at
    header_size = 20 + 40 * len(sections)
    body = bytearray()
    headers = []
    for sec in sections:
        data = sec.get("data", b"")
        bss = sec.get("bss", False)
        rawptr = 0 if bss else header_size + len(body)
        if not bss:
            body.extend(data)
        relocs = [(va, index[key], rtype) for va, key, rtype in sec.get("relocs", ())]
        relptr = header_size + len(body) if relocs else 0
        nrel = len(relocs)
        chars = sec["chars"]
        if sec.get("ovfl"):
            body.extend(struct.pack("<IIH", len(relocs) + 1, 0, 0))
            nrel = 0xFFFF
            chars |= coff_identity.IMAGE_SCN_LNK_NRELOC_OVFL
        for r in relocs:
            body.extend(struct.pack("<IIH", *r))
        size = sec.get("size", len(data))
        headers.append(section_name(sec["name"]) + struct.pack("<IIIIIIHHI", 0, 0, size, rawptr, relptr, 0, nrel, 0, chars))
    symptr = header_size + len(body)
    table = bytearray()
    for sym in symbols:
        aux = sym.get("aux", b"")
        table.extend(name8(sym["name"]) + struct.pack("<IhHBB", sym.get("value", 0), sym["section"], sym.get("type", 0),
                                                       sym["cls"], len(aux) // 18) + aux)
    struct.pack_into("<I", strtab, 0, len(strtab))
    head = struct.pack("<HHIIIHH", machine, len(sections), 0x12345678, symptr, nsyms, 0, 0)
    return head + b"".join(headers) + bytes(body) + bytes(table) + bytes(strtab)


RDATA = 0x40300040
DATA = 0xC0300040
TEXT_COMDAT = 0x60101020


def tie_object(order=("a", "b"), targets=("A", "B"), extra_symbol=None):
    """Two equal-byte .rdata sections that differ only in which .data section their DIR32 relocation reaches."""
    data_sections = [{"name": ".data", "data": b"AAAA", "chars": DATA}, {"name": ".data$b", "data": b"BBBB", "chars": DATA}]
    pointer = {"a": {"name": ".rdata", "data": b"\0" * 4, "chars": RDATA, "relocs": [(0, f"L{targets[0]}", 6)]},
               "b": {"name": ".rdata", "data": b"\0" * 4, "chars": RDATA, "relocs": [(0, f"L{targets[1]}", 6)]}}
    sections = data_sections + [pointer[k] for k in order]
    symbols = [
        {"key": "file", "name": ".file", "section": -2, "cls": 103, "aux": b"fixture.cpp".ljust(18, b"\0")},
        {"key": "s1", "name": ".data", "section": 1, "cls": 3, "aux": section_aux(4)},
        {"key": "s2", "name": ".data$b", "section": 2, "cls": 3, "aux": section_aux(4)},
        {"key": "s3", "name": ".rdata", "section": 3, "cls": 3, "aux": section_aux(4, 1)},
        {"key": "s4", "name": ".rdata", "section": 4, "cls": 3, "aux": section_aux(4, 1)},
        {"key": "LA", "name": "$SG100", "section": 1, "cls": 3},
        {"key": "LB", "name": "$SG200", "section": 2, "cls": 3},
    ]
    if extra_symbol:
        symbols.append(extra_symbol)
    return build_obj(sections, symbols)


def symbol_object(rows=(), *, comdat_checksum=0, plain_checksum=0, sxdata_checksum=0, data=b"\x90\xc3",
                  anon="?A0x1234abcd", data_bytes=None, ovfl=False, weak_search=3):
    """An object with a COMDAT function, plain .data, .sxdata, a weak external and the given extra symbols."""
    data_bytes = data_bytes if data_bytes is not None else (b".?AUHidden@" + anon.encode() + b"@@\0")
    sections = [
        {"name": ".text", "data": data, "chars": TEXT_COMDAT, "relocs": [(0, "ext", 20)] * (3 if ovfl else 1),
         "ovfl": ovfl},
        {"name": ".data", "data": data_bytes, "chars": DATA | 0x1000},
        {"name": ".bss", "data": b"", "chars": 0xC0300080, "bss": True, "size": 8},
        {"name": ".sxdata", "data": struct.pack("<I", 0), "chars": 0x200},
        {"name": ".rdata", "data": b"xyz\0", "chars": RDATA},
    ]
    symbols = [
        {"key": "s1", "name": ".text", "section": 1, "cls": 3,
         "aux": section_aux(len(data), 0xFFFF if ovfl else 1, comdat_checksum, 0, 2)},
        {"key": "fn", "name": f"?f@Hidden@{anon}@@UBEHXZ", "section": 1, "type": 0x20, "cls": 2},
        {"key": "s2", "name": ".data", "section": 2, "cls": 3,
         "aux": section_aux(len(data_bytes), 0, 7, 0, 2)},
        {"key": "rtti", "name": f"??_R0?AUHidden@{anon}@@@8", "section": 2, "cls": 2},
        {"key": "s3", "name": ".bss", "section": 3, "cls": 3, "aux": section_aux(8)},
        {"key": "s4", "name": ".sxdata", "section": 4, "cls": 3, "aux": section_aux(4, 0, sxdata_checksum, 0, 0)},
        {"key": "s5", "name": ".rdata", "section": 5, "cls": 3, "aux": section_aux(4, 0, plain_checksum)},
        {"key": "ext", "name": "?external@@YAHH@Z", "section": 0, "type": 0x20, "cls": 2},
        {"key": "comp", "name": "@comp.id", "section": -1, "value": 0x00601B85, "cls": 3},
        {"key": "weak", "name": "??_EHidden@@UAEPAXI@Z", "section": 0, "cls": 105,
         "aux": struct.pack("<II10x", 0, weak_search)},
    ]
    symbols.extend(rows)
    return build_obj(sections, symbols)


class CoffSyntheticTests(unittest.TestCase):
    def same(self, a, b):
        return coff_identity.compare_bytes(a, b)

    def test_static_reloc_tie_is_refined_and_raw_order_of_tied_pair_is_policed(self):
        base = tie_object()
        canon = coff_identity.canonical(base)
        self.assertEqual(canon.problems, [])
        keys = {k: v for k, v in enumerate(canon.sections)}
        rdata = [s for s in keys.values() if s["name"] == ".rdata"]
        self.assertEqual(rdata[0]["content"], rdata[1]["content"])  # equal bytes: only the reloc target separates them
        self.assertTrue(self.same(base, tie_object()).identical)
        # The same two sections with their raw order swapped are a different link order of .rdata.
        swapped = self.same(base, tie_object(order=("b", "a")))
        self.assertFalse(swapped.identical)
        self.assertIn("order of same-named non-COMDAT sections differs", swapped.reasons)
        # Retargeting one relocation is a real difference.
        self.assertFalse(self.same(base, tie_object(targets=("A", "A"))).identical)

    def test_residual_symmetry_fails_closed(self):
        sections = [{"name": ".rdata", "data": b"\0" * 4, "chars": RDATA}, {"name": ".rdata", "data": b"\0" * 4, "chars": RDATA}]
        symbols = [{"key": "s1", "name": ".rdata", "section": 1, "cls": 3, "aux": section_aux(4)},
                   {"key": "s2", "name": ".rdata", "section": 2, "cls": 3, "aux": section_aux(4)}]
        obj = build_obj(sections, symbols)
        result = self.same(obj, obj)
        self.assertFalse(result.identical)
        self.assertTrue(any("residual section symmetry" in r for r in result.reasons), result.reasons)

    def test_file_records_are_skipped(self):
        other = tie_object(extra_symbol={"key": "file2", "name": ".file", "section": -2, "cls": 103,
                                         "aux": b"other\\dir\\x.cpp".ljust(18, b"\0")})
        self.assertTrue(self.same(tie_object(), other).identical)

    def test_unsupported_class_fails_closed(self):
        odd = tie_object(extra_symbol={"key": "bf", "name": ".bf", "section": 1, "cls": 101})
        result = self.same(odd, odd)
        self.assertFalse(result.identical)
        self.assertTrue(any("unsupported symbol class 101" in r for r in result.reasons))

    def test_counter_labels_compare_by_position(self):
        a = tie_object(extra_symbol={"key": "L", "name": "$L36650", "section": 1, "value": 2, "cls": 6})
        b = tie_object(extra_symbol={"key": "L", "name": "$L36652", "section": 1, "value": 2, "cls": 6})
        c = tie_object(extra_symbol={"key": "L", "name": "$L36650", "section": 1, "value": 3, "cls": 6})
        self.assertTrue(self.same(a, b).identical)
        self.assertFalse(self.same(a, c).identical)

    def test_guard_counters_normalize_only_for_static_class(self):
        guard = "?$S1@?1??getModuleNameKey@X@@UBE?AW4NameKeyType@@XZ@4IA"
        moved = guard.replace("?$S1@", "?$S7@")
        a = tie_object(extra_symbol={"key": "g", "name": guard, "section": 1, "cls": 3})
        b = tie_object(extra_symbol={"key": "g", "name": moved, "section": 1, "cls": 3})
        self.assertTrue(self.same(a, b).identical)
        ext_a = tie_object(extra_symbol={"key": "g", "name": guard, "section": 1, "cls": 2})
        ext_b = tie_object(extra_symbol={"key": "g", "name": moved, "section": 1, "cls": 2})
        self.assertFalse(self.same(ext_a, ext_b).identical)
        ledger_a = tie_object(extra_symbol={"key": "e", "name": "_$E12", "section": 1, "cls": 3})
        ledger_b = tie_object(extra_symbol={"key": "e", "name": "_$E13", "section": 1, "cls": 3})
        self.assertFalse(self.same(ledger_a, ledger_b).identical)

    def test_anonymous_namespace_tags_map_names_and_data_bytes_together(self):
        a = symbol_object(anon="?A0x1234abcd")
        b = symbol_object(anon="?A0x9f9f0000")
        self.assertTrue(self.same(a, b).identical)
        # Local-static guard inside an anonymous namespace must normalize BOTH ?$S<n> and ?A0x<hex>.
        ga = symbol_object(anon="?A0x1234abcd", rows=[
            {"key": "guard", "name": "?$S1@?1??f@Hidden@?A0x1234abcd@@UBEHXZ@4IA", "section": 3, "cls": 3}])
        gb = symbol_object(anon="?A0x9f9f0000", rows=[
            {"key": "guard", "name": "?$S9@?1??f@Hidden@?A0x9f9f0000@@UBEHXZ@4IA", "section": 3, "cls": 3}])
        self.assertTrue(self.same(ga, gb).identical, self.same(ga, gb).reasons)
        stray = symbol_object(anon="?A0x1234abcd", data_bytes=b".?AUHidden@?A0xdeadbeef@@\0")
        result = self.same(stray, stray)
        self.assertFalse(result.identical)
        self.assertTrue(any("outside the symbol table" in r for r in result.reasons))

    def test_checksum_compared_only_where_meaningful(self):
        base = symbol_object()
        self.assertFalse(self.same(base, symbol_object(comdat_checksum=99)).identical)  # COMDAT .text
        self.assertTrue(self.same(base, symbol_object(plain_checksum=99)).identical)  # sel == 0
        self.assertTrue(self.same(base, symbol_object(sxdata_checksum=99)).identical)  # .sxdata

    def test_absolute_common_undefined_and_weak_rows(self):
        base = symbol_object()
        rows = {r[0] for r in coff_identity.canonical(base).symbols}
        self.assertTrue({"symbol", "weak"} <= rows)
        common = {"key": "c", "name": "_g_common_arr", "section": 0, "value": 16, "cls": 2}
        with_common = symbol_object(rows=[common])
        self.assertIn("common", {r[0] for r in coff_identity.canonical(with_common).symbols})
        self.assertFalse(self.same(with_common, symbol_object(rows=[{**common, "value": 20}])).identical)
        self.assertFalse(self.same(base, symbol_object(weak_search=2)).identical)
        absolute = [r for r in coff_identity.canonical(base).symbols if r[2] == "ABS"]
        self.assertEqual([r[1] for r in absolute], ["@comp.id"])

    def test_relocation_overflow_count(self):
        obj = symbol_object(ovfl=True)
        parsed = coff_identity.parse(obj)
        self.assertEqual(len(parsed.sections[0].relocations), 3)
        self.assertTrue(self.same(obj, symbol_object(ovfl=True)).identical)
        self.assertFalse(self.same(obj, symbol_object()).identical)

    def test_empty_unit_set_is_refused_and_missing_objects_drift(self):
        with tempfile.TemporaryDirectory() as d:
            report = coff_identity.compare_units(d, d, [])
            self.assertEqual(report["status"], "refused")
            self.assertIn("0/0", report["refused"])
            report = coff_identity.compare_units(d, d, ["src/a.cpp"])
            self.assertEqual((report["status"], report["identical"], report["total"]), ("drift", 0, 1))

    def test_unreadable_object_is_not_identical(self):
        self.assertFalse(self.same(b"junk", b"junk").identical)


# ---------------------------------------------------------------------------------------------------------------
# Live VC++ 7.1


FIXTURE_TU = "src/zz_cleanup_fixture/Fixture.cpp"
FIXTURE = """// cl: /GR
struct Base { virtual ~Base(); virtual int f() const; };
namespace { struct Hidden : Base { int f() const { return 7; } }; }
extern int external_a(int);
extern int external_b(int);
static const int s_table[4] = { 1, 2, 3, 4 };
static int s_buffer[16];
static int s_aligned[2];
int plain() { return 1; }
int (*get_plain())() { return &plain; }
inline int first() { return 11; }
inline int second() { return 22; }
int (*g_table[2])() = { &first, &second };
template <class T> struct Holder { static int value; };
template <class T> int Holder<T>::value;
int use_holders() { return Holder<int>::value + Holder<char>::value + Holder<short>::value; }
int call_external(int x) { return external_a(x) + s_table[x & 3] + s_buffer[x & 15] + s_aligned[x & 1]; }
struct Init { Init(int); };
Init g_first(1);
Init g_second(2);
int guarded() { static int value = external_a(3); return value; }
int thrower(int x) { try { return external_b(x); } catch (...) { return 0; } }
Base *make() { return new Hidden; }
"""
C_FIXTURE_TU = "src/zz_cleanup_fixture/Common.c"
C_FIXTURE = "int g_common;\nint g_common_arr[4];\nint use(void) { return g_common + g_common_arr[1]; }\n"

MUTATIONS = {
    "rdata content": (FIXTURE_TU, "{ 1, 2, 3, 4 }", "{ 1, 2, 3, 5 }", "content"),
    "bss size": (FIXTURE_TU, "s_buffer[16];", "s_buffer[17];", "size"),
    "alignment": (FIXTURE_TU, "static int s_aligned[2];", "__declspec(align(32)) static int s_aligned[2];", "characteristics"),
    "COMDAT selection": (FIXTURE_TU, "int plain() { return 1; }", "inline int plain() { return 1; }", "selection"),
    "relocation target": (FIXTURE_TU, "return external_a(x) +", "return external_b(x) +", "relocations"),
    "ordered initializer": (FIXTURE_TU, "Init g_first(1);\nInit g_second(2);", "Init g_second(2);\nInit g_first(1);", ""),
    "common size": (C_FIXTURE_TU, "g_common_arr[4]", "g_common_arr[5]", "common"),
}


def export_tree(destination):
    data = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", "HEAD", "--", "src", "include"],
                          capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(destination, filter="data")


class LiveCompiler:
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.error = None
        self.backend = None
        try:
            config = precheck.load_toolchain(None, auto_setup=False)
            self.backend = precheck.compiler_backend("native" if os.name == "nt" else "wine", config)
        except (precheck.SetupError, OSError, ValueError) as err:
            self.error = str(err)

    def require(self, case):
        if self.backend is None:
            if REQUIRE_VC71:
                case.fail(f"BFME_REQUIRE_VC71=1 but the VC++ 7.1 toolchain is unavailable: {self.error}")
            case.skipTest(f"VC++ 7.1 toolchain unavailable: {self.error}")

    def compile(self, job, tu, text=None):
        if text is not None:
            path = Path(job) / tu
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        ok, lines = precheck.backends.compile_unit(self.backend, Path(job), tu)
        if not ok:
            raise AssertionError(f"cl.exe failed on {tu}: " + "\n".join(lines[-10:]))
        return (Path(job) / "obj" / coff_identity.object_name(tu)).read_bytes()


class LiveCoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compiler = LiveCompiler.get()
        cls.scratch = None
        if cls.compiler.backend is None:
            return
        cls.scratch = tempfile.TemporaryDirectory(prefix="bfme2-coff-live-")
        root = Path(cls.scratch.name).resolve()
        cls.tree_a, cls.tree_b = root / "first", root / "second-directory"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(export_tree, (cls.tree_a, cls.tree_b)))

    @classmethod
    def tearDownClass(cls):
        if cls.scratch is not None:
            cls.scratch.cleanup()

    def setUp(self):
        self.compiler.require(self)

    def compile(self, tu, text, tree=None):
        return self.compiler.compile(tree or self.tree_a, tu, text)

    def test_transport_contain_pilot_full_identity_and_wrong_member_refusal(self):
        original = (self.tree_a / PILOT_TU).read_text(encoding="utf-8")
        self.assertEqual(original.count(PILOT_OLD), 1)
        try:
            base = self.compile(PILOT_TU, original)
            head = self.compile(PILOT_TU, original.replace(PILOT_OLD, PILOT_NEW))
            wrong = self.compile(PILOT_TU, original.replace(PILOT_OLD, PILOT_WRONG))
        finally:
            (self.tree_a / PILOT_TU).write_text(original, encoding="utf-8", newline="\n")
        result = coff_identity.compare_bytes(base, head)
        self.assertTrue(result.identical, result.reasons)
        self.assertEqual(result.sections, (84, 84))
        self.assertEqual(result.symbols, (122, 122))
        labels = lambda data: sorted(s.name for s in coff_identity.parse(data).symbols.values()
                                     if re.match(r"^\$[LT]\d+$", s.name))
        self.assertNotEqual(labels(base), labels(head), "the pilot should shift $L/$T counters")
        refused = coff_identity.compare_bytes(base, wrong)
        self.assertFalse(refused.identical)
        self.assertTrue(any(".rdata" in r and "content" in r for r in refused.reasons), refused.reasons)

    def test_seven_mutations_are_refused(self):
        baseline = {FIXTURE_TU: self.compile(FIXTURE_TU, FIXTURE), C_FIXTURE_TU: self.compile(C_FIXTURE_TU, C_FIXTURE)}
        sources = {FIXTURE_TU: FIXTURE, C_FIXTURE_TU: C_FIXTURE}
        self.assertEqual(len(MUTATIONS), 7)
        for label, (tu, old, new, field) in MUTATIONS.items():
            with self.subTest(mutation=label):
                self.assertEqual(sources[tu].count(old), 1)
                mutated = self.compile(tu, sources[tu].replace(old, new))
                result = coff_identity.compare_bytes(baseline[tu], mutated)
                self.assertFalse(result.identical, label)
                if field:
                    self.assertIn(field, "\n".join(result.reasons))
        self.assertTrue(coff_identity.compare_bytes(baseline[FIXTURE_TU], self.compile(FIXTURE_TU, FIXTURE)).identical)

    def test_bss_comdat_tie_break_sxdata_guard_and_absolute_symbols(self):
        data = self.compile(FIXTURE_TU, FIXTURE)
        parsed = coff_identity.parse(data)
        holders = [s for s in parsed.sections if s.name == ".bss" and s.selection == 2 and "Holder" in s.comdat_symbol]
        self.assertGreaterEqual(len(holders), 3)
        self.assertEqual(len({(s.size, s.characteristics, s.raw) for s in holders}), 1)  # tie before the name key
        canon = coff_identity.canonical(data)
        self.assertEqual(canon.problems, [])
        self.assertIn(".sxdata", {s.name for s in parsed.sections})
        self.assertTrue(any(s.name.startswith("?$S") and s.cls == 3 for s in parsed.symbols.values()))
        self.assertIn("@comp.id", [r[1] for r in canon.symbols if r[2] == "ABS"])

    def test_guard_counter_rename_is_invariant_but_external_rename_is_not(self):
        data = self.compile(FIXTURE_TU, FIXTURE)
        guard = re.search(rb"\?\$S(\d+)@\?1\?\?guarded@@YAHXZ@4IA", data)
        self.assertIsNotNone(guard)
        digit = b"9" if guard.group(1) != b"9" else b"8"
        renamed = data[:guard.start(1)] + digit + data[guard.start(1) + 1:]
        self.assertTrue(coff_identity.compare_bytes(data, renamed).identical)
        at = data.index(b"?call_external@@YAHH@Z")
        broken = data[:at + 1] + b"k" + data[at + 2:]
        self.assertFalse(coff_identity.compare_bytes(data, broken).identical)

    def test_cross_directory_eh_rtti_and_anonymous_namespace_invariance(self):
        a = self.compile(FIXTURE_TU, FIXTURE, self.tree_a)
        b = self.compile(FIXTURE_TU, FIXTURE, self.tree_b)
        tags = lambda d: set(re.findall(rb"\?A0x[0-9a-f]{8}", d))
        self.assertTrue(tags(a) and tags(b) and tags(a) != tags(b), "different directories give different ?A0x tags")
        result = coff_identity.compare_bytes(a, b)
        self.assertTrue(result.identical, result.reasons)
        self.assertTrue(any(s.name.startswith("??_R0") for s in coff_identity.parse(a).symbols.values()))

    def test_comdat_reorder_is_detected(self):
        a = self.compile(FIXTURE_TU, FIXTURE)
        swapped = FIXTURE.replace("inline int first() { return 11; }\ninline int second() { return 22; }",
                                  "inline int second() { return 22; }\ninline int first() { return 11; }")
        self.assertNotEqual(swapped, FIXTURE)
        result = coff_identity.compare_bytes(a, self.compile(FIXTURE_TU, swapped))
        self.assertFalse(result.identical)
        self.assertIn("COMDAT emission order differs", result.reasons)

    def test_fifty_unit_no_op_calibration_across_directories(self):
        listing = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", "HEAD", "--",
                                  "src/Code/GameEngine/Source/GameLogic/Object/"], capture_output=True, text=True,
                                 check=True).stdout.split()
        tus = sorted(p for p in listing if p.endswith(".cpp"))[:50]
        self.assertEqual(len(tus), 50)
        jobs = [(tree, tu) for tu in tus for tree in (self.tree_a, self.tree_b)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(2, min(8, os.cpu_count() or 2))) as pool:
            list(pool.map(lambda job: self.compiler.compile(job[0], job[1]), jobs))
        report = coff_identity.compare_units(self.tree_a / "obj", self.tree_b / "obj", tus)
        failed = {tu: u["reasons"][:3] for tu, u in report["units"].items() if not u["identical"]}
        self.assertEqual(failed, {})
        self.assertEqual((report["identical"], report["total"]), (50, 50))
        files = 0
        for tu in tus:
            parsed = coff_identity.parse((self.tree_a / "obj" / coff_identity.object_name(tu)).read_bytes())
            files += sum(1 for s in parsed.symbols.values() if s.cls == 103 and s.section == -2)
        self.assertGreaterEqual(files, 50, "every object carries a .file record, and the comparison skips it")


class LivePrecheckCleanupTests(unittest.TestCase):
    """precheck.py --cleanup end to end through the real judge (needs the retail image and judge toolchain)."""

    def setUp(self):
        LiveCompiler.get().require(self)
        if not (REPO / "baseline/game.dat").is_file():
            self.skipTest("baseline/game.dat is not present")

    def commit(self, old, new):
        text = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{PILOT_TU}"], capture_output=True,
                              check=True).stdout
        blob = subprocess.run(["git", "-C", str(REPO), "hash-object", "-w", "--stdin"],
                              input=text.replace(old.encode(), new.encode()), capture_output=True,
                              check=True).stdout.decode().strip()
        with tempfile.TemporaryDirectory() as scratch:
            env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index"), "GIT_AUTHOR_NAME": "fixture",
                   "GIT_AUTHOR_EMAIL": "fixture@example.invalid", "GIT_COMMITTER_NAME": "fixture",
                   "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}
            run = lambda *a: subprocess.run(["git", "-C", str(REPO), *a], env=env, capture_output=True, text=True,
                                            check=True).stdout.strip()
            run("read-tree", "HEAD")
            run("update-index", "--cacheinfo", f"100644,{blob},{PILOT_TU}")
            return run("commit-tree", run("write-tree"), "-p", "HEAD", "-m", "pilot fixture")

    def run_precheck(self, head):
        with tempfile.TemporaryDirectory() as scratch, mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            report = Path(scratch) / "report.json"
            code = precheck.main(["--base", "HEAD", "--head", head, "--backend", "host", "--cleanup",
                                  "--json", str(report)])
            data = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
        return code, out.getvalue(), data

    def test_pilot_certifies_and_wrong_member_is_refused(self):
        code, out, data = self.run_precheck(self.commit(PILOT_OLD, PILOT_NEW))
        self.assertEqual(code, 0, out)
        identity = data["cleanup"]["identity"]["units"][PILOT_TU]
        self.assertTrue(identity["identical"])
        self.assertEqual((identity["sections"], identity["symbols"]), ([84, 84], [122, 122]))
        self.assertIn("CLEANUP PASS: 1/1", out)
        code, out, data = self.run_precheck(self.commit(PILOT_OLD, PILOT_WRONG))
        self.assertEqual(code, 1, out)
        self.assertIn("object-drift", data["rules"])


# ---------------------------------------------------------------------------------------------------------------
# precheck orchestration (fake judge, real COFF bytes)


def judge_doc(rows, *, tu="src/a.cpp"):
    return {"summary": {}, "results": [{"tu": tu, "rows": rows, "gates": [], "expected": [],
                                        "verification_blockers": [], "object_verified": False}]}


class CleanupOrchestrationTests(unittest.TestCase):
    def run_main(self, base_rows, head_rows, *, extra=(), base_obj=None, head_obj=None, affected=("src/a.cpp",),
                 gate=None):
        plan = precheck.Plan("b", "h", changed=["src/a.cpp"], affected=list(affected))
        calls = []
        base_obj = tie_object() if base_obj is None else base_obj
        head_obj = tie_object() if head_obj is None else head_obj

        def judge_factory(backend, config, repo, image):
            def judge(revision, tus, objects):
                calls.append(revision)
                first = len(calls) == 1
                for tu in tus:
                    (Path(objects) / coff_identity.object_name(tu)).write_bytes(base_obj if first else head_obj)
                return judge_doc(base_rows if first else head_rows)
            return judge

        with mock.patch.object(precheck, "check_local_main"), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = precheck.main(["--backend", "host", "--base", "HEAD", "--cleanup", *extra],
                                 gate=gate or (lambda repo, base, head: ("pass", "report")),
                                 planner=lambda repo, base, head: plan, judge_factory=judge_factory,
                                 toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        return code, out.getvalue(), calls

    def partial(self, pct, status="PARTIAL", symbol="?f@@YAXXZ"):
        return [{"rva": "0x401000", "status": status, "pct": pct, "symbol": symbol, "name": "f"}]

    def test_partial_integer_tenths(self):
        code, out, _ = self.run_main(self.partial(87.2), self.partial(87.1))
        self.assertEqual(code, 0, out)
        code, out, _ = self.run_main(self.partial(87.2), self.partial(87.0))
        self.assertEqual(code, 1, out)
        self.assertIn("PARTIAL dropped 2 tenths", out)
        # Float noise inside one tenth is not a drop.
        code, out, _ = self.run_main(self.partial(87.24), self.partial(87.16))
        self.assertEqual(code, 0, out)

    def test_partial_deletion_and_loss_are_refused(self):
        for head in ([], self.partial(0, "MISSING"), self.partial(0, "MISNAMED"), self.partial(0, "WRONG_REFERENCE"),
                     self.partial(0, "COMPILE_ERROR"), self.partial(0, "UNKNOWN_RVA"),
                     self.partial(80.0, symbol="?other@@YAXXZ")):
            with self.subTest(head=head):
                code, out, _ = self.run_main(self.partial(80.0), head)
                self.assertEqual(code, 1, out)
                self.assertIn("partial-regression", out)

    def test_attested_drift_allows_only_junk_partial_deletion_and_reports_drift(self):
        extra = ("--trusted-batch-preview", "--attested-drift")
        code, out, _ = self.run_main(self.partial(24.9), [], extra=extra, head_obj=tie_object(targets=("A", "A")))
        self.assertEqual(code, 0, out)
        self.assertIn("ATTESTED DRIFT", out)
        code, out, _ = self.run_main(self.partial(25.0), [], extra=extra)
        self.assertEqual(code, 1, out)

    def test_object_drift_fails_cleanup(self):
        code, out, _ = self.run_main(self.partial(50.0), self.partial(50.0), head_obj=tie_object(targets=("A", "A")))
        self.assertEqual(code, 1, out)
        self.assertIn("object-drift", out)
        code, out, _ = self.run_main(self.partial(50.0), self.partial(50.0))
        self.assertEqual(code, 0, out)
        self.assertIn("CLEANUP PASS: 1/1", out)
        self.assertIn("UNCHANGED (PARTIAL 50.0%)", out)

    def test_empty_unit_set_is_refused(self):
        code, out, calls = self.run_main([], [], affected=())
        self.assertEqual(code, 1)
        self.assertIn("0/0", out)
        self.assertEqual(calls, [])

    def test_cleanup_rejects_compile_only_native_wine_and_skip_gate(self):
        for extra in (["--compile-only"], ["--backend", "native"], ["--backend", "wine"], ["--skip-gate"],
                      ["--backend", "host", "--attested-drift"]):
            with self.subTest(extra=extra), mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                code = precheck.main(["--base", "HEAD", "--cleanup", *extra], gate=lambda *a: ("pass", ""),
                                     planner=lambda *a: self.fail("must not plan"),
                                     toolchain=lambda path: {})
                self.assertEqual(code, 2, err.getvalue())

    def test_working_tree_never_certifies(self):
        with mock.patch.object(precheck, "working_tree_commit", side_effect=lambda repo, head: head):
            code, out, _ = self.run_main(self.partial(50.0), self.partial(50.0), extra=("--working-tree",))
        self.assertEqual(code, 1)
        self.assertIn("NOT CERTIFIED", out)

    def test_unchanged_label_display(self):
        old = {"src/a.cpp": {"rows": self.partial(87.2) + [{"rva": "0x402000", "status": "MISSING"}]}}
        new = {"src/a.cpp": {"rows": self.partial(87.2) + [{"rva": "0x402000", "status": "MISSING"}]}}
        labels = [r["label"] for r in precheck.function_rows(old, new, {"src/a.cpp"})]
        self.assertEqual(labels, ["UNCHANGED (PARTIAL 87.2%)", "UNCHANGED (MISSING)"])


class CleanupClassCliTests(unittest.TestCase):
    """--cleanup-class: the hosted `Cleanup:` class rules (one object-drift resolution and PARTIAL retention)."""

    def run_main(self, base_rows, head_rows, cleanup_class, *, base_obj=None, head_obj=None, extra=()):
        plan = precheck.Plan("b", "h", changed=["src/a.cpp"], affected=["src/a.cpp"])
        base_obj = tie_object() if base_obj is None else base_obj
        head_obj = tie_object() if head_obj is None else head_obj
        calls = []

        def judge_factory(backend, config, repo, image):
            def judge(revision, tus, objects):
                calls.append(revision)
                first = len(calls) == 1
                for tu in tus:
                    (Path(objects) / coff_identity.object_name(tu)).write_bytes(base_obj if first else head_obj)
                return judge_doc(base_rows if first else head_rows)
            return judge

        with mock.patch.object(precheck, "check_local_main"), \
                mock.patch.object(precheck, "ledger_rows", return_value=[]) as ledger, \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = precheck.main(["--backend", "host", "--base", "HEAD", "--cleanup-class", cleanup_class, *extra],
                                 gate=lambda repo, base, head: ("pass", "report"), planner=lambda *a: plan,
                                 judge_factory=judge_factory, toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        return code, out.getvalue(), ledger

    def partial(self, pct):
        return [{"rva": "0x401000", "status": "PARTIAL", "pct": pct, "symbol": "?f@@YAXXZ", "name": "f"}]

    def test_identity_classes_need_identical_objects(self):
        for cleanup in ("class-A", "class-C"):
            with self.subTest(cleanup=cleanup):
                code, out, ledger = self.run_main(self.partial(50.0), self.partial(50.0), cleanup)
                self.assertEqual(code, 0, out)
                self.assertIn("CLEANUP CLASS PASS", out)
                self.assertTrue(ledger.called)
                code, out, _ = self.run_main(self.partial(50.0), self.partial(50.0), cleanup,
                                             head_obj=tie_object(targets=("A", "A")))
                self.assertEqual(code, 1, out)
                self.assertIn("object-drift", out)
                self.assertIn("identity policy refused", out)

    def test_class_b_keeps_partial_rows_and_strict_drift(self):
        code, out, _ = self.run_main(self.partial(87.2), self.partial(87.1), "class-B")
        self.assertEqual(code, 0, out)
        code, out, _ = self.run_main(self.partial(87.2), self.partial(87.0), "class-B")
        self.assertEqual(code, 1, out)
        self.assertIn("partial-regression", out)
        code, out, _ = self.run_main(self.partial(50.0), self.partial(50.0), "class-B",
                                     head_obj=tie_object(targets=("A", "A")))
        self.assertEqual(code, 1, out)
        self.assertIn("strict policy refused", out)
        # Attested drift (the owner's approved batch) waives the same drift.
        code, out, _ = self.run_main(self.partial(50.0), self.partial(50.0), "attested-drift",
                                     head_obj=tie_object(targets=("A", "A")))
        self.assertEqual(code, 0, out)

    def test_default_keeps_the_ordinary_preflight_and_json_names_the_class(self):
        plan = precheck.Plan("b", "h", changed=["src/a.cpp"], affected=["src/a.cpp"])
        calls = []

        def judge_factory(backend, config, repo, image):
            def judge(revision, tus, objects):
                calls.append(revision)
                first = len(calls) == 1
                for tu in tus:
                    (Path(objects) / coff_identity.object_name(tu)).write_bytes(
                        tie_object() if first else tie_object(targets=("A", "A")))
                return judge_doc(self.partial(50.0))
            return judge

        with mock.patch.object(precheck, "check_local_main"), \
                mock.patch.object(precheck, "ledger_rows", return_value=[]) as ledger, \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = precheck.main(["--backend", "host", "--base", "HEAD"],
                                 gate=lambda repo, base, head: ("pass", "report"), planner=lambda *a: plan,
                                 judge_factory=judge_factory, toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        self.assertEqual(code, 0, out.getvalue())
        self.assertNotIn("Cleanup class", out.getvalue())
        self.assertFalse(ledger.called)
        # Explicitly requesting --cleanup-class none runs ordinary hosted drift parity (not a silent no-op).
        code, out, ledger = self.run_main(self.partial(50.0), self.partial(50.0), "none",
                                          head_obj=tie_object(targets=("A", "A")))
        self.assertEqual(code, 1, out)
        self.assertIn("Cleanup class none", out)
        self.assertIn("object-drift", out)
        self.assertTrue(ledger.called)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.json"
            code, out, _ = self.run_main(self.partial(50.0), self.partial(50.0), "class-B",
                                         extra=("--json", str(target)))
            doc = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual((code, doc["cleanup_class"], doc["drift"]["drift_policy"]), (0, "class-B", "ordinary"))

    def test_cleanup_class_needs_a_judge_backend(self):
        for extra in (["--compile-only"], ["--backend", "native"], ["--backend", "wine"]):
            with self.subTest(extra=extra), mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                code = precheck.main(["--base", "HEAD", "--cleanup-class", "class-B", *extra],
                                     gate=lambda *a: ("pass", ""), planner=lambda *a: self.fail("must not plan"),
                                     toolchain=lambda path: {})
                self.assertEqual(code, 2, err.getvalue())
        with self.assertRaises(SystemExit), mock.patch("sys.stderr", new_callable=io.StringIO):
            precheck.build_parser().parse_args(["--cleanup-class", "class-D"])


class GitFixture(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.repo = Path(self.scratch.name)
        self.git("init", "-q", "--template=")
        for key, value in (("user.name", "fixture"), ("user.email", "fixture@example.invalid"),
                           ("core.autocrlf", "false")):
            self.git("config", key, value)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True,
                              check=True).stdout.strip()

    def commit(self, files, message="c"):
        for name, text in files.items():
            path = self.repo / name
            if text is None:
                path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message, "--allow-empty")
        return self.git("rev-parse", "HEAD")


class RenameGuardRetiredTests(unittest.TestCase):
    def test_the_source_gate_owns_member_renames(self):
        """The PR-0 local rename guard is retired: G8 (tools/gates/name_table.py) enforces it on every PR."""
        self.assertFalse(hasattr(precheck, "rename_guard"))
        self.assertFalse(hasattr(precheck, "member_table"))
        self.assertNotIn("rename-guard", (HERE / "precheck.py").read_text(encoding="utf-8"))


class GateReceiptTests(GitFixture):
    def make(self, count=1, files=None):
        seed = {"config/map.json": json.dumps({"rows": []}) + "\n"}
        seed.update({f"src/f{i}.cpp": f"int f{i}() {{ return 1; }}\n" for i in range(count)})
        base = self.commit(seed)
        head = self.commit(files or {f"src/f{i}.cpp": f"int f{i}() {{ return 2; }}\n" for i in range(count)})
        return base, head

    def run_gate(self, base, head):
        out = self.repo / ".." / f"gate-{head[:8]}.json"
        subprocess.run([sys.executable, "-B", str(REPO / "tools/gates/gate.py"), str(self.repo), base, head,
                        "--json", str(out), "--report", os.devnull], capture_output=True)
        result = json.loads(out.read_text(encoding="utf-8"))
        out.unlink()
        return result

    def test_receipt_binding(self):
        base, head = self.make()
        result = self.run_gate(base, head)
        self.assertEqual(result["status"], "pass")
        precheck.verify_gate_receipt(result, self.repo, base, head)
        tampered = [
            {**result, "head_tree": result["base_tree"]},
            {**result, "base_tree": result["head_tree"]},
            {**result, "policy_sha256": "0" * 64},
            {**result, "gates": result["gates"][:7]},
            {**result, "gates": result["gates"][:7] + [result["gates"][0]]},
            {**result, "gates": [{**g, "status": "blocked"} if g["id"] == "G4" else g for g in result["gates"]]},
            {**result, "status": "error"},
            {**result, "status": "fail"},
        ]
        for bad in tampered:
            with self.subTest(bad=bad.get("status")), self.assertRaises(precheck.SetupError):
                precheck.verify_gate_receipt(bad, self.repo, base, head)

    def test_receipt_drives_main_and_failures_stop_before_judging(self):
        base, head = self.make(files={"src/f0.cpp": "int f0() { __asm nop; return 2; }\n"})
        result = self.run_gate(base, head)
        self.assertEqual(result["status"], "fail")
        receipt = self.repo / ".." / "receipt.json"
        receipt.write_text(json.dumps(result), encoding="utf-8")
        self.addCleanup(receipt.unlink)
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = precheck.main(["--base", base, "--head", head, "--gate-json", str(receipt), "--backend", "host"],
                                 repo=self.repo, planner=lambda *a: self.fail("must not plan"),
                                 toolchain=lambda path: {})
        self.assertEqual(code, 1)
        self.assertIn("GATE FAIL", out.getvalue())
        self.assertIn("(gate receipt", out.getvalue())

    def test_thirty_file_trusted_batch_preview(self):
        base, head = self.make(count=30)
        result = self.run_gate(base, head)
        g6 = next(g for g in result["gates"] if g["id"] == "G6")
        self.assertEqual(g6["status"], "fail")
        self.assertEqual(len(g6["findings"]), 27)
        waived, applied = precheck.trusted_batch_waiver(result)
        self.assertTrue(applied)
        self.assertEqual(waived["status"], "pass")
        receipt = self.repo / ".." / "receipt30.json"
        receipt.write_text(json.dumps(result), encoding="utf-8")
        self.addCleanup(receipt.unlink)
        plan = precheck.Plan(base, head, changed=[f"src/f{i}.cpp" for i in range(30)], affected=[])
        for extra, expected in (([], 1), (["--trusted-batch-preview"], 0)):
            with self.subTest(extra=extra), mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                code = precheck.main(["--base", base, "--head", head, "--gate-json", str(receipt), "--backend", "host",
                                      *extra], repo=self.repo, planner=lambda *a: plan,
                                     header_preview=lambda *a: ("pass", ""), toolchain=lambda path: {})
                self.assertEqual(code, expected, out.getvalue())
                if extra:
                    self.assertIn("LOCAL PREVIEW: trusted-batch G6", out.getvalue())
        # A passing gate carrying findings or a failing gate with none must be refused.
        bad_pass = {**result, "status": "pass",
                    "gates": [{**g, "status": "pass"} for g in result["gates"]]}
        with self.assertRaises(precheck.SetupError):
            precheck.verify_gate_receipt(bad_pass, self.repo, base, head)
        bad_fail = {**result, "status": "fail",
                    "gates": [{**g, "findings": []} if g["id"] == "G6" else g for g in result["gates"]]}
        with self.assertRaises(precheck.SetupError):
            precheck.verify_gate_receipt(bad_fail, self.repo, base, head)
        # The waiver never applies while G1 fails.
        g1_failed = {**result, "gates": [{**g, "status": "fail", "findings": [{"message": "x"}]} if g["id"] == "G1"
                                         else g for g in result["gates"]]}
        self.assertFalse(precheck.trusted_batch_waiver(g1_failed)[1])

    def test_fork_precheck_workflow_uses_the_gate_receipt(self):
        text = (REPO / ".github/workflows/fork-precheck.yml").read_text(encoding="utf-8")
        self.assertNotIn("--skip-gate", text)
        gate_line = next(l for l in text.splitlines() if "tools/gates/gate.py" in l)
        pre_line = next(l for l in text.splitlines() if "tools/local_check/precheck.py" in l)
        self.assertIn("--json /tmp/fork-precheck/gate.json", gate_line)
        self.assertIn("--gate-json /tmp/fork-precheck/gate.json", pre_line)
        self.assertLess(text.index(gate_line), text.index(pre_line))
        self.assertNotIn("--cleanup", pre_line)
        args = precheck.build_parser().parse_args(
            pre_line.split("precheck.py", 1)[1].split(">", 1)[0].split())
        self.assertEqual(args.gate_json, Path("/tmp/fork-precheck/gate.json"))
        self.assertEqual(args.backend, "host")


class PickCleanupTests(GitFixture):
    def state(self, records, main=None):
        files = {"index.json": json.dumps({"main": main or "0" * 40, "files": {}})}
        for tu, record in records.items():
            files[f"files/{tu}.json"] = json.dumps(record)
        self.commit(files)
        self.git("branch", "-f", "state")
        self.git("checkout", "-q", "--orphan", "main-fixture")
        self.git("rm", "-r", "-q", "-f", ".")
        base = self.commit({"config/map.json": json.dumps({"rows": [
            {"rva": "0x00401000", "size": 40, "role": "owned", "name": "?a@@YAXXZ"},
            {"rva": "0x00402000", "size": 400, "role": "owned", "name": "?b@@YAXXZ"},
            {"rva": "0x00403000", "size": 10, "role": "owned", "name": "?c@@YAXXZ"},
        ]})})
        return base

    def args(self, **kw):
        values = dict(base="HEAD", tier="defects", shard=None, limit=50, state_ref="state", no_gh=True, json=None)
        values.update(kw)
        return Namespace(**values)

    def test_priority_zero_order(self):
        records = {
            "src/a.cpp": {"verified": False, "error": False, "functions": {
                "0x00401000": ["PARTIAL", 60.0, False], "0x00402000": ["MATCH", 100, False],
                "0x00403000": ["PARTIAL", 90.0, False]}},
            "src/b.cpp": {"verified": False, "error": False, "functions": {"0x00404000": ["MISNAMED", 0, False]}},
            "src/c.cpp": {"verified": False, "error": False, "functions": {"0x00405000": ["WRONG_REFERENCE", 0, False]}},
            "src/d.cpp": {"verified": False, "error": False, "functions": {"0x00406000": ["MATCH", 100, True]}},
            "src/e.cpp": {"verified": True, "error": False, "functions": {"0x00407000": ["MATCH", 100, True]}},
            "src/lua-4.0.1/Lua/llex.c": {"verified": False, "error": False, "functions": {"0x00757200": ["MISNAMED", 0, False]}},
            "src/Code/Tools/Exporter/exp.cpp": {"verified": False, "error": False, "functions": {"0x00757300": ["WRONG_REFERENCE", 0, False]}},
        }
        self.state(records)
        lines = []
        args = self.args(json=self.repo / ".." / "pick.json")
        self.addCleanup(lambda: args.json.unlink(missing_ok=True))
        self.assertEqual(precheck.pick_cleanup(args, self.repo, inventory=debt_inventory.Inventory([]),
                                               out=lines.append), 0)
        picked = json.loads(args.json.read_text(encoding="utf-8"))["items"]
        self.assertEqual([(i["kind"], i["rva"]) for i in picked], [
            ("WRONG_REFERENCE", "0x00405000"), ("MISNAMED", "0x00404000"),
            ("PARTIAL", "0x00403000"), ("PARTIAL", "0x00401000"),
            ("UNPROVEN_MATCH", "0x00402000"), ("VERIFY", None)])
        self.assertEqual(picked[-1]["tu"], "src/d.cpp")
        self.assertTrue(any("Priority 0" in l for l in lines))

    def test_shards_partition_and_open_pull_requests_exclude(self):
        records = {f"src/u{i}.cpp": {"verified": False, "error": False,
                                     "functions": {f"0x0050{i:04X}": ["MISNAMED", 0, False]}} for i in range(12)}
        self.state(records)
        seen = []
        for k in (1, 2, 3):
            args = self.args(shard=(k, 3), json=self.repo / ".." / f"s{k}.json")
            precheck.pick_cleanup(args, self.repo, inventory=debt_inventory.Inventory([]), out=lambda *_: None)
            seen.append({i["tu"] for i in json.loads(args.json.read_text())["items"]})
            args.json.unlink()
        self.assertEqual(set().union(*seen), set(records))
        self.assertEqual(sum(map(len, seen)), 12)
        gh = lambda: ([(7, "someone", "Fix 0x00500003", []), (8, "x", "", ["src/u4.cpp"])], "me")
        args = self.args(no_gh=False, json=self.repo / ".." / "gh.json")
        precheck.pick_cleanup(args, self.repo, gh=gh, inventory=debt_inventory.Inventory([]), out=lambda *_: None)
        tus = {i["tu"] for i in json.loads(args.json.read_text())["items"]}
        args.json.unlink()
        self.assertNotIn("src/u3.cpp", tus)
        self.assertNotIn("src/u4.cpp", tus)
        self.assertEqual(len(tus), 10)

    def test_promote_and_class_b_gates(self):
        self.state({})
        inv = debt_inventory.Inventory([
            debt_inventory.Row("draft", "include/Draft/Gadget.h", 1, "active", json.dumps({"includers": ["src/a.cpp"], "address_named": False}), True, ""),
            debt_inventory.Row("draft", "include/Draft/Rva00123456.h", 1, "active", json.dumps({"includers": ["src/b.cpp"], "address_named": True}), False, ""),
            debt_inventory.Row("draft", "include/Draft/Unused.h", 1, "unused", json.dumps({"includers": [], "address_named": False}), False, ""),
            debt_inventory.Row("offset_member", "include/Thing.h", 3, "typed", "Thing::m_unk0x14"),
            debt_inventory.Row("stand_in", "src/a.cpp", 9, "c_pointer_cast"),
        ])
        lines = []
        args = self.args(tier="all", json=self.repo / ".." / "all.json")
        precheck.pick_cleanup(args, self.repo, inventory=inv, out=lines.append)
        items = json.loads(args.json.read_text())["items"]
        args.json.unlink()
        self.assertFalse(precheck.CLASS_B_ENABLED)
        self.assertEqual([(i["kind"], i["tu"]) for i in items], [("PROMOTE", "include/Draft/Gadget.h")])
        self.assertTrue(any("Class B is closed" in l for l in lines))
        with mock.patch.object(precheck, "CLASS_B_ENABLED", True):
            args = self.args(tier="class-b", json=self.repo / ".." / "b.json")
            precheck.pick_cleanup(args, self.repo, inventory=inv, out=lambda *_: None)
            items = json.loads(args.json.read_text())["items"]
            args.json.unlink()
        self.assertEqual([i["kind"] for i in items], ["RETYPE"])  # never a stand-in edit
        gh = lambda: ([(1, "me", "Cleanup: promote", []), (2, "me", "Cleanup: promote", [])], "me")
        args = self.args(tier="promote", no_gh=False, json=self.repo / ".." / "p.json")
        precheck.pick_cleanup(args, self.repo, gh=gh, inventory=inv, out=lambda *_: None)
        self.assertEqual(json.loads(args.json.read_text())["items"], [])
        args.json.unlink()


# ---------------------------------------------------------------------------------------------------------------
# debt_inventory.py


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

FIXTURE_FILES = {
    "include/Thing.h": (
        "#pragma once\n#include <stddef.h>\n"
        "class ThingData {\npublic:\n\tstatic void buildFieldParse(MultiIniFieldParse &parse);\n"
        "\tInt m_slots;\n\tReal m_rate;\nprivate:\n\tInt m_hidden;\npublic:\n\tUnsignedByte m_unk0x10[4];\n"
        "\tInt m_unk0x14;\n};\n"
        "typedef char ThingData_off_slots[(offsetof(ThingData, m_slots) == 0x4) ? 1 : -1];\n"
        "typedef char ThingData_off_rate[(offsetof(ThingData,m_rate)==8)?1:-1];\n"
        "typedef char ThingData_off_hidden[(offsetof(ThingData, m_hidden) == 0xC) ? 1 : -1];\n"
        "enum Color { COLOR_RED = 1, COLOR_GREEN, COLOR_0x3 = 3, COLOR_ALIAS = 2 };\n"
        "enum Mode { MODE_A, MODE_B = 1 << 2, MODE_C };\n"
        "enum ObjectID { INVALID_ID = 0, FORCE_OBJECTID_LONG = 0x7fffffff };\n"
        "enum Opaque { OPAQUE_A = SOME_MACRO };\n"
        "class Rva00456789 { int x; };\n"
    ),
    "include/Draft/Gadget.h": "struct Gadget { int m_unk0x4; };\n",
    "include/Draft/Inner.h": "struct Inner { int a; };\n",
    "include/Draft/Rva00123456.h": '#include "Draft/Inner.h"\nstruct Rva00123456 { int b; };\n',
    "include/Draft/Unused.h": "struct Unused { int c; };\n",
    "include/Rva00ABCDEF.h": "struct Rva00ABCDEF { int d; };\n",
    "src/Thing.cpp": (
        '#include "Thing.h"\n#include "Draft/Gadget.h"\n#include "Draft/Rva00123456.h"\n'
        "// FUNCTION: BFME2 0x00468301 size=10 name=?f@@YAXXZ\n"
        "// See 0x00468301 for the caller.\n"
        "static const FieldParse s_thingFieldParse[] =\n{\n"
        '\t{ "Slots", INI::parseInt, 0, 0x4 },\n'
        '\t{ "Rate", INI::parseReal, 0, 8 },\n'
        '\t{ "Hidden", INI::parseInt, 0, 0xC },\n'
        '\t{ "Unknown", INI::parseInt, 0, 0x20 },\n'
        '\t{ "Named", INI::parseInt, 0, offsetof(ThingData, m_slots) },\n'
        '\t{ "Zero", INI::parseInt, 0, 0 },\n'
        '\t{ "Stride", INI::parseInt, 0, 2 * sizeof(int) },\n'
        '\t{ "Other", INI::parseInt, 0, sizeof(ThingData) },\n'
        "\t{ 0, 0, 0, 0 }\n};\n"
        "static const FieldParse s_sharedFieldParse[] =\n{\n\t{ \"A\", INI::parseInt, 0, 0x4 },\n};\n"
        "void ThingData::buildFieldParse(MultiIniFieldParse &parse)\n{\n\tparse.add(s_thingFieldParse,0);\n}\n"
        "void Other::buildFieldParse(MultiIniFieldParse &parse)\n{\n\tparse.add(s_sharedFieldParse, 0);\n}\n"
        "void Third::buildFieldParse(MultiIniFieldParse &parse)\n{\n\tparse.add(s_sharedFieldParse, 0);\n}\n"
        "int g(int v) {\n"
        "\tColor a = (Color)1; Color b = (Color)2; Color c = (Color)3; Mode d = (Mode)4; Mode e = (Mode)5;\n"
        "\tObjectID f = (ObjectID)0; Opaque o = (Opaque)1;\n"
        "\tThing *t = (Thing *)p; Thing *u = static_cast<Thing *>(p); const Thing &w = const_cast<const Thing &>(*t);\n"
        "\tLPBYTE bytes = (LPBYTE)p; LPVOID any = 0;\n"
        "\tint g_ObfSlot00DC22AC = 0; int sub_00401000 = 0;\n"
        "\treturn 0;\n}\n"
        "__declspec(dllimport) int imported(void);\n"
        "static void (Thing::*const s_forceUpdate)() = &Thing::update;\n"
        "static void (*s_forceHelper)() = &helper;\n"
        "static void (*s_used)() = &helper;\nvoid call() { s_used(); }\n"
    ),
    "src/Frozen.cpp": (
        "static const FieldParse s_frozenFieldParse[] =\n{\n\t{ \"Slots\", INI::parseInt, 0, 0x4 },\n};\n"
        "void ThingData::buildFieldParse(MultiIniFieldParse &parse)\n{\n\tparse.add(s_frozenFieldParse, 0);\n}\n"
        "int line() { return __LINE__; }\n"
    ),
    "src/vendored/upstream.cpp": "int x = (int)0x00401000; // 0x00401000\n",
}


class DebtInventoryTests(unittest.TestCase):
    def test_offset_shaped_matrix(self):
        self.assertEqual((len(OFFSET_POSITIVES), len(OFFSET_NEGATIVES)), (30, 22))
        self.assertEqual([n for n in OFFSET_POSITIVES if not debt_inventory.is_offset_shaped(n)], [])
        self.assertEqual([n for n in OFFSET_NEGATIVES if debt_inventory.is_offset_shaped(n)], [])

    def inventory(self):
        policy = debt_inventory.Policy(vendored=("src/vendored/",))
        return debt_inventory.inventory(FIXTURE_FILES, policy=policy)

    def rows(self, cohort, inv=None):
        return (inv or self.inventory()).by_cohort(cohort)

    def test_fieldparse_cohort_and_class_a_eligibility(self):
        inv = self.inventory()
        rows = {r.detail.split(":", 1)[1]: r for r in self.rows("fieldparse", inv)
                if r.detail.startswith("s_thingFieldParse:")}
        self.assertEqual({k: r.kind for k, r in rows.items()},
                         {"0x4": "bare", "8": "bare", "0xC": "bare", "0x20": "bare", "2 * sizeof ( int )": "stride",
                          "sizeof ( ThingData )": "arithmetic"})
        # The shared table's row (added by two buildFieldParse) is not eligible either.
        shared = [r for r in self.rows("fieldparse", inv) if r.detail.startswith("s_sharedFieldParse")]
        self.assertEqual([(r.eligible, r.reason) for r in shared], [(False, "shared table")])
        self.assertTrue(rows["0x4"].eligible)
        self.assertIn("m_slots", rows["0x4"].reason)
        self.assertTrue(rows["8"].eligible)
        self.assertFalse(rows["0xC"].eligible)
        self.assertIn("private", rows["0xC"].reason)
        self.assertFalse(rows["0x20"].eligible)
        # Qualified class-member FieldParse tables (e.g. `const FieldParse Foo::m_table[] = { ... };`) are parsed too.
        qsrc = debt_inventory.lex(
            "const FieldParse ThingData::m_fieldParseTable[] = {\n"
            '\t{ "Slots", INI::parseInt, 0, 0x4 },\n\t{ 0, 0, 0, 0 }\n};\n'
            "void ThingData::buildFieldParse(MultiIniFieldParse &p) { p.add(m_fieldParseTable, 0); }\n"
        )
        qrows = debt_inventory.fieldparse_rows(
            "src/Q.cpp", qsrc,
            offset_asserts={("ThingData", "m_slots"): 0x4},
            members_by_owner={"ThingData": {"m_slots": "public"}},
        )
        self.assertEqual([(r.kind, r.eligible, r.reason) for r in qrows], [("bare", True, "ThingData::m_slots")])

    def test_line_frozen_files_are_not_eligible(self):
        inv = self.inventory()
        rows = self.rows("line_frozen", inv)
        self.assertEqual([(r.path, r.kind) for r in rows], [("src/Frozen.cpp", "__LINE__")])
        frozen = [r for r in self.rows("fieldparse", inv) if r.path == "src/Frozen.cpp"]
        self.assertEqual([(r.eligible, r.reason) for r in frozen], [(False, "line-frozen file")])

    def test_enum_casts(self):
        rows = {r.detail: r for r in self.rows("enum_cast")}
        self.assertTrue(rows["(Color)1"].eligible)
        self.assertEqual(rows["(Color)1"].reason, "COLOR_RED")
        self.assertFalse(rows["(Color)2"].eligible)  # COLOR_GREEN and COLOR_ALIAS
        self.assertFalse(rows["(Color)3"].eligible)  # placeholder only
        self.assertTrue(rows["(Mode)4"].eligible)
        self.assertEqual(rows["(Mode)5"].reason, "MODE_C")
        self.assertFalse(rows["(ObjectID)0"].eligible)
        self.assertEqual(rows["(ObjectID)0"].reason, "sentinel or opaque enum")
        self.assertFalse(rows["(Opaque)1"].eligible)

    def test_drafts(self):
        drafts = {r.path: r for r in self.rows("draft")}
        self.assertEqual(drafts["include/Draft/Gadget.h"].kind, "active")
        self.assertTrue(drafts["include/Draft/Gadget.h"].eligible)
        self.assertEqual(drafts["include/Draft/Rva00123456.h"].kind, "active")
        self.assertFalse(drafts["include/Draft/Rva00123456.h"].eligible)
        self.assertEqual(drafts["include/Draft/Inner.h"].kind, "draft_only")
        self.assertEqual(drafts["include/Draft/Unused.h"].kind, "unused")
        self.assertIn("deferred", drafts["include/Draft/Unused.h"].reason)

    def test_lexical_cohorts(self):
        inv = self.inventory()
        hex_rows = self.rows("hex_comment", inv)
        self.assertEqual([(r.path, r.line) for r in hex_rows], [("src/Thing.cpp", 5)])  # annotation line skipped
        self.assertEqual({r.path for r in self.rows("rva_header", inv)}, {"include/Thing.h", "include/Rva00ABCDEF.h"})
        self.assertEqual([r.kind for r in self.rows("declspec", inv)], ["dllimport"])
        self.assertEqual([r.detail for r in self.rows("address_identifier", inv)], ["g_ObfSlot00DC22AC"])
        forcers = {r.detail: r.kind for r in self.rows("emission_forcer", inv)}
        self.assertEqual(forcers, {"s_forceUpdate": "DEAD_NOOP", "s_forceHelper": "EMITTED"})
        members = {r.detail: r.kind for r in self.rows("offset_member", inv)}
        self.assertEqual(members, {"ThingData::m_unk0x10": "byte_array", "ThingData::m_unk0x14": "typed",
                                   "Gadget::m_unk0x4": "typed"})

    def test_stand_in_joint_scoring_leaves_ratchets_unchanged(self):
        inv = self.inventory()
        summary = inv.summary()["stand_in"]
        kinds = summary["by_kind"]
        self.assertEqual(kinds.get("named_pointer_cast"), 2)
        self.assertEqual(kinds.get("pointer_typedef_cast"), 1)
        self.assertEqual(kinds.get("void_alias"), 1)
        self.assertEqual(summary["cast_cohort"],
                         kinds.get("c_pointer_cast", 0) + kinds["named_pointer_cast"] + kinds["pointer_typedef_cast"])
        source = debt_inventory.lex(FIXTURE_FILES["src/Thing.cpp"])
        g4 = debt_inventory.ratchets.counts(source)
        self.assertNotIn("named_pointer_cast", g4)
        self.assertEqual(len(g4["c_pointer_cast"]), kinds.get("c_pointer_cast", 0))
        self.assertNotIn("named_pointer_cast", debt_inventory.ratchets.RULES)

    def test_vendored_files_are_left_out(self):
        self.assertFalse([r for r in self.inventory().rows if r.path.startswith("src/vendored/")])

    def test_source_only_path_never_reads_the_retail_image(self):
        real_open, real_read = open, Path.read_bytes

        def guarded_open(file, *a, **k):
            if "game.dat" in str(file):
                raise AssertionError("debt_inventory opened the retail image")
            return real_open(file, *a, **k)

        def guarded_read(self_path):
            if self_path.name == "game.dat":
                raise AssertionError("debt_inventory read the retail image")
            return real_read(self_path)

        with tempfile.TemporaryDirectory() as scratch:
            repo = Path(scratch)
            subprocess.run(["git", "init", "-q", "--template=", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "core.autocrlf", "false"], check=True)
            for name, text in FIXTURE_FILES.items():
                (repo / name).parent.mkdir(parents=True, exist_ok=True)
                (repo / name).write_text(text, encoding="utf-8", newline="\n")
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=f", "-c", "user.email=f@f", "commit", "-qm", "f"],
                           check=True)
            self.assertFalse((repo / "baseline/game.dat").exists())
            with mock.patch("builtins.open", guarded_open), mock.patch.object(Path, "read_bytes", guarded_read):
                files = debt_inventory.git_tree_files(repo, "HEAD")
                inv = debt_inventory.inventory(files)
                self.assertTrue(inv.rows)
                debt_inventory.delta(files, files, list(files))
            done = subprocess.run([sys.executable, "-B", str(REPO / "tools/gates/debt_inventory.py"), "--repo", str(repo),
                                   "--no-cache"], capture_output=True, text=True, cwd=repo,
                                  env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn('"fieldparse"', done.stdout)
        with self.assertRaises(ValueError):
            debt_inventory.retail_enrichment(debt_inventory.Inventory([]), None)

    def test_module_is_stdlib_only(self):
        import ast
        allowed_local = {"cpp", "ratchets", "definitions"}
        for path in (REPO / "tools/gates/debt_inventory.py", HERE / "coff_identity.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = ([a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) else
                         [node.module.split(".")[0]] if isinstance(node, ast.ImportFrom) and node.module else [])
                for name in names:
                    self.assertTrue(name in sys.stdlib_module_names or name in allowed_local, f"{path.name}: {name}")

    def test_gate_policy_digest_covers_the_inventory(self):
        sys.path.insert(0, str(REPO / "tools/gates"))
        import gate
        # PR-3 wires the inventory into the gate, so the policy digest seals it (with the name tables).
        for name in ("debt_inventory.py", "name_table.py", "rva_regions.py"):
            self.assertIn(name, gate.POLICY_FILES)

    def test_real_tree_pins(self):
        """The checked-out tree: the pilot row is Class A eligible and the measured cohorts keep their sizes."""
        with tempfile.TemporaryDirectory() as cache:
            _, inv = debt_inventory.cached_inventory(REPO, "HEAD", cache=cache)
            again = debt_inventory.cached_inventory(REPO, "HEAD", cache=cache)[1]
        self.assertEqual(len(inv.rows), len(again.rows))
        pilot = [r for r in inv.by_cohort("fieldparse") if r.path == PILOT_TU and r.line == 210]
        self.assertEqual(len(pilot), 1)
        self.assertTrue(pilot[0].eligible, pilot[0].reason)
        self.assertIn("m_slots", pilot[0].reason)
        summary = inv.summary()
        self.assertEqual(summary["draft"]["kinds"].get("unused", 0) > 0, True)
        self.assertEqual(sum(summary["draft"]["kinds"].values()),
                         len([p for p in subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", "HEAD",
                                                         "include/Draft/"], capture_output=True, text=True,
                                                        check=True).stdout.split() if p.endswith(".h")]))
        self.assertEqual(len({r.path for r in inv.by_cohort("line_frozen")}), 3)


if __name__ == "__main__":
    unittest.main()
