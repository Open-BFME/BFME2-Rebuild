"""Tests for the BFME2 IDA/Ghidra kit (tools/ida).

    python3 -B -m unittest discover -s tools/ida

LiveKitTests builds the real kit twice from config/map.json + config/symbols.json,
origin/progress verdicts, the debt inventory and the Zero Hour reference tree, and
checks determinism, the exhaustive (rva, name) union, suspects and the P0/P1
regressions; every live TSV row also goes through the importer's validators.
FakeIdaTests run the generated importer and findings exporter against an in-memory
IDA so the read-only launch, opt-in Apply, span caps, idempotency, upgrades and
the findings noise filter are exercised without IDA.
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


def _row_comment(row, objects_by_id, manifest):
    ev = (objects_by_id.get(row["object"]) or {}).get("ev", "")
    return "\n".join(X.compose_comment(row, ev, manifest["verdict_sha"], bool(manifest["verdict_sha"])))


@unittest.skipUnless(os.path.isfile(os.path.join(REPO, "config", "map.json")), "needs config/map.json")
class LiveKitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="bfme2_kit_test_")
        cls.verdicts = _verdicts_file(cls.tmp)
        cls.a = os.path.join(cls.tmp, "a")
        cls.b = os.path.join(cls.tmp, "b")
        cls.manifest = X.build_kit(REPO, cls.a, cls.verdicts, zip_path=os.path.join(cls.tmp, "a.zip"))
        X._LOOK_CACHE.clear()  # the second build recomputes everything
        X.build_kit(REPO, cls.b, cls.verdicts, zip_path=os.path.join(cls.tmp, "b.zip"))
        cls.rows = read_tsv(os.path.join(cls.a, "bfme2_symbols.tsv"))
        cls.objects = read_tsv(os.path.join(cls.a, "bfme2_objects.tsv"))
        cls.suspects = read_tsv(os.path.join(cls.a, "bfme2_suspects.tsv"))
        cls.obj_by_id = {o["object"]: o for o in cls.objects}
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

    def rows_at(self, rva):
        return self.by_va.get("0x%08X" % (BASE + rva), [])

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
        self.assertEqual(self.manifest["files"]["bfme2_suspects.tsv"]["rows"], len(self.suspects))
        self.assertEqual(self.manifest["retail_sha256"], self.sym["retail_sha256"])
        self.assertEqual(self.manifest["map_snapshot"], self.map["snapshot"])
        self.assertEqual(self.manifest["kit_version"], "2.1")

    def test_sorted_by_va_kind_name(self):
        keys = [(int(r["va"], 16), int(r["kind_rank"]), r["name"]) for r in self.rows]
        self.assertEqual(keys, sorted(keys))

    # ---- item 4: exhaustive (rva, raw name) union ----------------------------
    def test_name_union_is_exhaustive(self):
        union = set()
        for r in self.map["rows"]:
            for n in [r.get("name")] + list(r.get("accepted_names") or []):
                if (n or "").strip():
                    union.add((int(r["rva"], 16), n.strip()))
        for name, p in self.sym["symbols"].items():
            for c in p["candidates"]:
                union.add((int(c["rva"], 16), name))
        for name, entries in self.sym["vtables"].items():
            for e in entries:
                union.add((int(e["rva"], 16), name))
        have = {(int(r["rva"], 16), r["name"]) for r in self.rows if r["name"]}
        missing = sorted(union - have)
        self.assertEqual(missing[:10], [])
        self.assertEqual(len(missing), 0)
        self.assertEqual(self.manifest["stats"]["name_union_pairs"], len(union))
        self.assertEqual(self.manifest["stats"]["name_union_missing"], 0)
        pairs = [(r["rva"], r["name"]) for r in self.rows if r["name"]]
        self.assertEqual(len(pairs), len(set(pairs)), "one row per distinct (rva, name)")
        tables = [r for r in self.rows if r["kind"] == "table"]
        self.assertEqual(len(tables), len(self.sym["typed_tables"]))

    def test_astra_acceptance_examples(self):
        exc = {int(r["rva"], 16) for r in self.rows if r["name"] == "??1exception@@UAE@XZ"}
        self.assertTrue({0x203EBA, 0x629856} <= exc)
        names_43a = {r["name"] for r in self.rows_at(0x43A09D)}
        self.assertIn("?getTeam@Object@@QAEPAVTeam@@XZ", names_43a)
        self.assertIn("?rva0043A09D@Rva0043A09D@@QAEPAXXZ", names_43a)
        prim = [r for r in self.rows_at(0x43A09D) if r["primary"] == "1"]
        self.assertEqual([r["name"] for r in prim], ["?getTeam@Object@@QAEPAVTeam@@XZ"])
        row_b3 = next(r for r in self.map["rows"] if r["rva"] == "0x000B3FD0")
        names_b3 = {r["name"] for r in self.rows_at(0xB3FD0)}
        self.assertTrue(set(row_b3["accepted_names"]) <= names_b3)
        self.assertGreaterEqual(len(names_b3), 146)
        self.assertEqual(sum(r["primary"] == "1" for r in self.rows_at(0xB3FD0)), 1)
        self.assertEqual(sum(r["apply"] == "1" for r in self.rows_at(0xB3FD0)), 1)
        first = next(r for r in self.rows_at(0x1000) if r["primary"] == "1")
        self.assertEqual((first["assignment"], first["object"]), ("provisional", "G00001000"))
        blank = next(r for r in self.rows_at(0x11B4) if r["primary"] == "1")
        self.assertEqual((blank["assignment"], blank["object"], blank["tu_or_path"]), ("unassigned", "", ""))
        for r in self.rows:
            self.assertIn(r["assignment"], X.ASSIGNMENTS)
            if not r["object"]:
                self.assertEqual(r["assignment"], "unassigned", r["rva"])
        self.assertGreater(self.manifest["stats"]["assignment_assigned_in_repo"], 30000)

    def test_via_code_never_fills_object(self):
        import bisect
        items = {int(d["rva"], 16): d for d in self.sym["data_items"] if d["owner_object"].startswith("code:")}
        rows = sorted((int(m["rva"], 16), m) for m in self.map["rows"])
        starts = [a for a, _ in rows]
        checked = 0
        for r in self.rows:
            if r["kind"] == "code":
                continue
            item = items.get(int(r["rva"], 16))
            if item is None:
                continue
            crva = int(item["owner_object"][5:], 16)
            self.assertEqual(r["via_code_rva"], "0x%08X" % crva)
            i = bisect.bisect_right(starts, crva) - 1
            mr = rows[i][1]
            inside = rows[i][0] <= crva < rows[i][0] + max(int(mr["size"] or 0), 1)
            expect = mr["object"] if inside and mr["object"] not in ("", "unknown") else ""
            if expect and expect not in self.obj_by_id:
                continue  # a folded proposal twin resolves to its retained object
            self.assertEqual(r["via_code_object"], expect, r["rva"])
            if r["owner"] in ("via-code", "via-code-unresolved"):
                self.assertEqual(r["object"], "")
            checked += 1
        self.assertGreater(checked, 1000)

    # ---- P0-1 ----------------------------------------------------------
    def test_unproven_candidates_never_applied(self):
        proven = {(int(c["rva"], 16), name) for name, p in self.sym["symbols"].items()
                  for c in p["candidates"] if c.get("proven")}
        for r in self.rows:
            if r["kind"] == "hint":
                self.assertEqual(r["apply"], "0", r["name"])
                self.assertIn("hint=unproven", r["notes"])
            if r["kind"] == "data" and r["apply"] == "1":
                self.assertIn((int(r["rva"], 16), r["name"]), proven)
        self.assertEqual(self.manifest["stats"]["unproven_hint_rows_applied"], 0)

    def test_multi_proven_applies_first_rva_only(self):
        rows = [r for r in self.rows if r["name"] == "??1exception@@UAE@XZ"]
        applied = [r for r in rows if r["apply"] == "1"]
        self.assertLessEqual(len(applied), 1)
        self.assertTrue(any("icf-dup-of=" in r["notes"] for r in rows) or len(rows) == 1)

    # ---- P0-2 ----------------------------------------------------------
    def test_one_primary_and_at_most_one_applied_per_va(self):
        for va, group in self.by_va.items():
            self.assertEqual(sum(r["primary"] == "1" for r in group), 1, va)
            self.assertLessEqual(sum(r["apply"] == "1" for r in group), 1, va)
            if any(r["source"].split(",")[0] == "map" for r in group):
                prim = next(r for r in group if r["primary"] == "1")
                self.assertEqual(prim["source"].split(",")[0], "map", va)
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
        self.assertEqual(len(eas), len(self.by_va))
        self.assertNotIn("set_func_cmt(ea, cmt, 1)", idc)
        self.assertNotIn("set_cmt(ea, cmt, 1)", idc)

    # ---- joins -----------------------------------------------------------
    def test_object_join_uses_row_object(self):
        diff = [r for r in self.map["rows"] if r.get("name") and r.get("object_id")
                and r["object_id"] != r["object"] and r["object"] not in ("", "unknown")][:200]
        self.assertTrue(diff)
        for mr in diff:
            row = next(r for r in self.rows_at(int(mr["rva"], 16))
                       if r["kind"] == "code" and r["source"].startswith("map"))
            self.assertEqual(row["object"], mr["object"])
            self.assertEqual(row["raw_object"], mr["object_id"])
            self.assertIn("raw=" + mr["object_id"], _row_comment(row, self.obj_by_id, self.manifest))

    def test_objects_layout_order_folders_and_twins(self):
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
                self.assertRegex(o["folder"], r"^/BFME2/text/\d{4}-\d{4}/%04d %s " % (
                    int(o["layout_idx"]), re.escape(o["object"])))
        malloc = next(o for o in self.objects if o["path"] == "import/msvcr71.dll!malloc")
        self.assertEqual(malloc["tu"], "import/msvcr71.dll!malloc")
        self.assertEqual(malloc["folder"], "/BFME2/imports/msvcr71.dll")
        for gone in ("link_inversion", "link_delta", "extent_is_hypothesis"):
            self.assertNotIn(gone, X.OBJECT_COLUMNS)
        # populated proposal twins stay as their own claim; empty twins fold into the retained object
        self.assertIn("retained:O00030000", self.obj_by_id)
        self.assertIn("O0002FC80", self.obj_by_id)
        self.assertNotIn("O0035D45A", self.obj_by_id)
        self.assertIn("held:O0035D45A=", self.obj_by_id["retained:O0035D4DB"]["alt_names"])
        self.assertIn("HELD", self.obj_by_id["retained:O0035D4DB"]["flags"])
        owned = {r["object"] for r in self.map["rows"]}
        ids = {o["object_id"] for o in self.map["objects"]}
        for oid in ids - set(self.obj_by_id):
            self.assertNotIn(oid, owned)
        self.assertEqual(len(ids) - len(self.objects), self.manifest["stats"]["twins_folded"])
        self.assertTrue(any(o["lib_from"] for o in self.objects))

    def test_verdict_and_src_join(self):
        self.assertTrue(self.verdicts, "origin/progress verdicts are required (git fetch origin progress)")
        with open(self.verdicts, encoding="utf-8") as f:
            v = json.load(f)
        self.assertEqual(self.manifest["verdict_sha"], v["sha"])
        code = {int(r["rva"], 16): r for r in self.rows if r["kind"] == "code" and r["primary"] == "1"}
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
        # Small drift is expected between a map.json TU promotion and the next progress run.
        self.assertLessEqual(self.manifest["stats"]["verdict_tu_mismatches"], 50)
        area = code[0x30B395]
        self.assertTrue(area["src"].startswith("Code/GameEngine/Source/Common/AreaPolygon.cpp:"))
        self.assertIn("@" + v["sha"][:7], _row_comment(area, self.obj_by_id, self.manifest))

    # ---- items 7-9: ZH pointers, suspects, look ------------------------------
    def test_zh_pointers(self):
        root = os.path.join(REPO, *X.ZH_ROOT.split("/"))
        self.assertTrue(os.path.isdir(root))
        refs = [r for r in self.rows if r["zh_ref"]]
        self.assertGreater(len(refs), 1000)
        for r in refs[::max(1, len(refs) // 400)]:
            m = re.fullmatch(r"zh(!?)=(.+):(\d+)", r["zh_ref"])
            self.assertTrue(m, r["zh_ref"])
            self.assertEqual(r["kind"], "code")
            self.assertNotEqual(r["name_class"], "placeholder")
            with open(os.path.join(root, *m.group(2).split("/")), "rb") as f:
                line = f.read().decode("latin-1").split("\n")[int(m.group(3)) - 1]
            cls, meth = X.zh_key(r["name"])
            self.assertIn("%s::%s" % (cls, meth), re.sub(r"\s+", "", line))
            same = os.path.basename(m.group(2)).lower() == os.path.basename(r["tu_or_path"]).lower()
            self.assertEqual(m.group(1) == "", same, r["zh_ref"])
            self.assertIn("comparison pointer", _row_comment(r, self.obj_by_id, self.manifest))
        self.assertEqual(self.manifest["stats"]["zh_same"] + self.manifest["stats"]["zh_other"], len(refs))

    def test_suspects_and_flags(self):
        st = self.manifest["stats"]
        for f in X.SUSPECT_FLAGS:
            self.assertGreater(st["suspects_" + f], 0, f)
            self.assertEqual(st["suspects_" + f], sum(1 for s in self.suspects if s["flag"] == f), f)
        per = {}
        for s in self.suspects:
            if s["object"]:
                self.assertIn(s["object"], self.obj_by_id)
                per.setdefault(s["object"], {}).setdefault(s["flag"], 0)
                per[s["object"]][s["flag"]] += 1
        for o in self.objects:
            c = per.get(o["object"], {})
            expect = ",".join(f if c[f] == 1 else "%s:%d" % (f, c[f]) for f in X.SUSPECT_FLAGS if c.get(f))
            self.assertEqual(o["flags"], expect, o["object"])
        vote = self.obj_by_id["O000EFB68"]
        self.assertIn("ZHVOTE", vote["flags"])
        self.assertTrue(vote["zh_vote"].startswith("W3DVolumetricShadow.cpp "))
        self.assertIn("CL!=", self.obj_by_id["O000CFF4C"]["flags"])
        xcu = [s for s in self.suspects if s["flag"] == "XCU?"]
        self.assertTrue(all(".CRT$XC" in s["detail"] and s["object"] == "" for s in xcu))
        held = [s for s in self.suspects if s["flag"] == "HELD" and s["object"] == "retained:O00030000"]
        self.assertTrue(held and "memorypool_allocator.cpp" in held[0]["detail"])

    def test_look_only_on_dirty_match(self):
        labels = set(X.LOOK_ORDER)
        dirty = [r for r in self.rows if r["look"]]
        self.assertGreater(len(dirty), 100)
        for r in dirty:
            self.assertEqual(r["verdict"], "MATCH", r["rva"])
            for part in r["look"].split(","):
                k, _, n = part.partition(":")
                self.assertIn(k, labels)
                self.assertGreater(int(n), 0)
        self.assertEqual(self.manifest["stats"]["look_dirty_match"], sum(1 for r in dirty if r["primary"] == "1"))
        self.assertEqual(sum(int(o["match_dirty"]) for o in self.objects),
                         sum(1 for r in dirty if r["primary"] == "1" and r["object"]))

    # ---- item 10: cuts ---------------------------------------------------------
    def test_zero_out_of_range_range_owners_and_own_suspects(self):
        # P0: folded empty twins must never lend unrelated ranges to retained objects.
        spans_by_obj = {}
        for o in self.objects:
            sp = []
            for f in ("text_ranges", "rdata_ranges", "data_ranges", "bss_ranges"):
                sp.extend(X.parse_ranges(o[f]))
            spans_by_obj[o["object"]] = sp
        bad_rows = [
            (r["rva"], r["object"], r["name"])
            for r in self.rows
            if r["owner"] == "range" and r["object"]
            and not any(a <= int(r["rva"], 16) < b for a, b in spans_by_obj.get(r["object"], ()))
        ]
        self.assertEqual(bad_rows, [], bad_rows[:5])
        bad_own = [
            (s["rva"], s["object"], s["detail"])
            for s in self.suspects
            if s["flag"] == "OWN!=" and s["object"] and s["rva"]
            and not any(a <= int(s["rva"], 16) < b for a, b in spans_by_obj.get(s["object"], ()))
        ]
        self.assertEqual(bad_own, [], bad_own[:5])

    def test_colliding_vtables_keep_ranked_primary_and_fmt(self):
        # P1: every vtable with a ranked apply=1 / fmt winner must also hold primary=1.
        by_rva = {}
        for r in self.rows:
            if r["kind"] == "vtable":
                by_rva.setdefault(r["rva"], []).append(r)
        bad = []
        for rva, grp in by_rva.items():
            fmt_rows = [r for r in grp if r["fmt"]]
            prim_rows = [r for r in grp if r["primary"] == "1"]
            if fmt_rows and prim_rows and not prim_rows[0]["fmt"]:
                bad.append((rva, prim_rows[0]["name"], fmt_rows[0]["name"], fmt_rows[0]["fmt"]))
        self.assertEqual(bad, [], bad[:5])
        # Spot-check SyncObject (0x007C16B8): real class wins primary over placeholder.
        sync_prim = [r for r in by_rva["0x007C16B8"] if r["primary"] == "1"]
        self.assertEqual(len(sync_prim), 1)
        self.assertIn("SyncObject", sync_prim[0]["name"])
        self.assertTrue(sync_prim[0]["fmt"].isdigit())

    def test_cut_inputs_are_not_shipped(self):
        self.assertEqual(set(os.listdir(self.a)), {
            "README.txt", "manifest.json", "bfme2_symbols.tsv", "bfme2_objects.tsv", "bfme2_suspects.tsv",
            "bfme2_symbols.idc", "bfme2_ghidra_symbols.txt", "bfme2_import_ida.py",
            "bfme2_export_findings_ida.py", "bfme2_import_ghidra.py"})
        with open(os.path.join(HERE, "export_ida.py"), encoding="utf-8") as f:
            src = f.read()
        for cut in ("header_manifest", "identity_overlays", "reseed21", "demangled.json", "defects.tsv",
                    "neighbours.json", "eh_parents", "names_ready"):
            self.assertNotIn(cut, src, cut)
        self.assertNotIn("hex_comment", X._LOOK_KIND)
        self.assertNotIn("hex_comment", X._LOOK_COHORT)
        with open(os.path.join(self.a, "README.txt"), encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("every object boundary is a hypothesis", readme)
        self.assertIn("ZERO changes to your database", readme)

    # ---- item 1: the importer reads every live row -------------------------------
    def test_importer_validates_every_live_row(self):
        mod = _FakeIda().load(os.path.join(self.a, "bfme2_import_ida.py"), "live_importer")
        rows = mod.read_tsv(os.path.join(self.a, "bfme2_symbols.tsv"), mod.SYMBOL_COLUMNS, mod.SYMBOL_VALIDATORS)
        objects = mod.read_tsv(os.path.join(self.a, "bfme2_objects.tsv"), mod.OBJECT_COLUMNS, mod.OBJECT_VALIDATORS)
        suspects = mod.read_tsv(os.path.join(self.a, "bfme2_suspects.tsv"), mod.SUSPECT_COLUMNS,
                                mod.SUSPECT_VALIDATORS)
        self.assertEqual(len(rows), len(self.rows))
        self.assertEqual(len(objects), len(self.objects))
        self.assertEqual(len(suspects), len(self.suspects))
        self.assertGreater(sum(1 for r in rows if r["object"].startswith("retained:")), 9000)
        self.assertTrue(any(o["object"].startswith("retained:") for o in objects))
        kit = mod.KitData(rows, objects, suspects)
        self.assertEqual(len(kit.vas), len(self.by_va))
        for r in self.rows[::40]:
            ev = (self.obj_by_id.get(r["object"]) or {}).get("ev", "")
            self.assertEqual(mod.compose_comment(r, ev, "a" * 40, True), X.compose_comment(r, ev, "a" * 40, True))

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

    def test_fieldparse_duplicates_and_unnamed(self):
        tables = [r for r in self.rows if r["kind"] == "table"]
        names = [r["name"] for r in tables if r["name"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("g_fieldParse_WindowTransitionTransition", names)
        self.assertIn("g_fieldParse_WindowTransitionTransition_5", names)
        unnamed = [r for r in tables if not r["name"]]
        self.assertEqual(len(unnamed), self.manifest["stats"]["typed_tables_unnamed"])
        for r in tables:
            self.assertIn("label=generated", r["notes"])
        for r in unnamed:
            self.assertIn("table=unnamed", r["notes"])


def _load_plain(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ===========================================================================
# Static guarantees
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

    def test_auto_variant_base(self):
        f = self.mod.auto_variant_base
        self.assertEqual(f("malloc_0"), "malloc")
        self.assertEqual(f("j_Target"), "Target")
        self.assertEqual(f("j_abs_0"), "abs")
        self.assertEqual(f("j_j_free_12"), "free")
        self.assertIsNone(f("alphaReal"))
        self.assertIsNone(f("?alpha@@YAXXZ"))

    def test_importer_live_fetch_is_data_only(self):
        with open(os.path.join(HERE, "kit", "bfme2_import_ida.py"), encoding="utf-8") as f:
            src = f.read()
        for bad in ("exec(", "eval(", "importlib", "pickle", "marshal"):
            self.assertNotIn(bad, src)
        self.assertIn('FETCH_FILES = ("bfme2_symbols.tsv", "bfme2_objects.tsv", "bfme2_suspects.tsv")', src)
        self.assertIn("LIVE_FETCH = False", src)

    def test_importer_columns_match_generator(self):
        mod = _FakeIda().load(os.path.join(HERE, "kit", "bfme2_import_ida.py"), "importer_cols")
        self.assertEqual(tuple(mod.SYMBOL_COLUMNS), X.SYMBOL_COLUMNS)
        self.assertEqual(tuple(mod.OBJECT_COLUMNS), X.OBJECT_COLUMNS)
        self.assertEqual(tuple(mod.SUSPECT_COLUMNS), X.SUSPECT_COLUMNS)
        self.assertEqual(tuple(mod.FUNC_ROLES), X.FUNC_ROLES)

    def test_compose_comment_copy_is_identical(self):
        def block(path):
            with open(path, encoding="utf-8") as f:
                text = f.read()
            return text[text.index("# BEGIN compose_comment"):text.index("# END compose_comment")]
        self.assertEqual(block(os.path.join(HERE, "export_ida.py")),
                         block(os.path.join(HERE, "kit", "bfme2_import_ida.py")))

    def test_object_ids_with_colons_validate(self):
        mod = _FakeIda().load(os.path.join(HERE, "kit", "bfme2_import_ida.py"), "importer_rx")
        for oid in ("retained:O00030000", "O0030B395", "G00001000", "x.y-z"):
            self.assertTrue(mod.SYMBOL_VALIDATORS["object"].match(oid), oid)
            self.assertTrue(mod.OBJECT_VALIDATORS["object"].match(oid), oid)
        for bad in ("a b", "a/b", "a;b"):
            self.assertFalse(mod.OBJECT_VALIDATORS["object"].match(bad), bad)
        self.assertTrue(mod.SYMBOL_VALIDATORS["object"].match(""))
        self.assertFalse(mod.OBJECT_VALIDATORS["object"].match(""))


class HelperTests(unittest.TestCase):
    def test_zh_key(self):
        self.assertEqual(X.zh_key("?getTeam@Object@@QAEPAVTeam@@XZ"), ("Object", "getTeam"))
        self.assertEqual(X.zh_key("??0AsciiString@@QAE@XZ"), ("AsciiString", "AsciiString"))
        self.assertEqual(X.zh_key("??1Region2D@@QAE@XZ"), ("Region2D", "~Region2D"))
        self.assertEqual(X.zh_key("?m@C@NS@@QAEXXZ"), ("C", "m"))
        for none in ("_GetACP@0", "?free@@YAXPAX@Z", "??4Foo@@QAEAAV0@ABV0@@Z",
                     "?rva0043A09D@Rva0043A09D@@QAEPAXXZ", "?f@?$T@H@@QAEXXZ", ""):
            self.assertIsNone(X.zh_key(none), none)

    def test_zh_index_regex(self):
        tmp = tempfile.mkdtemp(prefix="bfme2_zh_")
        try:
            root = os.path.join(tmp, *X.ZH_ROOT.split("/"))
            os.makedirs(os.path.join(root, "GameEngine"))
            os.makedirs(os.path.join(root, "Tools", "X"))
            with open(os.path.join(root, "GameEngine", "Dict.cpp"), "w", newline="\n") as f:
                f.write("// Dict::nope()\nvoid Dict::clear( void )\n{\n\tDict::helper();\n}\n"
                        "Dict::Dict() : m_x(0)\n{}\nDict::~Dict()\n{}\nreturn Foo::bar();\n"
                        "static Int Dict::count(int a);\nconst AsciiString& NS::Dict::name() const\n")
            with open(os.path.join(root, "Tools", "X", "T.cpp"), "w") as f:
                f.write("void Dict::clear()\n")
            idx, n = X.build_zh_index(tmp)
            self.assertEqual(n, 1)
            self.assertEqual(idx[("Dict", "clear")], [("GameEngine/Dict.cpp", 2)])
            self.assertEqual(idx[("Dict", "Dict")], [("GameEngine/Dict.cpp", 6)])
            self.assertEqual(idx[("Dict", "~Dict")], [("GameEngine/Dict.cpp", 8)])
            self.assertEqual(idx[("Dict", "name")], [("GameEngine/Dict.cpp", 12)])
            for absent in (("Dict", "helper"), ("Foo", "bar"), ("Dict", "count"), ("Dict", "nope")):
                self.assertNotIn(absent, idx)
            self.assertEqual(X.build_zh_index(os.path.join(tmp, "nowhere")), ({}, 0))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_retail_shape_and_lib(self):
        self.assertEqual(X.retail_shape("align=U;ehform=EH_prolog"), "/O1")
        self.assertEqual(X.retail_shape("align=A;ehform=inline"), "/O2")
        self.assertEqual(X.retail_shape("opt=/O2;align=A"), "/O2")
        self.assertEqual(X.retail_shape("align=A"), "")
        self.assertEqual(X.derive_lib({"path": "Code/Libraries/Source/WWVegas/WW3D2/x.cpp"}), "WWVegas")
        self.assertEqual(X.derive_lib({"path": "Code/GameEngine/Source/Common/x.cpp"}), "GameEngine")
        self.assertEqual(X.derive_lib({"path": "import/msvcr71.dll!malloc"}), "import")
        self.assertEqual(X.derive_lib({"path": "invented/O1"}), "")
        self.assertEqual(X.derive_lib({"path": "gamespy-sdk/x.c"}), "GameSpy")

    def test_function_groups_share_stacked_annotations(self):
        text = "\n".join(["// FUNCTION: BFME2 0x1", "// FUNCTION: BFME2 0x2", "void f()", "{", "}",
                          "// FUNCTION: BFME2 0x3", "void g() {}"])
        g = X.function_groups({"a.cpp": [(1, 1), (2, 2), (6, 3)]}, {"a.cpp": text})["a.cpp"]
        self.assertEqual(g[2], {1: 2, 2: 2, 3: 3})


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
        self.netnodes_created = set()
        self.actions = {}
        self.menus_created = []
        self.sha = bytes.fromhex(RETAIL)
        self.md5 = b""
        self.data_seg = (BASE + 0x2000, BASE + 0x3000)
        self.bytes = {}
        self.batch = 1
        self.max_dirs = None
        self.seg = (BASE + 0x1000, BASE + 0x3000)
        self.ask_yn_answer = 0
        self.ask_str_answer = "tester"
        self.form_ok, self.form_bits, self.form_defaults = 1, None, None
        self.form_values = {}
        self.form_pick_sel = None
        self.form_click_browse = False
        self.modal_choice = -1
        self.range_sel = None
        self.argv = ["bfme2_import_ida.py"]
        self.screen = BASE + 0x1000
        self.jumped = None
        self.chooser_shown = False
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
        """Everything an IDB write could change (names, functions, comments, types, netnodes...)."""
        return json.dumps({
            "names": sorted(self.names.items()), "funcs": sorted((k, f.end_ea, f.color) for k, f in self.funcs.items()),
            "cmts": sorted((str(k), v) for k, v in self.cmts.items()),
            "fcmts": sorted((str(k), v) for k, v in self.fcmts.items()),
            "extra": sorted((str(k), v) for k, v in self.extra.items()),
            "dirs": sorted(self.dirs), "entry_dir": sorted(self.entry_dir.items()),
            "types": sorted(self.types.items()), "settype": sorted(self.settype.items()),
            "userti": sorted(self.userti), "protos": sorted(self.protos.items()),
            "dwords": sorted(self.dwords), "offsets": sorted(self.offsets),
            "blobs": sorted((str(k), v.hex()) for k, v in self.blobs.items()),
            "netnodes": sorted(self.netnodes_created),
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
        b.get_byte = lambda ea: db.bytes.get(ea, 0x41)

        def next_head(ea, limit):
            cands = sorted(k for k in (set(db.names) | set(db.userti)) if ea < k < limit)
            return cands[0] if cands else 0xFFFFFFFFFFFFFFFF
        b.next_head = next_head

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

        def read_range_selection(v=None):
            if db.range_sel is None:
                return (False, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF)
            return (True, db.range_sel[0], db.range_sel[1])
        k.read_range_selection = read_range_selection
        k.action_handler_t = type("action_handler_t", (object,), {"__init__": lambda self: None})
        k.action_desc_t = lambda *a: a
        k.register_action = lambda desc: db.actions.__setitem__(desc[0], desc) or True
        k.unregister_action = lambda aid: True
        k.attach_action_to_menu = lambda *a: True
        k.create_menu = lambda *a: db.menus_created.append(a) or True
        k.AST_ENABLE_ALWAYS, k.SETMENU_APP = 1, 1

        class Choose(object):
            CHCOL_DEC, CHCOL_HEX, CHCOL_PLAIN, NOTHING_CHANGED = 0x30000, 0x20000, 0, 0
            CH_MODAL = 1

            def __init__(self, title, cols, flags=0):
                self.title, self.cols, self.flags = title, cols, flags

            def Show(self, modal=False):
                if modal:
                    return db.modal_choice
                db.chooser_shown = True
                return 0
        k.Choose = Choose

        class _Group(object):
            def __init__(self, names):
                self.names, self.value, self.id = names, 0, id(self)

        class _StrInput(object):
            def __init__(self, tp=None, width=256, swidth=40, hlp=None, value=None, size=None):
                self.value = "" if value is None else value
                self.id = id(self)

        class _Dropdown(object):
            def __init__(self, items=(), readonly=True, selval=0, width=50, swidth=50, hlp=None):
                self.items, self.readonly, self.value = list(items), readonly, selval
                self.id = id(self)

        class _Button(object):
            def __init__(self, handler, code="", swidth="", hlp=None):
                self.handler, self.code, self.id = handler, code, id(self)

        class _FormChangeCb(object):
            def __init__(self, handler):
                self.handler, self.id = handler, id(self)

        class Form(object):
            ChkGroupControl = _Group
            StringInput = _StrInput
            DropdownListControl = _Dropdown
            ButtonInput = _Button
            FormChangeCb = _FormChangeCb

            def __init__(self, text, controls):
                self.text, self.controls = text, controls

            def Compile(self):
                for key, ctl in self.controls.items():
                    setattr(self, key, ctl)
                    if isinstance(ctl, _Group):
                        for name in ctl.names:
                            assert "{%s}" % name in self.text, name
                        assert "{%s}>" % key in self.text, key
                    else:
                        assert "{%s}" % key in self.text, key

            def GetControlValue(self, ctl):
                return ctl.value

            def SetControlValue(self, ctl, value):
                ctl.value = value
                return True

            def Execute(self):
                if hasattr(self, "opts"):
                    db.form_defaults = self.opts.value
                    if db.form_bits is not None:
                        self.opts.value = db.form_bits
                if db.form_click_browse and hasattr(self, "browse"):
                    self.browse.handler(0)
                if db.form_pick_sel is not None and hasattr(self, "pick"):
                    self.pick.value = db.form_pick_sel
                    if hasattr(self, "FormChangeCb"):
                        self.FormChangeCb.handler(self.pick.id)
                for key, val in db.form_values.items():
                    if hasattr(self, key):
                        getattr(self, key).value = val
                return db.form_ok

            def Free(self):
                pass
        k.Form = Form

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
        n.retrieve_input_file_md5 = lambda: db.md5
        n.get_input_file_path = lambda: ""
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
            if name.startswith("?") and ea in db.funcs:
                db.userti.add(ea)                       # IDA derives a prototype from a mangled name
                db.protos[ea] = "auto from " + name
            return True
        nm.set_name = set_name
        nm.get_name = db.name_of
        nm.demangle_name = lambda name, mask: None

        class NetNode(object):
            def __init__(self, name, namelen=0, create=False):
                self.name = name
                if create:
                    db.netnodes_created.add(name)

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
        seg.SEG_CODE, seg.SEG_DATA = 2, 3
        seg.SEGPERM_EXEC = 1

        def getseg(ea):
            if db.data_seg and db.data_seg[0] <= ea < db.data_seg[1]:
                return types.SimpleNamespace(type=3, perm=4, start_ea=db.data_seg[0], end_ea=db.data_seg[1])
            if db.seg[0] <= ea < db.seg[1]:
                end = db.data_seg[0] if db.data_seg and db.seg[0] < db.data_seg[0] < db.seg[1] else db.seg[1]
                return types.SimpleNamespace(type=2, perm=5, start_ea=db.seg[0], end_ea=end)
            return None
        seg.getseg = getseg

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
        c.BADADDR = 0xFFFFFFFFFFFFFFFF
        c.PT_SILENT = 1
        c.ARGV = db.argv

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
    def obj(oid, path, tu, ev, text, **kw):
        return {"object_id": oid, "link_index": kw.get("link", ""), "path": path, "tu": tu, "path_evidence": ev,
                "library": "", "confidence": kw.get("conf", "low"), "text_ranges": text,
                "rdata_ranges": kw.get("rdata", ""), "data_ranges": "", "bss_ranges": "", "textx_ranges": "",
                "xcu_slots": "", "extent_is_hypothesis": True, "left_edge": kw.get("left", ""),
                "right_edge": kw.get("right", ""), "contradictions": kw.get("contra", ""), "vetoes": "",
                "owned_functions": kw.get("fns", 0), "owned_bytes": kw.get("bytes", 0), "text_rows": "1",
                "alt_names": kw.get("alt", ""), "flag_profile": kw.get("profile", "")}

    objects = [
        obj("O00001000", "Code/GameEngine/A/Alpha.cpp", "src/Code/GameEngine/A/Alpha.cpp", "F",
            "0x00001000-0x00001040", link="1", conf="high", rdata="0x00002000-0x00002010", left="L", right="R",
            fns=3, bytes=64),
        obj("O00001040", "Code/Libraries/Source/WWVegas/Beta.cpp", "src/Code/Libraries/Source/WWVegas/Beta.cpp",
            "Z", "0x00001040-0x00001080", link="0", contra="c1", fns=2, bytes=64, alt="Code/B/BetaAlt.cpp",
            profile="align=U;ehform=EH_prolog"),
        obj("O00001080", "import/kernel32.dll!GetACP", None, "L", "0x00001080-0x00001086", link="2"),
        obj("retained:O00001088", "Code/GameEngine/E/Eps.cpp", "src/Code/GameEngine/E/Eps.cpp", "Z",
            "0x00001088-0x00001090", link="3", fns=1, bytes=8),
        obj("O0000108A", "Code/GameEngine/E/EpsProposal.cpp", "src/Code/GameEngine/E/EpsProposal.cpp", "W",
            "0x0000108A-0x00001090", link="4"),
    ]

    def row(rva, size, role, name, ev, obj, raw=None, aka=None, evidence=""):
        return {"rva": "0x%08X" % rva, "size": size, "section": ".text", "role": role, "name": name,
                "name_evidence": ev, "confidence": "high", "object": obj, "object_id": raw or obj,
                "accepted_names": aka or ([name] if name else []), "evidence": evidence}

    beta = "?beta2@@YAXXZ" if variant else "?run@Beta@@QAEXXZ"
    rows = [
        row(0x1000, 0x10, "owned", "?alpha@@YAXXZ", "N:ledger", "O00001000",
            aka=["?alpha@@YAXXZ", "?alphaAlias@@YAXXZ"]),
        row(0x1010, 0x10, "owned", "?delta@@YAXXZ" if variant else "?Rva00001010Thing@@YAXXZ",
            "N:ledger" if variant else "?:placeholder", "O00001000", raw="unknown"),
        row(0x1020, 0x20, "owned", "?gamma@Rva00001020Holder@@QAEXXZ", "N:ledger", "O00001000"),
        row(0x1040, 0x20, "owned", beta, "N:ledger", "O00001040"),
        row(0x1060, 0x20, "comdat", "?userfn@@YAXXZ", "N:ledger", "O00001040"),
        row(0x1080, 6, "import_thunk", "_GetACP@0", "N:ledger", "O00001080"),
        row(0x1086, 2, "padding", "", "", ""),
        row(0x1088, 8, "initializer", "?eps@Eps@@QAEXXZ", "N:ledger", "retained:O00001088"),
        row(0x1090, 8, "initializer", "_$E1", "N:ledger", "unknown", evidence="X:.CRT$XC slot 0x00002400;X:global"),
    ]
    m = {"snapshot": SNAP, "rows": rows, "objects": objects}
    s = {
        "map_snapshot": SNAP, "retail_sha256": RETAIL,
        "vtables": {
            "??_7Alpha@@6B@": [{"rva": "0x00002000", "slots": "2", "confidence": "high", "evidence": "X:vptr",
                                "owner_class": "Alpha", "owner_ctor_rvas": "0x00001000"}],
            "??_7Rva00002000@@6B@": [{"rva": "0x00002000", "slots": "2", "confidence": "high", "evidence": "X"}],
            "??_7Big@@6B@": [{"rva": "0x00002300", "slots": "8", "confidence": "high", "evidence": "X"}],
            "??_7Next@@6B@": [{"rva": "0x00002310", "slots": "1", "confidence": "high", "evidence": "X"}],
        },
        "symbols": {
            "?TheAlpha@@3HA": {"candidates": [{"rva": "0x00002100", "kind": "named-data", "evidence_class": "X",
                                               "proven": True, "why": "refs", "size": 4},
                                              {"rva": "0x00002108", "kind": "named-data", "evidence_class": "H",
                                               "proven": False, "why": "old", "size": 4}]},
            "?TheHint@@3HA": {"candidates": [{"rva": "0x00002104", "kind": "named-data", "evidence_class": "H",
                                              "proven": False, "why": "old data ledger name", "size": 4}]},
            "?g_00002000@@3PAXA": {"candidates": [{"rva": "0x00002000", "kind": "named-data", "evidence_class": "H",
                                                   "proven": False, "why": "old", "size": 4}]},
        },
        "data_items": [
            {"rva": "0x00002100", "size": "4", "section": ".data", "owner_object": "code:0x00001004",
             "kind": "global", "referenced_by_rvas": "0x00001004"},
            {"rva": "0x00002004", "size": "4", "section": ".rdata", "owner_object": "", "kind": "global",
             "referenced_by_rvas": "0x00001044,0x00001048"},
            {"rva": "0x00002200", "size": "32", "section": ".rdata", "owner_object": "", "kind": "unknown",
             "referenced_by_rvas": ""},
        ],
        "typed_tables": {
            "0x00002200": [{"name": "Foo", "name_evidence": "N", "build_field_parse": "0x00001000"}],
            "0x00002240": [{"name": "Foo", "name_evidence": "N", "build_field_parse": "0x00001000"}],
            "0x00002280": [{"name": "", "name_evidence": "", "build_field_parse": ""}],
        },
    }
    v = {"sha": "1" * 40, "tus": {
        "src/Code/GameEngine/A/Alpha.cpp": {"proven": ["0x1000"], "rows": {
            "0x1000": ["MATCH", 100], "0x1010": ["MISSING", 0], "0x1020": ["PARTIAL", 60]}},
        "src/Code/Libraries/Source/WWVegas/Beta.cpp": {"proven": [], "rows": {
            "0x1040": ["MISSING", 0], "0x1060": ["MATCH", 100]}},
    }}
    src = {0x1000: ("src/Code/GameEngine/A/Alpha.cpp", 10), 0x1010: ("src/Code/GameEngine/A/Alpha.cpp", 20),
           0x1020: ("src/Code/GameEngine/A/Alpha.cpp", 30),
           0x1040: ("src/Code/Libraries/Source/WWVegas/Beta.cpp", 5),
           0x1060: ("src/Code/Libraries/Source/WWVegas/Beta.cpp", 9)}
    extras = {
        "look": {0x1060: X.Counter({"casts": 2, "m_unk": 1}), 0x1040: X.Counter({"void*": 1})},
        "zh": {("Beta", "run"): [("GameEngine/Source/Gamma.cpp", 12)]},
        "cl": {"src/Code/Libraries/Source/WWVegas/Beta.cpp": "/O2", "src/Code/GameEngine/A/Alpha.cpp": "/O1"},
    }
    return m, s, v, src, extras


def write_synthetic_kit(out, variant=0):
    m, s, v, src, extras = synthetic_inputs(variant)
    ctx = {"main_sha": "2" * 40, "main_committed_utc": "2026-01-01T00:00:00Z", "verdict_ancestry": None}
    kit, rows, groups, objects = X.assemble(m, s, v, src, ctx, extras)
    os.makedirs(out, exist_ok=True)
    X.write_tsv(os.path.join(out, "bfme2_symbols.tsv"), X.SYMBOL_COLUMNS, rows)
    X.write_tsv(os.path.join(out, "bfme2_objects.tsv"), X.OBJECT_COLUMNS, objects)
    X.write_tsv(os.path.join(out, "bfme2_suspects.tsv"), X.SUSPECT_COLUMNS, kit.suspects)
    meta = {"kit_version": X.KIT_VERSION, "map_snapshot": SNAP, "verdict_sha": v["sha"], "retail_sha256": RETAIL,
            "main_sha": ctx["main_sha"], "repo_url": X.REPO_URL, "image_base": BASE, "zh_root": X.ZH_ROOT,
            "tsv_sha256": {n: X.sha256_file(os.path.join(out, n)) for n in
                           ("bfme2_symbols.tsv", "bfme2_objects.tsv", "bfme2_suspects.tsv")}}
    for n in ("bfme2_import_ida.py", "bfme2_export_findings_ida.py"):
        X.write_text(os.path.join(out, n), X.render_template(n, meta))
    return kit, rows, objects


class SyntheticGeneratorTests(unittest.TestCase):
    def test_priorities_on_synthetic_ledger(self):
        m, s, v, src, extras = synthetic_inputs()
        kit, rows, groups, objects = X.assemble(m, s, v, src, {"main_sha": "2" * 40}, extras)
        at = {}
        for r in rows:
            at.setdefault(r["rva"], []).append(r)
        vt = at["0x00002000"]
        applied = [r for r in vt if r["apply"] == "1"]
        self.assertEqual([r["name"] for r in applied], ["??_7Alpha@@6B@"])
        self.assertTrue(all(r["apply"] == "0" for r in vt if r["kind"] == "hint"))
        self.assertEqual(vt[0]["fmt"], "2")
        self.assertEqual((vt[0]["object"], vt[0]["owner"]), ("O00001000", "range"))
        alpha_data = at["0x00002100"][0]
        # a code reference never fills the object column
        self.assertEqual((alpha_data["object"], alpha_data["owner"], alpha_data["assignment"]),
                         ("", "via-code", "unassigned"))
        self.assertEqual((alpha_data["via_code_rva"], alpha_data["via_code_object"]), ("0x00001004", "O00001000"))
        self.assertEqual(at["0x00002104"][0]["apply"], "0")
        self.assertEqual([r["kind"] for r in at["0x00002108"]], ["hint"])   # unproven twin of a proven name
        self.assertEqual([r["name"] for r in rows if r["kind"] == "table"],
                         ["g_fieldParse_Foo", "g_fieldParse_Foo_2", ""])
        self.assertEqual(at["0x00002200"][0]["fmt"], "2")
        code = at["0x00001010"][0]
        self.assertEqual((code["object"], code["raw_object"], code["apply"], code["assignment"]),
                         ("O00001000", "unknown", "0", "provisional"))
        self.assertEqual(at["0x00001000"][0]["assignment"], "assigned_in_repo")
        alias = [r for r in at["0x00001000"] if r["source"] == "map-alias"]
        self.assertEqual([(r["name"], r["primary"], r["apply"]) for r in alias], [("?alphaAlias@@YAXXZ", "0", "0")])
        self.assertIn("ver=PARTIAL 60%", "\n".join(X.compose_comment(at["0x00001020"][0], "F", v["sha"], True)))
        self.assertIn("ver=MATCH*", "\n".join(X.compose_comment(at["0x00001000"][0], "F", v["sha"], True)))
        self.assertEqual([o["object"] for o in objects], ["O00001000", "O00001040", "O00001080",
                                                          "retained:O00001088"])
        self.assertEqual(objects[2]["folder"], "/BFME2/imports/kernel32.dll")
        self.assertEqual(objects[0]["PROVEN"], "1")
        self.assertEqual((objects[1]["lib"], objects[1]["lib_from"]), ("WWVegas", "GameEngine"))
        self.assertEqual(objects[3]["alt_names"],
                         "held:O0000108A=Code/GameEngine/E/EpsProposal.cpp [text:0x0000108A-0x00001090]")
        self.assertEqual(at["0x00001060"][0]["look"], "casts:2,m_unk:1")
        self.assertEqual(at["0x00001040"][0]["look"], "")                   # MISSING: never a look tag
        self.assertEqual(at["0x00001040"][0]["zh_ref"], "zh!=GameEngine/Source/Gamma.cpp:12")
        self.assertEqual(objects[1]["match_dirty"], "1")
        flags = {s["flag"]: s for s in kit.suspects}
        self.assertEqual(set(flags), {"ZH!=", "HELD", "ALT", "OWN!=", "CL!=", "XCU?"})
        self.assertEqual(flags["OWN!="]["object"], "O00001000")
        self.assertIn("O00001040", flags["OWN!="]["detail"])
        self.assertEqual(flags["XCU?"]["rva"], "0x00001090")
        self.assertEqual(objects[1]["flags"], "ZH!=,ALT,CL!=")
        self.assertEqual(objects[3]["flags"], "HELD")


class FakeIdaTests(unittest.TestCase):
    ALL = {"apply_" + k: True for k in ("names", "comments", "functions", "folders", "banners", "types", "colors")}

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
        db.add_func(BASE + 0x1800, BASE + 0x1810)
        db.names[BASE + 0x1060] = "my_userfn"
        db.names[BASE + 0x1080] = "GetACP_flirt"
        db.names[BASE + 0x2500] = "pre_kit_global"
        db.names[BASE + 0x1800] = "malloc_0"                  # IDA auto-name present before the kit
        db.userti.add(BASE + 0x1800)
        db.protos[BASE + 0x1800] = "void *__cdecl malloc_0(size_t);"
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

    def call(self, mod, fn, *a, **kw):
        sys.modules.update(self.fake.mods)
        try:
            with redirect_stdout(io.StringIO()):
                return getattr(mod, fn)(*a, **kw)
        finally:
            for n in _FakeIda.NAMES:
                sys.modules.pop(n, None)

    def run_import(self, tag="imp", **opts):
        return self.call(self.importer(tag), "run_apply", **(opts or self.ALL))

    def run_explorer(self, tag="exp_ui"):
        mod = self.importer(tag)
        return mod, self.call(mod, "main")

    def state(self):
        import zlib
        return json.loads(zlib.decompress(self.db.blobs[("$ bfme2.kit", "k")]).decode("utf-8"))

    def put_state(self, st):
        import zlib
        self.db.blobs[("$ bfme2.kit", "k")] = zlib.compress(json.dumps(st).encode("utf-8"))

    def export(self, tag="exp", include_pre_existing=False):
        mod = self.exporter(tag)
        sys.modules.update(self.fake.mods)
        try:
            return mod.build_document(mod.load_state(), BASE, include_pre_existing), mod
        finally:
            for n in _FakeIda.NAMES:
                sys.modules.pop(n, None)

    # ------------------------------------------------------------------
    def test_explorer_launch_writes_nothing(self):
        mod = None
        for batch in (1, 0):
            self.db.batch = batch
            before = self.db.snapshot()
            mod, result = self.run_explorer("ro%d" % batch)
            self.assertEqual(result["mode"], "explorer")
            self.assertEqual(result["objects"], 4)
            self.assertEqual(self.db.snapshot(), before)
            self.assertEqual(self.db.blobs, {})
            self.assertEqual(self.db.netnodes_created, set())
        self.assertTrue(self.db.chooser_shown)
        self.assertIn(("bfme2:menu", "BFME2", "Edit/"), self.db.menus_created)
        self.assertIn("bfme2:apply", self.db.actions)
        self.assertIn("bfme2:assign_obj", self.db.actions)
        self.assertIn("bfme2:assign_src", self.db.actions)
        self.assertIn("bfme2:export_all", self.db.actions)
        self.assertEqual(self.db.actions["bfme2:where"][3], "Ctrl-Shift-B")
        self.assertEqual(self.db.actions["bfme2:next"][3], "Ctrl-Shift-J")
        self.assertEqual(self.db.actions["bfme2:assign_obj"][3], "Ctrl-Shift-O")
        self.assertEqual(self.db.actions["bfme2:assign_src"][3], "Ctrl-Shift-S")
        sys.modules.update(self.fake.mods)
        try:
            before = self.db.snapshot()
            self.db.screen = BASE + 0x1044
            text, url = mod.describe(mod.current_rva())
            self.assertIn("O00001040", text)
            self.assertIn("zh       %s/blob/%s/%s/GameEngine/Source/Gamma.cpp#L12" % (X.REPO_URL, "2" * 40, X.ZH_ROOT),
                          text)
            self.assertIn("comparison pointer only", text)
            self.assertIn("suspect  ZH!=", text)
            self.assertIn("flags    ZH!=,ALT,CL!=", text)
            self.assertEqual(url, "%s/blob/%s/src/Code/Libraries/Source/WWVegas/Beta.cpp#L5" % (X.REPO_URL, "1" * 40))
            with redirect_stdout(io.StringIO()):
                mod.where_am_i()
                mod.next_todo()
            self.assertEqual(self.db.jumped, BASE + 0x1040)
            self.assertEqual(self.db.snapshot(), before)
        finally:
            for n in _FakeIda.NAMES:
                sys.modules.pop(n, None)

    def test_refuses_wrong_or_missing_hash(self):
        for batch in (1, 0):
            self.db.batch = batch
            self.db.sha = bytes(32)
            self.assertIsNone(self.run_import("bad%d" % batch))
            self.assertIsNone(self.run_explorer("badui%d" % batch)[1])
            self.db.sha = b""
            self.assertIsNone(self.run_import("empty%d" % batch))
        self.assertNotIn(BASE + 0x1000, self.db.names)
        self.assertEqual(self.db.blobs, {})
        self.assertEqual(self.db.netnodes_created, set())

    def test_first_import(self):
        counts = self.run_import()
        db = self.db
        self.assertEqual(db.names[BASE + 0x1000], "?alpha@@YAXXZ")
        self.assertNotIn(BASE + 0x1010, db.names)  # placeholder: comment only
        self.assertEqual(db.names[BASE + 0x1020], "?gamma@Rva00001020Holder@@QAEXXZ")  # partial
        self.assertEqual(db.names[BASE + 0x1060], "my_userfn")
        self.assertEqual(db.names[BASE + 0x1080], "GetACP_flirt")
        self.assertEqual(db.names[BASE + 0x1088], "?eps@Eps@@QAEXXZ")
        self.assertEqual(db.names[BASE + 0x2000], "??_7Alpha@@6B@")
        self.assertEqual(db.names[BASE + 0x2100], "?TheAlpha@@3HA")
        self.assertNotIn(BASE + 0x2104, db.names)
        self.assertNotIn(BASE + 0x2108, db.names)
        self.assertEqual(db.names[BASE + 0x2240], "g_fieldParse_Foo_2")
        self.assertIn(BASE + 0x1010, db.funcs)
        self.assertEqual(db.funcs[BASE + 0x1010].end_ea, BASE + 0x1020)
        self.assertEqual(counts["bounds_end_mismatch"], 1)
        cmt = db.fcmts[(BASE + 0x1000, False)].split("\n")
        self.assertEqual(cmt[0], "my note")
        self.assertTrue(cmt[1].startswith("[BFME2] code obj=O00001000 #0"))
        self.assertIn("[BFME2] zh!=Gamma.cpp:12 (Zero Hour comparison pointer only", db.fcmts[(BASE + 0x1040, False)])
        self.assertIn("look=casts:2,m_unk:1", db.fcmts[(BASE + 0x1060, False)])
        self.assertNotIn((BASE + 0x1000, True), db.fcmts)
        self.assertEqual(db.fcmts[(BASE + 0x1040, True)], "keep me")
        folder = "/BFME2/text/0000-0099/0000 O00001000 Alpha.cpp"
        self.assertEqual(db.entry_dir[BASE + 0x1000], folder)
        self.assertEqual(db.entry_dir[BASE + 0x1020], folder)
        self.assertEqual(db.entry_dir[BASE + 0x1060], "/mine")
        self.assertEqual(db.entry_dir[BASE + 0x1080], "/BFME2/imports/kernel32.dll")
        self.assertEqual(db.entry_dir[BASE + 0x1088], "/BFME2/text/0000-0099/0003 retained:O00001088 Eps.cpp")
        anterior = [db.extra[(BASE + 0x1000, 1000 + i)] for i in range(12) if (BASE + 0x1000, 1000 + i) in db.extra]
        self.assertEqual(anterior[0], "user anterior")
        self.assertTrue(anterior[1].startswith(u"; ┌─[BFME2] OBJ 0/4  O00001000"))
        beta_banner = [db.extra[(BASE + 0x1040, 1000 + i)] for i in range(12) if (BASE + 0x1040, 1000 + i) in db.extra]
        self.assertIn(u"; │ == library boundary: GameEngine -> WWVegas ==", beta_banner)
        self.assertTrue(any("flags=ZH!=,ALT,CL!=" in l for l in beta_banner))
        self.assertFalse(any("[BFME2] end" in v for v in db.extra.values()))
        self.assertFalse(any("O0000108A" in v and "OBJ" in v for v in db.extra.values()))  # folded twin: no banner
        self.assertEqual(db.funcs[BASE + 0x1000].color, 0x96E696)
        self.assertEqual(db.funcs[BASE + 0x1020].color, 0x82D7FF)
        self.assertEqual(db.funcs[BASE + 0x1040].color, 0x123456)
        self.assertTrue({BASE + 0x2000, BASE + 0x2004} <= db.dwords)
        self.assertIn("[BFME2] +0x04 slot 1", db.cmts[(BASE + 0x2004, False)])
        # vtable span cap: ??_7Big claims 8 slots but ??_7Next starts 0x10 bytes later
        self.assertEqual(counts["vtables_capped"], 1)
        self.assertIn("[BFME2] +0x0C slot 3", db.cmts[(BASE + 0x230C, False)])
        self.assertNotIn("slot 4", db.cmts.get((BASE + 0x2310, False), ""))
        self.assertIn("[BFME2] +0x00 slot 0", db.cmts[(BASE + 0x2310, False)])
        self.assertEqual(db.settype[BASE + 0x2200], "FieldParse bfme2_table[2];")
        self.assertEqual(db.settype[BASE + 0x2240], "FieldParse bfme2_table[1];")
        self.assertIn("FieldParse", db.types)
        st = self.state()
        self.assertEqual(st["ea"]["0x00001060"].get("u"), "my_userfn")
        self.assertEqual(st["pre_names"]["0x00002500"], "pre_kit_global")
        self.assertEqual(st["pre_names"]["0x00001800"], "malloc_0")
        self.assertIn("0x00001800", st["pre_protos"])
        self.assertEqual(st["pre_bounds"]["0x00001000"], [0x1000, 0x1010])
        self.assertNotIn("0x00001010", st["pre_bounds"])
        self.assertIn("pt", st["ea"]["0x00001000"])   # prototype IDA derived from the kit's name
        self.assertIn("FieldParse", st["types"])
        self.assertEqual(st["meta"]["applied"], sorted(k[6:] for k in self.ALL))

    def test_fieldparse_scan_never_crosses_next_symbol(self):
        for i in range(8):
            self.db.dword_values[BASE + 0x2280 + 16 * i] = 1   # no terminator before the segment end
        self.db.seg = (BASE + 0x1000, BASE + 0x22C0)
        counts = self.run_import()
        self.assertNotIn(BASE + 0x2280, self.db.settype)
        self.assertEqual(counts["tables_unsized"], 1)

    def test_selected_kinds_only(self):
        before_colors = {ea: f.color for ea, f in self.db.funcs.items()}
        counts = self.run_import("names", apply_names=True, apply_comments=False)
        db = self.db
        self.assertEqual(db.names[BASE + 0x1000], "?alpha@@YAXXZ")
        self.assertEqual(db.fcmts[(BASE + 0x1000, False)], "my note")
        self.assertEqual({ea: f.color for ea, f in db.funcs.items()}, before_colors)
        self.assertNotIn(BASE + 0x1010, db.funcs)          # functions not ticked
        self.assertEqual(db.dwords, set())
        self.assertEqual(db.settype, {})
        self.assertEqual(sorted(db.extra), [(BASE + 0x1000, 1000)])
        self.assertFalse(any(d.startswith("/BFME2") for d in db.dirs))
        self.assertNotIn("comments_written", counts)

    def test_apply_dialog_defaults_and_choice(self):
        self.db.batch = 0
        mod, _ = self.run_explorer("dlg")
        self.db.form_bits = 0b0000011   # names + comments
        self.call(mod, "apply_from_menu")
        self.assertEqual(self.db.form_defaults, 0b0000011)
        self.assertEqual(self.db.names[BASE + 0x1000], "?alpha@@YAXXZ")
        self.assertIn("[BFME2]", self.db.fcmts[(BASE + 0x1000, False)])
        self.assertFalse(any("[BFME2]" in v for v in self.db.extra.values()))
        self.assertEqual(self.db.funcs[BASE + 0x1000].color, 0xFFFFFFFF)
        self.db.form_ok = 0
        snap = self.db.snapshot()
        self.call(mod, "apply_from_menu")
        self.assertEqual(self.db.snapshot(), snap)
        self.db.form_ok, self.db.form_bits = 1, 0
        self.call(mod, "apply_from_menu")
        self.assertEqual(self.db.snapshot(), snap)

    def test_batch_apply_argument(self):
        self.db.argv[:] = ["bfme2_import_ida.py", "--apply=names"]
        counts = self.call(self.importer("argv"), "main")
        self.assertEqual(self.db.names[BASE + 0x1000], "?alpha@@YAXXZ")
        self.assertNotIn("comments_written", counts)
        self.db.argv[:] = ["bfme2_import_ida.py", "--apply=bogus"]
        self.assertIsNone(self.call(self.importer("argv2"), "main"))

    def test_rerun_is_idempotent(self):
        self.run_import("one")
        snap = self.db.snapshot()
        blob = dict(self.db.blobs)
        counts = self.run_import("two")
        a, b = json.loads(self.db.snapshot()), json.loads(snap)
        for k in ("names", "funcs", "cmts", "fcmts", "extra", "dirs", "entry_dir", "types", "settype", "dwords"):
            self.assertEqual(a[k], b[k], k)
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
        write_synthetic_kit(self.kit, variant=1)                   # new ledger: run -> beta2, 0x1010 real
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

    def test_v2_end_markers_are_removed(self):
        self.run_import("one")
        st = self.state()
        st["ends"] = ["0x0000103F"]
        self.put_state(st)
        self.db.extra[(BASE + 0x103F, 2000)] = u"; └─[BFME2] end O00001000 .text 0x00401040 (end is a hypothesis)"
        self.db.extra[(BASE + 0x103F, 2001)] = "user after"
        counts = self.run_import("two")
        self.assertEqual(counts["v2_end_markers_removed"], 1)
        self.assertEqual(self.db.extra[(BASE + 0x103F, 2000)], "user after")
        self.assertNotIn((BASE + 0x103F, 2001), self.db.extra)

    def test_findings_export(self):
        self.run_import("one")
        db = self.db
        db.names[BASE + 0x1000] = "?alphaReal@@YAXXZ"
        db.names[BASE + 0x2600] = "newGlobal"
        db.names[BASE + 0x2700] = "j_pre_kit_global"             # IDA auto-variant created after the kit
        db.names[BASE + 0x2704] = "newGlobal_1"                  # IDA de-dup of a current name
        db.entry_dir[BASE + 0x1040] = "/BFME2/text/0000-0099/0000 O00001000 Alpha.cpp"
        split = "/BFME2/text/0000-0099/0001a Beta2"
        db.dirs.add(split)
        db.entry_dir[BASE + 0x1020] = split
        db.funcs[BASE + 0x1000].end_ea = BASE + 0x1008
        db.types["MyThing"] = "struct MyThing { int a; };\nmov eax, dword ptr [ecx]"
        db.protos[BASE + 0x1000] = "void __cdecl alphaReal();"   # human edit of the kit-derived prototype
        db.extra[(BASE + 0x1040, 1000)] = "; [BFME2-MARK] obj_start int3 pad"
        st = self.state()
        st["marks"] = [{"rva": "0x00001040", "kind": "obj_start", "note": "int3 pad"},
                       {"rva": "0x00001060", "kind": "obj_end", "note": "deleted later"}]
        self.put_state(st)
        doc, mod = self.export("one")
        doc2, _ = self.export("two")
        self.assertEqual(mod.dumps(doc), mod.dumps(doc2))
        self.assertEqual(doc["schema"], "bfme2-findings/1")
        self.assertEqual(doc["retail_sha256"], RETAIL)
        ren = {r["rva"]: r for r in doc["renames"]}
        # newGlobal_1 is a newly typed numbered helper, NOT a variant of a pre-existing/kit name: must export!
        self.assertEqual(sorted(ren), ["0x00001000", "0x00002600", "0x00002704"])
        self.assertEqual(ren["0x00001000"]["old"], "?alpha@@YAXXZ")
        self.assertEqual(ren["0x00001000"]["new"], "?alphaReal@@YAXXZ")
        self.assertFalse(ren["0x00001000"]["pre_kit"])
        self.assertEqual(ren["0x00002600"]["new"], "newGlobal")
        self.assertEqual(ren["0x00002704"]["new"], "newGlobal_1")
        self.assertEqual(doc["skipped"]["renames_pre_existing"], 3)   # my_userfn, pre_kit_global, malloc_0
        self.assertEqual(doc["skipped"]["renames_ida_auto_variant"], 1)  # j_pre_kit_global only
        self.assertEqual(doc["skipped"]["renames_flirt"], 1)
        self.assertEqual(doc["moves"], [{"rva": "0x00001040", "from": "O00001040", "to": "O00001000",
                                         "to_folder": "0000-0099/0000 O00001000 Alpha.cpp"}])
        self.assertEqual(doc["splits"], [{"folder": "0000-0099/0001a Beta2", "rvas": ["0x00001020"]}])
        kinds = [(b["rva"], b["kind"]) for b in doc["boundaries"]]
        self.assertEqual(kinds, [("0x00001000", "func_bounds"), ("0x00001040", "obj_start")])
        self.assertEqual([t["name"] for t in doc["types"]], ["MyThing"])
        self.assertNotIn("mov eax", doc["types"][0]["decl"])
        self.assertEqual(doc["scrubbed"], {"types": 1})
        self.assertEqual(doc["prototypes"], [{"rva": "0x00001000", "decl": "void __cdecl alphaReal();"}])
        self.assertGreaterEqual(doc["skipped"]["prototypes_kit"], 3)       # derived from kit names
        self.assertEqual(doc["skipped"]["prototypes_pre_existing"], 1)     # malloc_0
        self.assertEqual(doc["notes"], [])
        self.assertNotIn(self.tmp, mod.dumps(doc))
        doc3, _ = self.export("three", include_pre_existing=True)
        ren3 = {r["rva"]: r for r in doc3["renames"]}
        self.assertTrue(ren3["0x00001060"]["pre_kit"])
        self.assertTrue(ren3["0x00002500"]["pre_kit"])
        self.assertIn({"rva": "0x00001800", "decl": "void *__cdecl malloc_0(size_t);"}, doc3["prototypes"])
        self.assertTrue(doc3["include_pre_existing"])
        sys.modules.update(self.fake.mods)
        try:
            self.db.batch = 1
            with redirect_stdout(io.StringIO()):
                path = mod.run(interactive=False, out_dir=self.tmp, now=0)
        finally:
            for n in _FakeIda.NAMES:
                sys.modules.pop(n, None)
        self.assertEqual(os.path.basename(path), "bfme2_findings_%s_19700101T0000Z.json" % SNAP[:8])

    def test_untouched_idb_exports_nothing(self):
        self.run_import("one")
        doc, _ = self.export("clean")
        for k in ("renames", "moves", "splits", "assignments", "boundaries", "types", "prototypes", "notes"):
            self.assertEqual(doc[k], [], k)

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

    def test_ui_chooser(self):
        self.db.batch = 0
        mod, _ = self.run_explorer("ui")
        items = mod._UI["chooser"].items
        self.assertEqual(len(items), 4)
        self.assertEqual(items[1][8], "ZH!=,ALT,CL!=")
        self.assertEqual(items[3][3], "retained:O00001088")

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
        self.assertIsNone(self.run_explorer()[1])
        self.assertNotIn(BASE + 0x1000, self.db.names)

    def test_apply_never_steals_preexisting_equal_name(self):
        # P0: pre-existing human name equal to ledger spelling must NOT be overwritten on later upgrade.
        self.db.names[BASE + 0x1040] = "?run@Beta@@QAEXXZ"
        self.run_import("eq1")
        write_synthetic_kit(self.kit, variant=1)  # changes 0x1040 winner to ?beta2@@YAXXZ
        self.run_import("eq2")
        self.assertEqual(self.db.names[BASE + 0x1040], "?run@Beta@@QAEXXZ")

    def test_mark_before_apply_exports_marks_only(self):
        # P0: Explorer -> Mark boundary -> Export must NEVER leak pre-existing DB names/protos/types.
        self.db.batch = 0
        mod, _ = self.run_explorer("mba")
        self.db.screen = BASE + 0x1040
        self.db.ask_str_answer = "boundary lead"
        self.call(mod, "mark_boundary", "obj_start")
        doc, _ = self.export("mba_exp")
        self.assertEqual(doc["renames"], [])
        self.assertEqual(doc["prototypes"], [])
        self.assertEqual(doc["types"], [])
        self.assertEqual(doc["boundaries"], [{"kind": "obj_start", "note": "boundary lead",
                                              "rva": "0x00001040", "source": "human"}])

    def test_menu_actions_refuse_wrong_database_mid_session(self):
        # P0: switching to another binary mid-session must block Apply / Mark / Where am I.
        self.db.batch = 0
        mod, _ = self.run_explorer("switch")
        self.db.sha = b"\x00" * 32
        before = self.db.snapshot()
        self.assertIsNone(self.call(mod, "apply_annotations", apply_names=True, apply_comments=True))
        self.call(mod, "mark_boundary", "obj_start")
        self.assertEqual(self.db.snapshot(), before)

    def test_fieldparse_scan_rejects_invalid_entries_and_interior_user_names(self):
        # P0: non-FieldParse data (e.g. Lua table / floats / strings) must not be clobbered.
        ea = BASE + 0x2240
        # Row 0 points to non-ASCII byte (0x01) -> must abort as invalid entry, NOT call SetType.
        self.db.dword_values[ea] = BASE + 0x2800
        self.db.dword_values[ea + 4] = BASE + 0x1000
        self.db.bytes[BASE + 0x2800] = 0x01
        counts = self.run_import("fp_bad", apply_names=False, apply_comments=False, apply_types=True)
        self.assertEqual(counts.get("tables_invalid_entry"), 1)
        self.assertNotIn(ea, self.db.settype)
        # Valid row 0 followed by interior user name at ea + 16 -> cap stops before ea + 16.
        self.db.bytes[BASE + 0x2800] = ord("A")
        self.db.names[ea + 16] = "JW_InteriorData"
        self.db.dword_values[ea + 16] = 0
        counts2 = self.run_import("fp_cap", apply_names=False, apply_comments=False, apply_types=True)
        self.assertNotIn(ea, self.db.settype)
        self.assertEqual(counts2.get("tables_unsized"), 1)

    def test_renamed_flirt_function_is_exported(self):
        # P0: renaming a false-positive FLIRT function (FUNC_LIB stays set) must be exported.
        self.run_import("fl1")
        self.db.names[BASE + 0x1080] = "JW_NotActuallyGetACP"
        doc, _ = self.export("fl_exp")
        ren = {r["rva"]: r["new"] for r in doc["renames"]}
        self.assertEqual(ren.get("0x00001080"), "JW_NotActuallyGetACP")

    def test_two_step_apply_preserves_fieldparse_and_func_bounds(self):
        # P0: names+comments first, then functions+types later must not leak bounds or clobber FieldParse edits.
        self.run_import("s1", apply_names=True, apply_comments=True, apply_functions=False, apply_types=False)
        self.run_import("s2", apply_names=False, apply_comments=False, apply_functions=True, apply_types=True)
        doc_clean, _ = self.export("s2_clean")
        self.assertEqual(doc_clean["boundaries"], [])
        self.db.types["FieldParse"] = "struct FieldParse { const char *token; void *parse; void *userData; int off; };"
        self.run_import("s3", apply_names=True, apply_comments=True, apply_functions=False, apply_types=False)
        doc_edit, _ = self.export("s3_edit")
        self.assertEqual([t["name"] for t in doc_edit["types"]], ["FieldParse"])

    def test_strict_apply_cli_arguments(self):
        mod = self.importer("cli_strict")
        for bad_argv in (["imp.py", "--apply="], ["imp.py", "--apply", "names"], ["imp.py", "--bogus"]):
            self.db.argv[:] = bad_argv
            with self.assertRaises(mod.KitError):
                self.call(mod, "script_apply_args")
        self.db.argv[:] = ["imp.py", "--apply=all"]
        res = self.call(mod, "script_apply_args")
        self.assertTrue(all(res.values()))

    def test_md5_fallback_when_sha256_missing(self):
        mod = self.importer("md5")
        self.db.sha = b""
        self.db.md5 = bytes.fromhex(X.RETAIL_MD5)
        meta = {"retail_sha256": X.RETAIL_SHA256, "retail_md5": X.RETAIL_MD5}
        self.assertTrue(self.call(mod, "verify_input", meta))
        self.db.md5 = b"\x11" * 16
        self.assertFalse(self.call(mod, "verify_input", meta))

    def test_assign_obj_and_source_single_and_where_am_i(self):
        self.db.batch = 0
        mod, _ = self.run_explorer("assign1")
        # Assign .obj on a function inside Beta (cursor inside function snaps to func start 0x1040)
        self.db.screen = BASE + 0x1044
        res = self.call(mod, "assign_object", "O00001000", note="belongs to Alpha")
        self.assertEqual(res, ["0x00001040"])
        # Also assign a .h header file on the same RVA — must preserve .obj and classify as header
        res2 = self.call(mod, "assign_source_file", r"include\Common\Thing.h")
        self.assertEqual(res2, ["0x00001040"])
        # Assign a .cpp source file on a data item (0x2100) — kind=data, source_kind=source
        self.db.screen = BASE + 0x2100
        res3 = self.call(mod, "assign_source_file", "src/Code/GameEngine/A/Alpha.cpp", note="global flag")
        self.assertEqual(res3, ["0x00002100"])
        # Anterior visual markers exist
        prev_fn = [self.db.extra[(BASE + 0x1040, 1000 + i)] for i in range(5) if (BASE + 0x1040, 1000 + i) in self.db.extra]
        self.assertTrue(any(l.startswith("; [BFME2-ASSIGN] obj=O00001000  src=include/Common/Thing.h (header)") for l in prev_fn))
        # Where am I surfaces the user assignment without writing anything
        before = self.db.snapshot()
        text, _url = self.call(mod, "describe", 0x1040)
        self.assertIn("assigned obj=O00001000  src=include/Common/Thing.h (header)  note=belongs to Alpha", text)
        self.assertEqual(self.db.snapshot(), before)
        # Export works even though Apply was NEVER run, and never leaks pre-existing IDB names
        doc, _ = self.export("assign1_exp")
        self.assertEqual(doc["renames"], [])
        self.assertEqual(doc["prototypes"], [])
        self.assertEqual(doc["types"], [])
        self.assertEqual(doc["assignments"], [
            {"kind": "code", "note": "belongs to Alpha", "object": "O00001000",
             "prev_object": "O00001040", "prev_source_file": "Code/Libraries/Source/WWVegas/Beta.cpp",
             "rva": "0x00001040", "source": "human", "source_file": "include/Common/Thing.h",
             "source_kind": "header"},
            {"kind": "data", "note": "global flag", "prev_object": "", "prev_source_file": "",
             "rva": "0x00002100", "source": "human", "source_file": "src/Code/GameEngine/A/Alpha.cpp",
             "source_kind": "source"},
        ])

    def test_assign_range_selection(self):
        self.db.batch = 0
        mod, _ = self.run_explorer("assign_rng")
        # Range covering 0x1000 (func), 0x1010 (ledger code), 0x1020 (ledger code), 0x1040 (func)
        self.db.range_sel = (BASE + 0x1000, BASE + 0x1041)
        res = self.call(mod, "assign_object", "CombinedUnit.obj", note="contiguous block")
        self.assertEqual(res, ["0x00001000", "0x00001010", "0x00001020", "0x00001040"])
        self.db.range_sel = None
        doc, _ = self.export("assign_rng_exp")
        self.assertEqual([a["rva"] for a in doc["assignments"]],
                         ["0x00001000", "0x00001010", "0x00001020", "0x00001040"])
        self.assertTrue(all(a["object"] == "CombinedUnit.obj" for a in doc["assignments"]))

    def test_assign_overwrite_clear_and_scrub(self):
        self.db.batch = 0
        mod, _ = self.run_explorer("assign_clr")
        self.db.screen = BASE + 0x1040
        self.call(mod, "assign_object", "O00001000")
        self.call(mod, "assign_source_file", "include/Common/InlineHelper.inl",
                  note="00 11 22 33 44 55 66 77 88 99")
        # Overwrite .obj with a brand-new name
        self.call(mod, "assign_object", "BrandNew.obj")
        doc1, _ = self.export("clr_1")
        self.assertEqual(doc1["assignments"][0]["object"], "BrandNew.obj")
        self.assertEqual(doc1["assignments"][0]["source_kind"], "header")
        # Hex-dump line in note was scrubbed completely by export_findings
        self.assertNotIn("note", doc1["assignments"][0])
        self.assertEqual(doc1["scrubbed"], {"assignments": 1})
        # Multi-line note in state keeps clean lines and drops disassembly lines
        st = self.state()
        st["assignments"]["0x00001040"]["note"] = "clean note\nmov eax, dword ptr [ecx+4]"
        self.put_state(st)
        doc1b, _ = self.export("clr_1b")
        self.assertEqual(doc1b["assignments"][0]["note"], "clean note")
        self.assertEqual(doc1b["scrubbed"], {"assignments": 1})
        # Clear .obj with empty string — source_file must remain
        self.call(mod, "assign_object", "")
        doc2, _ = self.export("clr_2")
        self.assertNotIn("object", doc2["assignments"][0])
        self.assertEqual(doc2["assignments"][0]["source_file"], "include/Common/InlineHelper.inl")
        # Clear source_file explicitly — entire entry and anterior marker are removed
        self.call(mod, "assign_source_file", "", clear=True)
        doc3, _ = self.export("clr_3")
        self.assertEqual(doc3["assignments"], [])
        self.assertFalse(any(v.startswith("; [BFME2-ASSIGN]") for v in self.db.extra.values()))

    def test_assign_syncs_folder_and_survives_reapply(self):
        self.run_import("sync1")
        self.db.batch = 0
        mod, _ = self.run_explorer("sync_ui")
        # 0x1040 starts in Beta's folder; assigning to O00001000 moves it to Alpha's folder
        self.db.screen = BASE + 0x1040
        self.call(mod, "assign_object", "O00001000")
        alpha_folder = "/BFME2/text/0000-0099/0000 O00001000 Alpha.cpp"
        self.assertEqual(self.db.entry_dir[BASE + 0x1040], alpha_folder)
        # Export records it in assignments without duplicating it in moves
        doc, _ = self.export("sync_exp1")
        self.assertEqual(doc["moves"], [])
        self.assertEqual(len(doc["assignments"]), 1)
        self.assertEqual(doc["assignments"][0]["object"], "O00001000")
        # Also assign 0x1000 to a brand-new .obj not in kit.obj
        self.db.screen = BASE + 0x1000
        self.call(mod, "assign_object", "CustomSplit.obj")
        # Re-running Apply (including Folders and Banners) must preserve BOTH folder and anterior marker
        self.run_import("sync2")
        self.assertEqual(self.db.entry_dir[BASE + 0x1040], alpha_folder)
        prev_1040 = [self.db.extra[(BASE + 0x1040, 1000 + i)] for i in range(20)
                     if (BASE + 0x1040, 1000 + i) in self.db.extra]
        self.assertTrue(any(l.startswith("; [BFME2-ASSIGN] obj=O00001000") for l in prev_1040))

    def test_assign_dialogs_and_hash_guard(self):
        self.db.batch = 0
        mod, _ = self.run_explorer("dlg_assign")
        self.db.screen = BASE + 0x1040
        # 1) Assign .obj via quick-pick dropdown (index 1 = nearby object)
        self.db.form_ok = 1
        self.db.form_bits = 0
        self.db.form_pick_sel = 1
        self.db.form_values = {"note": "picked from dropdown"}
        res = self.call(mod, "assign_obj_from_menu")
        self.assertEqual(res, ["0x00001040"])
        # 2) Assign .obj via Browse modal chooser (index 0 -> O00001000)
        self.db.form_pick_sel = None
        self.db.form_click_browse = True
        self.db.modal_choice = 0
        self.db.form_values = {}
        res2 = self.call(mod, "assign_obj_from_menu")
        self.assertEqual(res2, ["0x00001040"])
        self.assertEqual(self.state()["assignments"]["0x00001040"]["object"], "O00001000")
        # 3) Assign source file with explicit header override (fkind=2)
        self.db.form_click_browse = False
        self.db.form_values = {"target": "include/Common/CustomHeader", "fkind": 2, "note": "inline"}
        res3 = self.call(mod, "assign_src_from_menu")
        self.assertEqual(res3, ["0x00001040"])
        a = self.state()["assignments"]["0x00001040"]
        self.assertEqual((a["source_file"], a["source_kind"]), ("include/Common/CustomHeader", "header"))
        # 4) Cancel leaves state untouched
        snap = self.db.snapshot()
        self.db.form_ok = 0
        self.assertIsNone(self.call(mod, "assign_obj_from_menu"))
        self.assertIsNone(self.call(mod, "assign_src_from_menu"))
        self.assertEqual(self.db.snapshot(), snap)
        # 5) Clear via checkbox
        self.db.form_ok = 1
        self.db.form_bits = 1
        self.db.form_values = {}
        self.call(mod, "assign_obj_from_menu")
        self.assertNotIn("object", self.state()["assignments"]["0x00001040"])
        # 6) Switching DB hash mid-session refuses writes
        self.db.sha = b"\x00" * 32
        snap2 = self.db.snapshot()
        self.assertIsNone(self.call(mod, "assign_object", "Nope.obj"))
        self.assertIsNone(self.call(mod, "assign_source_file", "src/Nope.cpp"))
        self.assertEqual(self.db.snapshot(), snap2)


if __name__ == "__main__":
    unittest.main()
