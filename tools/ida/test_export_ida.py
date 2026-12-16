"""Tests for the BFME2 IDA/Ghidra kit (tools/ida).

    python3 -B -m unittest discover -s tools/ida

LiveKitTests builds the real kit twice from config/map.json + config/symbols.json
(+ origin/progress verdicts when the ref is available) and checks determinism and
the P0/P1 regressions. FakeIdaTests run the generated importer and findings
exporter against an in-memory IDA so idempotency, upgrades and user-preservation
rules are exercised without IDA.
"""
import csv
import hashlib
import importlib.util
import io
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import export_ida as X  # noqa: E402

csv.field_size_limit(1 << 30)
RETAIL = "f0" * 32
SNAP = "ab" * 32
BASE = 0x400000


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


# ===========================================================================
# Placeholder classifier
# ===========================================================================
class ClassifierTests(unittest.TestCase):
    REAL = [
        "??_7SyncObject@@6B@", "??_7W3DHordeModelDraw@@6B@", "??0Image@Gdiplus@@QAE@XZ",
        "?TheEmptyString@AsciiString@@2V1@B", "_GUID_ee883b17_0778_4b18_a12b_e44c0d298412",
        "?m_added@Foo@@2HA", "?facade@Decade@@QAEXXZ", "_GetACP@0", "?CRC32@@YAIPBXI@Z",
        "__ehhandler$?CreateGameEngine@@YAPAVGameEngine@@XZ", "?Matrix3D@@YAXXZ",
    ]
    PLACEHOLDER = [
        "??_7Rva00040ECE@@6B@", "??_7Rva005FPrimaryCallbacks@@6B@", "??1Rva00001E13@@QAE@XZ",
        "??_ERva00001F18@@UAEPAXI@Z", "??_GRva00002926Element@@QAEPAXI@Z", "??0Rva00001199@@QAE@XZ",
        "??BRva00001234@@QAEHXZ", "?g_00BC68F0@@3QBQBXB", "_vtbl_00BC7F74",
        "_RuntimeDispatchCore_00007AF3", "?bfmeFillCount82DD70@@YAXXZ",
        "?AsciiStringCopyConstructAtRva0002C485@@YAXXZ", "?$S1@?1??Rva00035C90Get@@YAPAVRva00041004@@XZ@4IA",
        "??_7Rva005FEA50Base@FXParticleSystem@@6B@", "uw_0075b500", "Unwind@00b5b514", "_d_0088d240",
    ]
    PARTIAL = [
        "?getPristineBonePositionsForConditionState@Rva000C4069@@QAEXXZ",
        "?rva0001BC90@ios_base@_STL@@QAEXXZ", "?dup_002EE10@INI@@QAEXXZ",
        "?swapPoints@@YAXAAURva0030D111Point@@0@Z",
    ]

    def test_real(self):
        for n in self.REAL:
            self.assertEqual(X.placeholder_class(n, "N:ledger"), "real", n)

    def test_placeholder(self):
        for n in self.PLACEHOLDER:
            self.assertEqual(X.placeholder_class(n, ""), "placeholder", n)

    def test_partial(self):
        for n in self.PARTIAL:
            self.assertEqual(X.placeholder_class(n, ""), "partial", n)

    def test_evidence_and_empty(self):
        self.assertEqual(X.placeholder_class("?alpha@@YAXXZ", "?:placeholder"), "placeholder")
        self.assertEqual(X.placeholder_class("", "N:ledger"), "placeholder")

    def test_name_validity(self):
        self.assertTrue(X.name_is_valid("?alpha@@YAXXZ"))
        self.assertFalse(X.name_is_valid("a|b"))
        self.assertFalse(X.name_is_valid("a b"))
        self.assertFalse(X.name_is_valid("x" * 512))


# ===========================================================================
# Live repository data
# ===========================================================================
def _verdicts_file(tmp):
    env = os.environ.get("BFME2_VERDICTS")
    if env and os.path.isfile(env):
        return env
    out = os.path.join(tmp, "verdicts.json")
    proc = subprocess.run(["git", "-C", REPO, "show", "origin/progress:worklist/inputs/verdicts.json"],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if proc.returncode != 0 or not proc.stdout:
        return None
    with open(out, "wb") as f:
        f.write(proc.stdout)
    return out


@unittest.skipUnless(os.path.isfile(os.path.join(REPO, "config", "map.json")), "needs config/map.json")
class LiveKitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="bfme2_kit_test_")
        cls.verdicts = _verdicts_file(cls.tmp)
        cls.a = os.path.join(cls.tmp, "a")
        cls.b = os.path.join(cls.tmp, "b")
        cls.manifest = X.build_kit(REPO, cls.a, cls.verdicts, zip_path=os.path.join(cls.tmp, "a.zip"))
        X.build_kit(REPO, cls.b, cls.verdicts, zip_path=os.path.join(cls.tmp, "b.zip"))
        cls.rows = read_tsv(os.path.join(cls.a, "bfme2_symbols.tsv"))
        cls.objects = read_tsv(os.path.join(cls.a, "bfme2_objects.tsv"))
        with open(os.path.join(REPO, "config", "symbols.json"), encoding="utf-8") as f:
            cls.sym = json.load(f)
        with open(os.path.join(REPO, "config", "map.json"), encoding="utf-8") as f:
            cls.map = json.load(f)
        cls.by_va = {}
        for r in cls.rows:
            cls.by_va.setdefault(r["va"], []).append(r)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- determinism ---------------------------------------------------
    def test_two_builds_are_byte_identical(self):
        names = sorted(os.listdir(self.a))
        self.assertEqual(names, sorted(os.listdir(self.b)))
        for n in names:
            with open(os.path.join(self.a, n), "rb") as fa, open(os.path.join(self.b, n), "rb") as fb:
                self.assertEqual(fa.read(), fb.read(), n)
        with open(os.path.join(self.tmp, "a.zip"), "rb") as fa, open(os.path.join(self.tmp, "b.zip"), "rb") as fb:
            self.assertEqual(fa.read(), fb.read())

    def test_lf_only_and_manifest_hashes(self):
        for n, entry in self.manifest["files"].items():
            path = os.path.join(self.a, n)
            with open(path, "rb") as f:
                data = f.read()
            self.assertNotIn(b"\r\n", data, n)
            self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"], n)
            self.assertEqual(len(data), entry["bytes"], n)
        self.assertEqual(self.manifest["files"]["bfme2_symbols.tsv"]["rows"], len(self.rows))
        self.assertEqual(self.manifest["retail_sha256"], self.sym["retail_sha256"])
        self.assertEqual(self.manifest["map_snapshot"], self.map["snapshot"])

    def test_sorted_by_va_kind_name(self):
        keys = [(int(r["va"], 16), int(r["kind_rank"]), r["name"]) for r in self.rows]
        self.assertEqual(keys, sorted(keys))

    # ---- P0-1 ----------------------------------------------------------
    def test_unproven_candidates_never_applied(self):
        proven = {(int(c["rva"], 16), name) for name, p in self.sym["symbols"].items()
                  for c in p["candidates"] if c.get("proven")}
        for r in self.rows:
            if r["kind"] == "hint":
                self.assertEqual(r["apply"], "0", r["name"])
                self.assertIn("hint=unproven", r["cmt"])
            if r["kind"] == "data" and r["apply"] == "1":
                self.assertIn((int(r["rva"], 16), r["name"]), proven)
        self.assertEqual(self.manifest["stats"]["unproven_hint_rows_applied"], 0)

    def test_multi_proven_applies_first_rva_only(self):
        rows = [r for r in self.rows if r["name"] == "??1exception@@UAE@XZ"]
        applied = [r for r in rows if r["apply"] == "1"]
        self.assertLessEqual(len(applied), 1)
        dups = [r for r in rows if "icf-dup-of=" in r["cmt"]]
        self.assertTrue(dups or len(rows) == 1)

    # ---- P0-2 ----------------------------------------------------------
    def test_one_primary_and_at_most_one_applied_per_va(self):
        for va, group in self.by_va.items():
            self.assertEqual(sum(r["primary"] == "1" for r in group), 1, va)
            self.assertLessEqual(sum(r["apply"] == "1" for r in group), 1, va)
        applied = [r["name"] for r in self.rows if r["apply"] == "1"]
        self.assertEqual(len(applied), len(set(applied)), "applied names must be unique")

    def test_junk_never_beats_a_real_vtable(self):
        bad = []
        for va, group in self.by_va.items():
            real_vt = [r for r in group if r["kind"] == "vtable" and r["name_class"] == "real"]
            applied = [r for r in group if r["apply"] == "1"]
            if not real_vt or not applied:
                continue
            win = applied[0]
            if win["kind"] == "hint" or win["name_class"] == "placeholder" or (
                    win["kind"] == "vtable" and win["name_class"] != "real"):
                bad.append((va, win["name"]))
        self.assertEqual(bad, [])
        for r in self.rows:
            if r["apply"] == "1":
                self.assertFalse(r["name"].startswith("??_7Rva"), r["name"])
                self.assertFalse(r["name"].startswith("?g_00"), r["name"])
                self.assertNotIn("_vtbl_", r["name"])

    # ---- P0-3 ----------------------------------------------------------
    def test_every_rva_vtable_name_is_caught(self):
        names = [n for n in self.sym["vtables"] if n.startswith("??_7Rva")]
        self.assertTrue(names)
        for n in names:
            self.assertNotEqual(X.placeholder_class(n), "real", n)

    def test_no_real_name_false_positives(self):
        """Every token the classifier flags carries an address-like hex run with digits."""
        addr_like = re.compile(r"(?i)(?:0x[0-9a-f]+|[0-9a-f]{4,8})")
        names = set(self.sym["vtables"]) | set(self.sym["symbols"])
        for r in self.map["rows"]:
            names.update(r.get("accepted_names") or [])
        offenders = []
        for n in names:
            head, tail = X.name_tokens(n)
            for tok in head + tail:
                if X.is_address_token(tok):
                    runs = [m.group(0) for m in addr_like.finditer(tok)]
                    if not any(sum(ch.isdigit() for ch in run) >= 1 for run in runs):
                        offenders.append((n, tok))
        self.assertEqual(offenders[:20], [])

    # ---- P0-4 / P1-6 ---------------------------------------------------
    def test_idc_is_chunked_and_comment_preserving(self):
        with open(os.path.join(self.a, "bfme2_symbols.idc"), encoding="utf-8") as f:
            idc = f.read()
        self.assertIn('strstr(old, "[BFME2]") == -1', idc)
        self.assertIn("(f & FF_NAME) != 0 && (f & FF_LABL) == 0", idc)
        parts = re.split(r"\nstatic part_\d{4}\(delta\) \{\n", idc)[1:]
        self.assertTrue(parts)
        eas = []
        for part in parts:
            body = part.split("\n}\n", 1)[0]
            calls = re.findall(r'bfme2_apply\((0x[0-9A-F]{8}) \+ delta, "((?:[^"\\]|\\.)*)"', body)
            self.assertLessEqual(len(calls), X.IDC_CHUNK)
            for ea, name in calls:
                eas.append(ea)
                self.assertLessEqual(len(name), 511)
        self.assertEqual(len(eas), len(set(eas)), "one IDC call per EA")
        self.assertNotIn("set_func_cmt(ea, cmt, 1)", idc)
        self.assertNotIn("set_cmt(ea, cmt, 1)", idc)

    # ---- P1-3 / P1-4 / joins --------------------------------------------
    def test_object_join_uses_row_object(self):
        diff = [r for r in self.map["rows"] if r.get("name") and r.get("object_id")
                and r["object_id"] != r["object"] and r["object"] not in ("", "unknown")][:200]
        self.assertTrue(diff)
        for mr in diff:
            va = "0x%08X" % (BASE + int(mr["rva"], 16))
            row = next(r for r in self.by_va[va] if r["kind"] == "code")
            self.assertEqual(row["object"], mr["object"])
            self.assertEqual(row["raw_object"], mr["object_id"])
            self.assertIn("raw=" + mr["object_id"], row["cmt"])

    def test_code_owner_resolution(self):
        rows = sorted((int(m["rva"], 16), m) for m in self.map["rows"])
        starts = [a for a, _ in rows]
        import bisect
        items = {int(d["rva"], 16): d for d in self.sym["data_items"] if d["owner_object"].startswith("code:")}
        checked = 0
        for r in self.rows:
            if r["owner"] != "via-code":
                continue
            item = items.get(int(r["rva"], 16))
            if item is None:
                continue
            crva = int(item["owner_object"][5:], 16)
            i = bisect.bisect_right(starts, crva) - 1
            self.assertEqual(r["object"], rows[i][1]["object"])
            checked += 1
            if checked > 200:
                break
        self.assertGreater(checked, 0)
        self.assertEqual(sum(1 for r in self.rows if "obj=code:" in r["cmt"]), 0)

    def test_objects_layout_order_and_folders(self):
        starts = []
        for o in self.objects:
            rs = X.parse_ranges(o["text_ranges"])
            starts.append(min(a for a, _ in rs) if rs else 1 << 40)
        self.assertEqual(starts, sorted(starts))
        self.assertEqual([int(o["layout_idx"]) for o in self.objects], list(range(len(self.objects))))
        for o in self.objects:
            self.assertTrue(o["folder"].startswith(("/BFME2/text/", "/BFME2/imports/")), o["folder"])
            if o["path"].startswith("import/"):
                self.assertTrue(o["folder"].startswith("/BFME2/imports/"))
            else:
                self.assertRegex(o["folder"], r"^/BFME2/text/\d{4}-\d{4}/%04d %s " % (int(o["layout_idx"]), o["object"]))
        malloc = next(o for o in self.objects if o["path"] == "import/msvcr71.dll!malloc")
        self.assertEqual(malloc["tu"], "import/msvcr71.dll!malloc")
        self.assertEqual(malloc["folder"], "/BFME2/imports/msvcr71.dll")
        self.assertGreater(self.manifest["stats"]["link_inversions"], 0)

    def test_verdict_and_src_join(self):
        if not self.verdicts:
            self.skipTest("origin/progress verdicts not available")
        with open(self.verdicts, encoding="utf-8") as f:
            v = json.load(f)
        self.assertEqual(self.manifest["verdict_sha"], v["sha"])
        code = {int(r["rva"], 16): r for r in self.rows if r["kind"] == "code"}
        n = 0
        for tu, payload in v["tus"].items():
            proven = {int(k, 16) for k in payload.get("proven", [])}
            for k, (status, _pct) in payload["rows"].items():
                rva = int(k, 16)
                if rva not in code:
                    continue
                self.assertEqual(code[rva]["verdict"], status)
                self.assertEqual(code[rva]["proven"], "1" if rva in proven else "0")
                n += 1
        self.assertGreater(n, 1000)
        self.assertEqual(self.manifest["stats"]["verdict_tu_mismatches"], 0)
        area = code.get(0x30B395)
        if area:
            self.assertTrue(area["src"].startswith("Code/GameEngine/Source/Common/AreaPolygon.cpp:"))
            self.assertIn("@" + v["sha"][:7], area["cmt"])

    # ---- P1-8 ----------------------------------------------------------
    def test_fieldparse_duplicates_and_unnamed(self):
        tables = [r for r in self.rows if r["kind"] == "table"]
        self.assertEqual(len(tables), len(self.sym["typed_tables"]))
        names = [r["name"] for r in tables if r["name"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("g_fieldParse_WindowTransitionTransition", names)
        self.assertIn("g_fieldParse_WindowTransitionTransition_5", names)
        unnamed = [r for r in tables if not r["name"]]
        self.assertEqual(len(unnamed), self.manifest["stats"]["typed_tables_unnamed"])
        for r in unnamed:
            self.assertIn("table=unnamed", r["cmt"])

    # ---- generated scripts -------------------------------------------------
    def test_generated_scripts_compile(self):
        for n in ("bfme2_import_ida.py", "bfme2_export_findings_ida.py", "bfme2_import_ghidra.py"):
            py_compile.compile(os.path.join(self.a, n), cfile=os.path.join(self.tmp, n + "c"), doraise=True)
            with open(os.path.join(self.a, n), encoding="utf-8") as f:
                text = f.read()
            self.assertIn(self.sym["retail_sha256"], text)
            self.assertNotIn("@@KIT_META@@", text)

    def test_ghidra_symbols_format(self):
        with open(os.path.join(self.a, "bfme2_ghidra_symbols.txt"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), self.manifest["stats"]["ghidra_symbols"])
        for line in lines[:5000]:
            self.assertRegex(line, r"^\S+ [0-9A-F]{8} [fl]$")

    def test_exporter_self_check_on_generated_file(self):
        mod = _load_plain(os.path.join(self.a, "bfme2_export_findings_ida.py"), "gen_exporter")
        self.assertTrue(mod.self_check())


def _load_plain(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ===========================================================================
# Exporter static guarantees
# ===========================================================================
class ExporterStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = os.path.join(HERE, "kit", "bfme2_export_findings_ida.py")
        cls.mod = _load_plain(cls.path, "exporter_template")
        with open(cls.path, encoding="utf-8") as f:
            cls.src = f.read()

    def test_self_check_passes(self):
        self.assertTrue(self.mod.self_check())

    def test_self_check_rejects_byte_apis(self):
        for snippet in ("x = ida_bytes.get_bytes(1, 4)\n", "import ida_hexrays\n", "import ida_ua\n",
                        "def f():\n    return ida_lines.generate_disasm_line(1, 0)\n",
                        "def g():\n    return [ida_bytes.get_byte(i) for i in range(4)]\n"):
            with self.assertRaises(RuntimeError, msg=snippet):
                self.mod.self_check(self.src + "\n" + snippet)

    def test_scrubber(self):
        text = "\n".join([
            "keeps this plain note",
            "call this after init",
            "add more checks here",
            "00 11 22 33 44 55 66 77 88 99",
            "mov eax, dword ptr [ecx+4]",
            "0070B395  push ebp",
            ".text:0070B395 sub esp, 8",
            "v3 = a1 + 4;",
            "struct Foo { int a; };",
        ])
        kept, dropped = self.mod.scrub(text)
        self.assertEqual(kept.split("\n"), ["keeps this plain note", "call this after init",
                                            "add more checks here", "struct Foo { int a; };"])
        self.assertEqual(sum(dropped.values()), 5)
        self.assertEqual(dropped["hexdump"], 1)

    def test_importer_live_fetch_is_data_only(self):
        with open(os.path.join(HERE, "kit", "bfme2_import_ida.py"), encoding="utf-8") as f:
            src = f.read()
        for bad in ("exec(", "eval(", "importlib", "pickle", "marshal"):
            self.assertNotIn(bad, src)
        self.assertIn('FETCH_FILES = ("bfme2_symbols.tsv", "bfme2_objects.tsv")', src)
        self.assertIn("LIVE_FETCH = False", src)

    def test_importer_columns_match_generator(self):
        mod = _FakeIda().load(os.path.join(HERE, "kit", "bfme2_import_ida.py"), "importer_cols")
        self.assertEqual(tuple(mod.SYMBOL_COLUMNS), X.SYMBOL_COLUMNS)
        self.assertEqual(tuple(mod.OBJECT_COLUMNS), X.OBJECT_COLUMNS)


# ===========================================================================
# Fake IDA
# ===========================================================================
class _Func(object):
    def __init__(self, start, end, flags=0):
        self.start_ea, self.end_ea, self.flags, self.color = start, end, flags, 0xFFFFFFFF


class _Cursor(object):
    def __init__(self, ea=None, path=None):
        self.ea, self.path = ea, path

    def valid(self):
        return self.ea is not None or self.path is not None


class _Vec(list):
    def push_back(self, x):
        self.append(x)


class _DirTree(object):
    def __init__(self, db):
        self.db = db

    @staticmethod
    def errstr(rc):
        return "err%d" % rc

    def find_entry(self, de):
        return _Cursor(ea=de.ea) if de.ea in self.db.funcs else _Cursor()

    def get_parent_cursor(self, cur):
        return _Cursor(path=self.db.entry_dir.get(cur.ea, "/"))

    def get_abspath(self, cur):
        if cur.path is not None:
            return cur.path
        d = self.db.entry_dir.get(cur.ea, "/")
        return (d.rstrip("/") + "/" + self.db.name_of(cur.ea))

    def mkdir(self, path):
        if path in self.db.dirs:
            return 1
        if self.db.max_dirs is not None and len(self.db.dirs) >= self.db.max_dirs:
            return 9
        parent = path.rsplit("/", 1)[0] or "/"
        if parent not in self.db.dirs:
            return 5
        self.db.dirs.add(path)
        return 0

    def bulk_move(self, vec, dest, rank, moved, errs):
        if dest not in self.db.dirs:
            self.db.dirs.add(dest)
        for cur in vec:
            self.db.entry_dir[cur.ea] = dest
        return 0

    def rename(self, src, dst):
        return 5

    def isfile(self, path):
        return False


class _DB(object):
    def __init__(self):
        self.names, self.funcs, self.cmts, self.fcmts, self.extra = {}, {}, {}, {}, {}
        self.dirs, self.entry_dir, self.blobs = {"/"}, {}, {}
        self.types, self.userti, self.protos, self.settype = {}, set(), {}, {}
        self.dwords, self.offsets, self.dword_values = set(), set(), {}
        self.sha = bytes.fromhex(RETAIL)
        self.batch = 1
        self.max_dirs = None
        self.seg = (BASE + 0x1000, BASE + 0x3000)
        self.ask_yn_answer = 0
        self.ask_str_answer = "tester"
        self.screen = BASE + 0x1000
        self.jumped = None
        self.idb = None

    def name_of(self, ea):
        if ea in self.names:
            return self.names[ea]
        return "sub_%X" % ea if ea in self.funcs else ""

    def func_at(self, ea):
        if ea in self.funcs:
            return self.funcs[ea]
        for f in self.funcs.values():
            if f.start_ea <= ea < f.end_ea:
                return f
        return None

    def add_func(self, ea, end=None, flags=0):
        self.funcs[ea] = _Func(ea, end if end else ea + 1, flags)
        self.entry_dir.setdefault(ea, "/")

    def snapshot(self):
        return json.dumps({
            "names": sorted(self.names.items()), "funcs": sorted((k, f.end_ea, f.color) for k, f in self.funcs.items()),
            "cmts": sorted((str(k), v) for k, v in self.cmts.items()),
            "fcmts": sorted((str(k), v) for k, v in self.fcmts.items()),
            "extra": sorted((str(k), v) for k, v in self.extra.items()),
            "dirs": sorted(self.dirs), "entry_dir": sorted(self.entry_dir.items()),
            "types": sorted(self.types.items()), "settype": sorted(self.settype.items()),
        }, sort_keys=True)


class _FakeIda(object):
    """Installs fake ida_* modules backed by a _DB into sys.modules."""

    NAMES = ("ida_auto", "ida_bytes", "ida_funcs", "ida_kernwin", "ida_lines", "ida_nalt", "ida_name",
             "ida_netnode", "ida_offset", "ida_segment", "ida_typeinf", "idautils", "idc", "ida_dirtree",
             "ida_undo")

    def __init__(self, db=None):
        self.db = db or _DB()
        self.mods = self._build()

    def _build(self):
        db = self.db
        M = {n: types.ModuleType(n) for n in self.NAMES}
        FF_NAME, FF_LABL = 0x4000, 0x8000

        M["ida_auto"].auto_wait = lambda: True
        b = M["ida_bytes"]
        b.FF_NAME, b.FF_LABL = FF_NAME, FF_LABL
        b.get_full_flags = lambda ea: FF_NAME if ea in db.names else (FF_LABL if ea in db.funcs else 0)
        b.has_user_name = lambda F: (F & (FF_NAME | FF_LABL)) == FF_NAME
        b.get_cmt = lambda ea, rep: db.cmts.get((ea, bool(rep)))

        def set_cmt(ea, text, rep):
            if text:
                db.cmts[(ea, bool(rep))] = text
            else:
                db.cmts.pop((ea, bool(rep)), None)
            return True
        b.set_cmt = set_cmt

        def create_dword(ea, length, force=False):
            db.dwords.add(ea)
            return True
        b.create_dword = create_dword
        b.get_item_head = lambda ea: ea
        b.del_items = lambda ea, flags=0, n=1: True
        b.get_dword = lambda ea: db.dword_values.get(ea, 0)

        f = M["ida_funcs"]
        f.FUNC_LIB = 4
        f.get_func = db.func_at

        def add_func(ea, end=None):
            if ea in db.funcs:
                return False
            db.add_func(ea, end)
            return True
        f.add_func = add_func
        f.get_func_cmt = lambda fn, rep: db.fcmts.get((fn.start_ea, bool(rep)))

        def set_func_cmt(fn, text, rep):
            if text:
                db.fcmts[(fn.start_ea, bool(rep))] = text
            else:
                db.fcmts.pop((fn.start_ea, bool(rep)), None)
            return True
        f.set_func_cmt = set_func_cmt
        f.update_func = lambda fn: True
        f.get_func_name = db.name_of

        k = M["ida_kernwin"]
        k.cvar = _BatchVar(db)
        k.ASKBTN_YES, k.ASKBTN_NO = 1, 0
        k.ask_yn = lambda default, text: db.ask_yn_answer
        k.ask_str = lambda default, hist, prompt: db.ask_str_answer
        k.ask_file = lambda *a: None
        k.show_wait_box = k.hide_wait_box = k.replace_wait_box = lambda *a: None
        k.user_cancelled = lambda: False
        k.get_kernel_version = lambda: "9.3"
        k.jumpto = lambda ea: setattr(db, "jumped", ea) or True
        k.get_screen_ea = lambda: db.screen
        k.action_handler_t = type("action_handler_t", (object,), {"__init__": lambda self: None})
        k.action_desc_t = lambda *a: a
        k.register_action = lambda desc: True
        k.unregister_action = lambda aid: True
        k.attach_action_to_menu = lambda *a: True
        k.create_menu = lambda *a: True
        k.AST_ENABLE_ALWAYS, k.SETMENU_APP = 1, 1

        class Choose(object):
            CHCOL_DEC, CHCOL_HEX, CHCOL_PLAIN, NOTHING_CHANGED = 0x30000, 0x20000, 0, 0

            def __init__(self, title, cols, flags=0):
                self.title, self.cols = title, cols

            def Show(self):
                return 0
        k.Choose = Choose

        ln = M["ida_lines"]
        ln.E_PREV, ln.E_NEXT = 1000, 2000
        ln.get_extra_cmt = lambda ea, idx: db.extra.get((ea, idx))

        def update_extra_cmt(ea, idx, text):
            db.extra[(ea, idx)] = text
            return True
        ln.update_extra_cmt = update_extra_cmt
        ln.del_extra_cmt = lambda ea, idx: db.extra.pop((ea, idx), None) is not None

        n = M["ida_nalt"]
        n.retrieve_input_file_sha256 = lambda: db.sha
        n.get_imagebase = lambda: BASE
        n.is_userti = lambda ea: ea in db.userti

        nm = M["ida_name"]
        nm.SN_NOWARN, nm.SN_NOCHECK = 0x100, 0x0

        def set_name(ea, name, flags=0):
            if not name:
                db.names.pop(ea, None)
                return True
            for other, existing in db.names.items():
                if existing == name and other != ea:
                    return False
            db.names[ea] = name
            return True
        nm.set_name = set_name
        nm.get_name = db.name_of
        nm.demangle_name = lambda name, mask: None

        class NetNode(object):
            def __init__(self, name, namelen=0, create=False):
                self.name = name

            def getblob(self, start, tag):
                return db.blobs.get((self.name, tag))

            def setblob(self, buf, start, tag):
                db.blobs[(self.name, tag)] = bytes(buf)
                return True

            def delblob(self, start, tag):
                return db.blobs.pop((self.name, tag), None) is not None
        M["ida_netnode"].netnode = NetNode

        M["ida_offset"].op_plain_offset = lambda ea, n, base: db.offsets.add(ea) or True
        seg = M["ida_segment"]
        seg.SEG_CODE = 2
        seg.getseg = lambda ea: types.SimpleNamespace(type=2) if db.seg[0] <= ea < db.seg[1] else None

        ti = M["ida_typeinf"]
        ti.PRTYPE_1LINE, ti.PRTYPE_SEMI, ti.PDF_DEF_FWD, ti.PDF_DEF_BASE = 0, 8, 1, 2

        class tinfo_t(object):
            def get_named_type(self, til, name):
                return name in db.types
        ti.tinfo_t = tinfo_t
        ti.get_ordinal_limit = lambda til=None: len(db.types) + 1
        ti.get_numbered_type_name = lambda til, o: sorted(db.types)[o - 1] if 0 < o <= len(db.types) else None
        ti.print_type = lambda ea, flags: db.protos.get(ea, "")

        c = M["idc"]
        c.PT_SILENT = 1

        def parse_decls(decl, flags=0):
            m = re.match(r"\s*struct\s+(\w+)", decl)
            if not m:
                return 1
            db.types[m.group(1)] = decl
            return 0
        c.parse_decls = parse_decls
        c.print_decls = lambda ords, flags: db.types[sorted(db.types)[int(ords) - 1]] + ("/*fwd*/" if flags else "")

        def SetType(ea, t):
            db.settype[ea] = t
            db.userti.add(ea)
            return True
        c.SetType = SetType
        c.get_idb_path = lambda: db.idb

        M["idautils"].Names = lambda: sorted(db.names.items())
        M["idautils"].Functions = lambda: sorted(db.funcs)

        d = M["ida_dirtree"]
        d.DIRTREE_FUNCS = 1
        d.DTE_OK, d.DTE_ALREADY_EXISTS, d.DTE_MAX_DIR = 0, 1, 9
        d.direntry_t = lambda ea, isdir: types.SimpleNamespace(ea=ea)
        d.dirtree_t = _DirTree
        d.dirtree_cursor_vec_t = _Vec
        d.dirtree_bulk_results_t = _Vec
        tree = _DirTree(db)
        d.get_std_dirtree = lambda which: tree
        M["ida_undo"].create_undo_point = lambda a, b: True
        return M

    def load(self, path, name):
        saved = {n: sys.modules.get(n) for n in self.NAMES}
        sys.modules.update(self.mods)
        try:
            return _load_plain(path, name)
        finally:
            for n, m in saved.items():
                if m is None:
                    sys.modules.pop(n, None)
                else:
                    sys.modules[n] = m


class _BatchVar(object):
    def __init__(self, db):
        self._db = db

    @property
    def batch(self):
        return self._db.batch


# ===========================================================================
# Synthetic kit + fake IDA runs
# ===========================================================================
def synthetic_inputs(variant=0):
    objects = [
        {"object_id": "O00001000", "link_index": "1", "path": "Code/A/Alpha.cpp", "tu": "src/Code/A/Alpha.cpp",
         "path_evidence": "F", "library": "", "confidence": "high", "text_ranges": "0x00001000-0x00001040",
         "rdata_ranges": "0x00002000-0x00002010", "data_ranges": "", "bss_ranges": "", "textx_ranges": "",
         "xcu_slots": "", "extent_is_hypothesis": True, "left_edge": "L", "right_edge": "R",
         "contradictions": "", "vetoes": "", "owned_functions": 3, "owned_bytes": 64, "text_rows": "3"},
        {"object_id": "O00001040", "link_index": "0", "path": "Code/B/Beta.cpp", "tu": "src/Code/B/Beta.cpp",
         "path_evidence": "Z", "library": "", "confidence": "low", "text_ranges": "0x00001040-0x00001080",
         "rdata_ranges": "", "data_ranges": "", "bss_ranges": "", "textx_ranges": "", "xcu_slots": "",
         "extent_is_hypothesis": True, "left_edge": "", "right_edge": "", "contradictions": "c1",
         "vetoes": "", "owned_functions": 2, "owned_bytes": 64, "text_rows": "2"},
        {"object_id": "O00001080", "link_index": "2", "path": "import/kernel32.dll!GetACP", "tu": None,
         "path_evidence": "L", "library": "", "confidence": "low", "text_ranges": "0x00001080-0x00001086",
         "rdata_ranges": "", "data_ranges": "", "bss_ranges": "", "textx_ranges": "", "xcu_slots": "",
         "extent_is_hypothesis": True, "left_edge": "", "right_edge": "", "contradictions": "",
         "vetoes": "", "owned_functions": 0, "owned_bytes": 0, "text_rows": "1"},
    ]

    def row(rva, size, role, name, ev, obj, raw=None, aka=None):
        return {"rva": "0x%08X" % rva, "size": size, "section": ".text", "role": role, "name": name,
                "name_evidence": ev, "confidence": "high", "object": obj, "object_id": raw or obj,
                "accepted_names": aka or ([name] if name else [])}

    beta = "?beta2@@YAXXZ" if variant else "?beta@@YAXXZ"
    rows = [
        row(0x1000, 0x10, "owned", "?alpha@@YAXXZ", "N:ledger", "O00001000"),
        row(0x1010, 0x10, "owned", "?delta@@YAXXZ" if variant else "?Rva00001010Thing@@YAXXZ",
            "N:ledger" if variant else "?:placeholder", "O00001000", raw="unknown"),
        row(0x1020, 0x20, "owned", "?gamma@Rva00001020Holder@@QAEXXZ", "N:ledger", "O00001000"),
        row(0x1040, 0x20, "owned", beta, "N:ledger", "O00001040"),
        row(0x1060, 0x20, "comdat", "?userfn@@YAXXZ", "N:ledger", "O00001040"),
        row(0x1080, 6, "import_thunk", "_GetACP@0", "N:ledger", "O00001080"),
        row(0x1086, 2, "padding", "", "", ""),
    ]
    m = {"snapshot": SNAP, "rows": rows, "objects": objects}
    s = {
        "map_snapshot": SNAP, "retail_sha256": RETAIL,
        "vtables": {
            "??_7Alpha@@6B@": [{"rva": "0x00002000", "slots": "2", "confidence": "high", "evidence": "X:vptr",
                                "owner_class": "Alpha", "owner_ctor_rvas": "0x00001000"}],
            "??_7Rva00002000@@6B@": [{"rva": "0x00002000", "slots": "2", "confidence": "high", "evidence": "X"}],
        },
        "symbols": {
            "?TheAlpha@@3HA": {"candidates": [{"rva": "0x00002100", "kind": "named-data", "evidence_class": "X",
                                               "proven": True, "why": "refs", "size": 4}]},
            "?TheHint@@3HA": {"candidates": [{"rva": "0x00002104", "kind": "named-data", "evidence_class": "H",
                                              "proven": False, "why": "old data ledger name", "size": 4}]},
            "?g_00002000@@3PAXA": {"candidates": [{"rva": "0x00002000", "kind": "named-data", "evidence_class": "H",
                                                   "proven": False, "why": "old", "size": 4}]},
        },
        "data_items": [
            {"rva": "0x00002100", "size": "4", "section": ".data", "owner_object": "code:0x00001004"},
            {"rva": "0x00002200", "size": "32", "section": ".rdata", "owner_object": ""},
        ],
        "typed_tables": {
            "0x00002200": [{"name": "Foo", "name_evidence": "N", "build_field_parse": "0x00001000"}],
            "0x00002240": [{"name": "Foo", "name_evidence": "N", "build_field_parse": "0x00001000"}],
            "0x00002280": [{"name": "", "name_evidence": "", "build_field_parse": ""}],
        },
    }
    v = {"sha": "1" * 40, "tus": {
        "src/Code/A/Alpha.cpp": {"proven": ["0x1000"], "rows": {
            "0x1000": ["MATCH", 100], "0x1010": ["MISSING", 0], "0x1020": ["PARTIAL", 60]}},
        "src/Code/B/Beta.cpp": {"proven": [], "rows": {"0x1040": ["MISSING", 0], "0x1060": ["MATCH", 100]}},
    }}
    src = {0x1000: ("src/Code/A/Alpha.cpp", 10), 0x1010: ("src/Code/A/Alpha.cpp", 20),
           0x1020: ("src/Code/A/Alpha.cpp", 30), 0x1040: ("src/Code/B/Beta.cpp", 5),
           0x1060: ("src/Code/B/Beta.cpp", 9)}
    return m, s, v, src


def write_synthetic_kit(out, variant=0):
    m, s, v, src = synthetic_inputs(variant)
    ctx = {"main_sha": "2" * 40, "main_committed_utc": "2026-01-01T00:00:00Z", "verdict_ancestry": None}
    kit, rows, groups, objects = X.assemble(m, s, v, src, ctx)
    os.makedirs(out, exist_ok=True)
    X.write_tsv(os.path.join(out, "bfme2_symbols.tsv"), X.SYMBOL_COLUMNS, rows)
    X.write_tsv(os.path.join(out, "bfme2_objects.tsv"), X.OBJECT_COLUMNS, objects)
    meta = {"kit_version": "2", "map_snapshot": SNAP, "verdict_sha": v["sha"], "retail_sha256": RETAIL,
            "main_sha": ctx["main_sha"], "repo_url": X.REPO_URL, "image_base": BASE,
            "tsv_sha256": {n: X.sha256_file(os.path.join(out, n)) for n in ("bfme2_symbols.tsv", "bfme2_objects.tsv")}}
    for n in ("bfme2_import_ida.py", "bfme2_export_findings_ida.py"):
        X.write_text(os.path.join(out, n), X.render_template(n, meta))
    return rows, objects


class SyntheticGeneratorTests(unittest.TestCase):
    def test_priorities_on_synthetic_ledger(self):
        m, s, v, src = synthetic_inputs()
        kit, rows, groups, objects = X.assemble(m, s, v, src, {"main_sha": "2" * 40})
        at = {}
        for r in rows:
            at.setdefault(r["rva"], []).append(r)
        vt = at["0x00002000"]
        applied = [r for r in vt if r["apply"] == "1"]
        self.assertEqual([r["name"] for r in applied], ["??_7Alpha@@6B@"])
        self.assertTrue(all(r["apply"] == "0" for r in vt if r["kind"] == "hint"))
        self.assertEqual(vt[0]["fmt"], "2")
        alpha_data = at["0x00002100"][0]
        self.assertEqual((alpha_data["object"], alpha_data["owner"]), ("O00001000", "via-code"))
        self.assertEqual(at["0x00002104"][0]["apply"], "0")
        self.assertEqual([r["name"] for r in rows if r["kind"] == "table"],
                         ["g_fieldParse_Foo", "g_fieldParse_Foo_2", ""])
        self.assertEqual(at["0x00002200"][0]["fmt"], "2")
        code = at["0x00001010"][0]
        self.assertEqual((code["object"], code["raw_object"], code["apply"]), ("O00001000", "unknown", "0"))
        self.assertIn("ver=PARTIAL 60%", at["0x00001020"][0]["cmt"])
        self.assertIn("ver=MATCH*", at["0x00001000"][0]["cmt"])
        self.assertEqual([o["object"] for o in objects], ["O00001000", "O00001040", "O00001080"])
        self.assertEqual(objects[1]["link_inversion"], "1")
        self.assertEqual(objects[2]["folder"], "/BFME2/imports/kernel32.dll")
        self.assertEqual(objects[0]["PROVEN"], "1")


class FakeIdaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bfme2_fake_ida_")
        self.kit = os.path.join(self.tmp, "kit")
        write_synthetic_kit(self.kit)
        db = _DB()
        db.idb = os.path.join(self.tmp, "game.i64")
        # pre-existing IDB state
        db.add_func(BASE + 0x1000, BASE + 0x1010)
        db.add_func(BASE + 0x1040, BASE + 0x1050)
        db.add_func(BASE + 0x1060, BASE + 0x1080)
        db.add_func(BASE + 0x1080, BASE + 0x1086, flags=4)
        db.names[BASE + 0x1060] = "my_userfn"
        db.names[BASE + 0x1080] = "GetACP_flirt"
        db.names[BASE + 0x2500] = "pre_kit_global"
        db.fcmts[(BASE + 0x1000, False)] = "my note"
        db.fcmts[(BASE + 0x1040, True)] = "[BFME2] obj=old v1 line\nkeep me"
        db.extra[(BASE + 0x1000, 1000)] = "user anterior"
        db.dirs.add("/mine")
        db.entry_dir[BASE + 0x1060] = "/mine"
        db.funcs[BASE + 0x1040].color = 0x123456
        db.dword_values[BASE + 0x2240] = 0
        self.fake = _FakeIda(db)
        self.db = db

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def importer(self, tag="imp"):
        return self.fake.load(os.path.join(self.kit, "bfme2_import_ida.py"), "bfme2_import_%s" % tag)

    def exporter(self, tag="exp"):
        return self.fake.load(os.path.join(self.kit, "bfme2_export_findings_ida.py"), "bfme2_export_%s" % tag)

    def run_import(self, tag="imp"):
        mod = self.importer(tag)
        sys.modules.update(self.fake.mods)
        try:
            with redirect_stdout(io.StringIO()):
                return mod.main()
        finally:
            for n in _FakeIda.NAMES:
                sys.modules.pop(n, None)

    def state(self):
        import zlib
        return json.loads(zlib.decompress(self.db.blobs[("$ bfme2.kit", "k")]).decode("utf-8"))

    def export(self, tag="exp"):
        mod = self.exporter(tag)
        sys.modules.update(self.fake.mods)
        try:
            return mod.build_document(mod.load_state(), BASE), mod
        finally:
            for n in _FakeIda.NAMES:
                sys.modules.pop(n, None)

    # ------------------------------------------------------------------
    def test_refuses_wrong_or_missing_hash_in_batch(self):
        self.db.sha = bytes(32)
        self.assertIsNone(self.run_import("bad"))
        self.assertNotIn(BASE + 0x1000, self.db.names)
        self.db.sha = b""
        self.assertIsNone(self.run_import("empty"))
        self.assertEqual(self.db.blobs, {})

    def test_first_import(self):
        counts = self.run_import()
        db = self.db
        self.assertEqual(db.names[BASE + 0x1000], "?alpha@@YAXXZ")
        self.assertNotIn(BASE + 0x1010, db.names)  # placeholder: comment only
        self.assertEqual(db.names[BASE + 0x1020], "?gamma@Rva00001020Holder@@QAEXXZ")  # partial
        self.assertEqual(db.names[BASE + 0x1060], "my_userfn")
        self.assertEqual(db.names[BASE + 0x1080], "GetACP_flirt")
        self.assertEqual(db.names[BASE + 0x2000], "??_7Alpha@@6B@")
        self.assertEqual(db.names[BASE + 0x2100], "?TheAlpha@@3HA")
        self.assertNotIn(BASE + 0x2104, db.names)
        self.assertEqual(db.names[BASE + 0x2240], "g_fieldParse_Foo_2")
        self.assertIn(BASE + 0x1010, db.funcs)
        self.assertEqual(db.funcs[BASE + 0x1010].end_ea, BASE + 0x1020)
        self.assertEqual(counts["bounds_end_mismatch"], 1)
        cmt = db.fcmts[(BASE + 0x1000, False)].split("\n")
        self.assertEqual(cmt[0], "my note")
        self.assertTrue(cmt[1].startswith("[BFME2] code obj=O00001000 #0"))
        self.assertNotIn((BASE + 0x1000, True), db.fcmts)
        self.assertEqual(db.fcmts[(BASE + 0x1040, True)], "keep me")
        folder = "/BFME2/text/0000-0099/0000 O00001000 Alpha.cpp"
        self.assertEqual(db.entry_dir[BASE + 0x1000], folder)
        self.assertEqual(db.entry_dir[BASE + 0x1020], folder)
        self.assertEqual(db.entry_dir[BASE + 0x1060], "/mine")
        self.assertEqual(db.entry_dir[BASE + 0x1080], "/BFME2/imports/kernel32.dll")
        anterior = [db.extra[(BASE + 0x1000, 1000 + i)] for i in range(6) if (BASE + 0x1000, 1000 + i) in db.extra]
        self.assertEqual(anterior[0], "user anterior")
        self.assertTrue(anterior[1].startswith(u"; ┌─[BFME2] OBJ 0/3  O00001000"))
        self.assertTrue(any(v.startswith(u"; └─[BFME2] end O00001000") for v in db.extra.values()))
        self.assertEqual(db.funcs[BASE + 0x1000].color, 0x96E696)
        self.assertEqual(db.funcs[BASE + 0x1020].color, 0x82D7FF)
        self.assertEqual(db.funcs[BASE + 0x1040].color, 0x123456)
        self.assertEqual({BASE + 0x2000, BASE + 0x2004} <= db.dwords, True)
        self.assertIn("[BFME2] +0x04 slot 1", db.cmts[(BASE + 0x2004, False)])
        self.assertEqual(db.settype[BASE + 0x2200], "FieldParse bfme2_table[2];")
        self.assertEqual(db.settype[BASE + 0x2240], "FieldParse bfme2_table[1];")
        self.assertIn("FieldParse", db.types)
        st = self.state()
        self.assertEqual(st["ea"]["0x00001060"].get("u"), "my_userfn")
        self.assertEqual(st["pre_user"], {"0x00002500": "pre_kit_global"})
        self.assertIn("FieldParse", st["types"])

    def test_rerun_is_idempotent(self):
        self.run_import("one")
        snap = self.db.snapshot()
        blob = dict(self.db.blobs)
        counts = self.run_import("two")
        self.assertEqual(self.db.snapshot(), snap)
        self.assertNotIn("names_applied", counts)
        self.assertNotIn("comments_written", counts)
        self.assertNotIn("banners_written", counts)
        st = self.state()
        self.assertEqual(st["meta"]["runs"], 2)
        del st["meta"]["runs"]
        import zlib
        old = json.loads(zlib.decompress(blob[("$ bfme2.kit", "k")]).decode("utf-8"))
        del old["meta"]["runs"]
        self.assertEqual(st, old)

    def test_netnode_upgrade_and_user_preservation(self):
        self.run_import("one")
        db = self.db
        db.names[BASE + 0x1000] = "?alphaReal@@YAXXZ"           # user rename after import
        db.entry_dir[BASE + 0x1040] = "/BFME2/text/0000-0099/0000 O00001000 Alpha.cpp"  # user drag
        split = "/BFME2/text/0000-0099/0001a Beta2"
        db.dirs.add(split)
        db.entry_dir[BASE + 0x1020] = split                       # user split
        db.funcs[BASE + 0x1000].color = 0x00FF00                  # user colour
        write_synthetic_kit(self.kit, variant=1)                   # new ledger: beta -> beta2, 0x1010 real
        counts = self.run_import("two")
        self.assertEqual(db.names[BASE + 0x1040], "?beta2@@YAXXZ")
        self.assertEqual(db.names[BASE + 0x1010], "?delta@@YAXXZ")
        self.assertEqual(db.names[BASE + 0x1000], "?alphaReal@@YAXXZ")
        self.assertEqual(counts["names_upgraded"], 1)
        self.assertGreaterEqual(counts["names_user_kept"], 2)
        self.assertEqual(db.entry_dir[BASE + 0x1040], "/BFME2/text/0000-0099/0000 O00001000 Alpha.cpp")
        self.assertEqual(db.entry_dir[BASE + 0x1020], split)
        self.assertEqual(db.entry_dir[BASE + 0x1060], "/mine")
        self.assertEqual(db.funcs[BASE + 0x1000].color, 0x00FF00)

    def test_findings_export(self):
        self.run_import("one")
        db = self.db
        db.names[BASE + 0x1000] = "?alphaReal@@YAXXZ"
        db.names[BASE + 0x2600] = "newGlobal"
        db.entry_dir[BASE + 0x1040] = "/BFME2/text/0000-0099/0000 O00001000 Alpha.cpp"
        split = "/BFME2/text/0000-0099/0001a Beta2"
        db.dirs.add(split)
        db.entry_dir[BASE + 0x1020] = split
        db.funcs[BASE + 0x1000].end_ea = BASE + 0x1008
        db.types["MyThing"] = "struct MyThing { int a; };\nmov eax, dword ptr [ecx]"
        db.userti.add(BASE + 0x1000)
        db.protos[BASE + 0x1000] = "void __cdecl alphaReal();"
        db.extra[(BASE + 0x1040, 1000)] = "; [BFME2-MARK] obj_start int3 pad"
        st = self.state()
        st["marks"] = [{"rva": "0x00001040", "kind": "obj_start", "note": "int3 pad"},
                       {"rva": "0x00001060", "kind": "obj_end", "note": "deleted later"}]
        import zlib
        db.blobs[("$ bfme2.kit", "k")] = zlib.compress(json.dumps(st).encode("utf-8"))
        doc, mod = self.export("one")
        doc2, _ = self.export("two")
        self.assertEqual(mod.dumps(doc), mod.dumps(doc2))
        self.assertEqual(doc["schema"], "bfme2-findings/1")
        self.assertEqual(doc["retail_sha256"], RETAIL)
        ren = {r["rva"]: r for r in doc["renames"]}
        self.assertEqual(ren["0x00001000"]["old"], "?alpha@@YAXXZ")
        self.assertEqual(ren["0x00001000"]["new"], "?alphaReal@@YAXXZ")
        self.assertFalse(ren["0x00001000"]["pre_kit"])
        self.assertTrue(ren["0x00001060"]["pre_kit"])
        self.assertEqual(ren["0x00002600"]["new"], "newGlobal")
        self.assertNotIn("0x00002500", ren)       # pre-kit, unchanged
        self.assertNotIn("0x00001080", ren)       # FLIRT
        self.assertNotIn("0x00002000", ren)       # kit-applied
        self.assertEqual(doc["moves"], [{"rva": "0x00001040", "from": "O00001040", "to": "O00001000",
                                         "to_folder": "0000-0099/0000 O00001000 Alpha.cpp"}])
        self.assertEqual(doc["splits"], [{"folder": "0000-0099/0001a Beta2", "rvas": ["0x00001020"]}])
        kinds = [(b["rva"], b["kind"]) for b in doc["boundaries"]]
        self.assertEqual(kinds, [("0x00001000", "func_bounds"), ("0x00001040", "obj_start")])
        self.assertEqual([t["name"] for t in doc["types"]], ["MyThing"])
        self.assertNotIn("mov eax", doc["types"][0]["decl"])
        self.assertEqual(doc["scrubbed"], {"types": 1})
        self.assertEqual(doc["prototypes"], [{"rva": "0x00001000", "decl": "void __cdecl alphaReal();"}])
        self.assertEqual(doc["notes"], [])
        text = mod.dumps(doc)
        self.assertNotIn(self.tmp, text)
        # write path, deterministic name
        sys.modules.update(self.fake.mods)
        try:
            self.db.batch = 1
            with redirect_stdout(io.StringIO()):
                path = mod.run(interactive=False, out_dir=self.tmp, now=0)
        finally:
            for n in _FakeIda.NAMES:
                sys.modules.pop(n, None)
        self.assertEqual(os.path.basename(path), "bfme2_findings_%s_19700101T0000Z.json" % SNAP[:8])

    def test_mkdir_cap_stops_cleanly(self):
        self.db.max_dirs = 2
        counts = self.run_import()
        self.assertEqual(counts.get("folders_mkdir_failed"), 1)
        self.assertEqual(self.db.names[BASE + 0x1000], "?alpha@@YAXXZ")

    def test_banner_rewrite_keeps_marks_and_user_lines(self):
        self.run_import("one")
        ea = BASE + 0x1000
        n = max(i for (e, i) in self.db.extra if e == ea and i < 2000) - 1000 + 1
        self.db.extra[(ea, 1000 + n)] = "; [BFME2-MARK] obj_start mine"
        write_synthetic_kit(self.kit, variant=1)
        self.run_import("two")
        lines = [self.db.extra[(ea, 1000 + i)] for i in range(20) if (ea, 1000 + i) in self.db.extra]
        self.assertEqual(lines[0], "user anterior")
        self.assertIn("; [BFME2-MARK] obj_start mine", lines)
        self.assertEqual(sum(1 for l in lines if l.startswith(u"; ┌─[BFME2]")), 1)

    def test_ui_actions(self):
        self.db.batch = 0
        self.db.ask_yn_answer = 1
        mod = self.importer("ui")
        sys.modules.update(self.fake.mods)
        try:
            with redirect_stdout(io.StringIO()):
                mod.main()
            self.db.screen = BASE + 0x1004
            text = mod.describe(mod.current_rva())
            self.assertIn("O00001000", text)
            self.assertIn("/blob/%s/src/Code/A/Alpha.cpp#L10" % ("1" * 40), text)
            with redirect_stdout(io.StringIO()):
                mod.next_todo()
            self.assertEqual(self.db.jumped, BASE + 0x1010)
            mod.show_objects()
            self.assertEqual(len(mod._UI["chooser"].items), 3)
        finally:
            for n in _FakeIda.NAMES:
                sys.modules.pop(n, None)

    def test_tampered_tsv_is_rejected(self):
        mod = self.importer("tamper")
        path = os.path.join(self.kit, "bfme2_objects.tsv")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace("layout_idx\tobject", "layout_idx\tobj", 1))
        with self.assertRaises(mod.KitError):
            mod.read_tsv(path, mod.OBJECT_COLUMNS, mod.OBJECT_VALIDATORS)
        self.assertIsNone(self.run_import())
        self.assertNotIn(BASE + 0x1000, self.db.names)


if __name__ == "__main__":
    unittest.main()
