"""In-memory SQLite, a tiny Git commit and synthetic x86 COFF. No compiler or retail inputs."""
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import link_index as index


A, B = "src/Group/a.cpp", "src/b.c"
FIRST, DUP, MISSING, HELPER = (f"?{s}@@YAXXZ" for s in ("First", "Dup", "Missing", "Helper"))
LIB = "__imp__Library@0"


def coff(symbols, refs, flags=0x20):
    strings, table = bytearray(), bytearray()
    for name, offset in symbols:
        field = struct.pack("<II", 0, 4 + len(strings))
        strings.extend(name.encode() + b"\0")
        defined = offset is not None
        table.extend(struct.pack("<8sIhHBB", field, offset or 0, defined, 0x20 if defined else 0, 2, 0))
    rel = b"".join(struct.pack("<IIH", offset, target, 20 if flags & 0x20 else 6) for offset, target in refs)
    header = struct.pack("<HHIIIHH", 0x14C, 1, 0, 76 + len(rel), len(symbols), 0, 0)
    section = struct.pack("<8sIIIIIIHHI", b".text" if flags & 0x20 else b".data",
                          0, 0, 16, 60, 76, 0, len(refs), 0, flags)
    return header + section + bytes(16) + rel + table + struct.pack("<I", 4 + len(strings)) + strings


def sha(data):
    return hashlib.sha256(data).hexdigest()


class LinkIndexTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.objects = self.repo / "out" / "obj"
        self.objects.mkdir(parents=True)
        objects = {A: coff([(FIRST, 0), (DUP, 8), (MISSING, None), (LIB, None), (HELPER, None)],
                           [(0, 2), (4, 1), (8, 2)]),
                   B: coff([(HELPER, 0), (DUP, 8), (MISSING, None)], [])}
        for tu, data in objects.items():
            self.write(tu, tu.encode())
            obj = self.objects / (tu.replace("/", "_") + ".obj")
            obj.write_bytes(data)
            record = dict(source_sha256=sha(tu.encode()), object_sha256=sha(data), compiler_contract=sha(data[:20]),
                          headers={"/job/include/a.h": sha(b"h")})
            obj.with_suffix(".obj.compile.json").write_text(json.dumps(record))
        self.write("include/a.h", b"h")
        self.write(index.LIBRARIES, ("# names\n" + LIB + "\n").encode())
        ledger = dict(objects=[dict(tu=A, object_id="a"), dict(tu=B, object_id="b")],
                      rows=[dict(object="a", role="owned", rva="0x10", name="primary", accepted_names=[FIRST]),
                            dict(object="a", role="owned", rva="0x20", name=DUP),
                            dict(object="a", role="comdat", rva="0x30", name=DUP)])
        self.write(index.LEDGER, json.dumps(ledger).encode())
        self.git("init", "-q")
        self.git("add", "src", "include", "config", "ci")
        self.git("commit", "-qm", "synthetic")
        self.rev = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t",
                               "-c", "core.autocrlf=false", *args], check=True, capture_output=True,
                              text=True).stdout.strip()

    def write(self, file, data):
        path = self.repo / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def build(self):
        return index.build(self.db, self.repo, self.rev, self.objects.parent)

    def test_exact_census_and_references(self):
        self.db.execute("BEGIN")
        self.write(A, b"dirty worktree ignored")
        summary = self.build()
        self.assertEqual((summary["pair"], summary["duplicate_names"]), ([2, 3], [DUP]))
        self.assertEqual(summary["revision"], self.rev)
        miss = index.lookup(self.db, MISSING)
        self.assertTrue(miss["missing"])
        self.assertEqual([c["tu"] for c in miss["callers"]], [A, B])
        self.assertEqual([(r["tu"], r["caller_symbol"], r["caller_rva"]) for r in miss["references"]],
                         [(A, FIRST, "0x00000010"), (A, DUP, None)])
        self.assertFalse(index.lookup(self.db, MISSING.lower())["found"])
        dup = index.lookup(self.db, DUP, 1)
        self.assertTrue(dup["duplicate"] and dup["emitted"] and dup["truncated"])
        self.assertEqual((dup["provider_count"], len(dup["providers"])), (2, 1))
        self.assertEqual((dup["callers"], dup["reference_count"]), ([], 1))
        self.assertEqual(index.lookup(self.db, HELPER)["providers"][0]["tu"], B)
        lib = index.lookup(self.db, LIB)
        self.assertEqual((lib["library_providers"], lib["references"]), ([index.LIBRARIES], []))
        self.db.rollback()
        self.assertIsNone(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='link_symbols'").fetchone())

    def test_data_and_ambiguous_starts_have_no_caller(self):
        for data in (coff([(FIRST, 0), (MISSING, None)], [(0, 1)], flags=0x40),
                     coff([(FIRST, 0), (HELPER, 0), (MISSING, None)], [(0, 2)])):
            site, = index._references(data, {FIRST: "0x00000010"})
            self.assertEqual((site[0], *site[-2:]), (MISSING, None, None))

    def test_casefolded_project_paths_and_sdk_includes(self):
        entries = {"include/a.h": None, "src/Group/b.h": None}
        external, dependencies = {}, {}
        headers = dict.fromkeys(("C:/job/Include/a.h", "include/A.H", "SRC/GROUP/B.H"), sha(b"h"))
        sdk = dict.fromkeys(("C:/Vc7/PlatformSDK/Include/Windows.h", "C:/vendor/lib/Include/a.h",
                             "Z:/opt/boat-compiler/tools/dx/Include/d3d9.h",
                             "C:/Microsoft DirectX SDK (August 2005)/Include/d3d9.h"), sha(b"sdk"))
        index._validate_headers({**headers, **sdk}, entries, lambda p: sha(b"h"), external, dependencies)
        self.assertEqual(external, sdk)
        self.assertEqual(dependencies, {**dict.fromkeys(entries, sha(b"h")), **sdk})
        for path, error in (("C:/job/Include/a.h", "stale"), ("C:/job/SRC/missing.h", "untracked"),
                            ("C:/sdk/job/Include/a.h", "stale"), ("C:/job/Include/vendor/a.h", "untracked")):
            with self.assertRaisesRegex(ValueError, error):
                index._validate_headers({path: sha(b"old")}, entries, lambda p: sha(b"h"), {})
        entries["src/nested/include/a.h"] = None
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            index._validate_headers({"src/NESTED/Include/a.h": sha(b"h")}, entries, lambda p: sha(b"h"), {})
        entries["include/A.H"] = None
        for path in ("C:/job/Include/a.h", "include/a.h"):
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                index._validate_headers({path: sha(b"h")}, entries, lambda p: sha(b"h"), {})

    def test_refuse_bad_pairs_or_incomplete_source_set(self):
        file = self.objects / "src_b.c.obj.compile.json"
        record = json.loads(file.read_bytes())
        for change in (dict(object_sha256="0" * 64), dict(source_sha256=sha(A.encode())),
                       dict(headers={"/job/include/a.h": sha(b"stale")}), dict(revision="f" * 40)):
            file.write_text(json.dumps({**record, **change}))
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.build()
        file.unlink()
        with self.assertRaisesRegex(ValueError, "receipt"):
            self.build()
        (self.objects / "src_b.c.obj").unlink()
        with self.assertRaisesRegex(ValueError, "missing 1 objects"):
            self.build()

    def test_shard_identity(self):
        root = self.objects.parent
        (root / "judge.jsonl").write_text("".join(json.dumps(dict(tu=tu)) + "\n" for tu in (A, B)))
        info = dict(sha=self.rev, shard=0, shards=1, files=2, compiled=2, compile_errors=0)
        (root / "shard.json").write_text(json.dumps(info))
        self.assertEqual(self.build()["shards"], 1)
        (root / "shard.json").write_text(json.dumps(dict(info, sha="f" * 40)))
        with self.assertRaisesRegex(ValueError, "shard"):
            self.build()
        (root / "shard.json").write_text(json.dumps(dict(info, shards=2)))
        with self.assertRaisesRegex(ValueError, "shard"):
            self.build()

    def _selection_coff(self, sections):
        """Multi-section x86 COFF with optional COMDAT aux selection, common and abs defs."""
        strings, table, hdrs, raw = bytearray(), bytearray(), bytearray(), bytearray()

        def add_sym(name, section, storage=2, value=0, aux=b""):
            field = struct.pack("<II", 0, 4 + len(strings))
            strings.extend(name.encode() + b"\0")
            table.extend(struct.pack("<8sIhHBB", field, value, section, 0, storage, bool(aux)))
            table.extend(aux)

        sec_defs = [s for s in sections if s["kind"] not in ("common", "abs")]
        data_start = 20 + 40 * len(sec_defs)
        for idx, spec in enumerate(sec_defs, 1):
            flags = spec.get("flags", 0x20) | (0x1000 if spec.get("comdat") else 0)
            off = data_start + len(raw)
            raw.extend(bytes(16))
            hdrs.extend(struct.pack("<8sIIIIIIHHI", b".text", 0, 0, 16, off, 0, 0, 0, 0, flags))
            if spec.get("selection") is not None:
                add_sym(".text", idx, 3, aux=struct.pack("<IHHIHB3x", 16, 0, 0, 0, 0, spec["selection"]))
            for name in spec["defs"]:
                add_sym(name, idx)
        for spec in sections:
            if spec["kind"] == "common":
                for name in spec["defs"]:
                    add_sym(name, 0, value=8)
            elif spec["kind"] == "abs":
                for name in spec["defs"]:
                    add_sym(name, -1)
        header = struct.pack("<HHIIIHH", 0x14C, len(sec_defs), 0, data_start + len(raw), len(table) // 18, 0, 0)
        return header + hdrs + raw + table + struct.pack("<I", 4 + len(strings)) + strings

    def _put_obj(self, tu, data):
        obj = self.objects / (tu.replace("/", "_") + ".obj")
        obj.write_bytes(data)
        record = dict(source_sha256=sha((self.repo / tu).read_bytes()), object_sha256=sha(data),
                      compiler_contract=sha(b"contract"), headers={"/job/include/a.h": sha(b"h")})
        obj.with_suffix(".obj.compile.json").write_text(json.dumps(record))

    def test_provider_selection_strength_and_legacy_db_reads(self):
        self._put_obj(A, self._selection_coff([
            dict(kind="code", defs=["Strong"], comdat=False),
            dict(kind="code", defs=["Nodup"], comdat=True, selection=1),
            dict(kind="code", defs=["Any"], comdat=True, selection=2),
            dict(kind="code", defs=["Largest"], comdat=True, selection=6),
            dict(kind="code", defs=["NoAux"], comdat=True, selection=None),
            dict(kind="common", defs=["Common"]),
            dict(kind="abs", defs=["Abs"]),
        ]))
        self._put_obj(B, self._selection_coff([
            dict(kind="code", defs=["Nodup"], comdat=True, selection=1),
            dict(kind="code", defs=["Any"], comdat=True, selection=2),
            dict(kind="code", defs=["Largest"], comdat=True, selection=6),
            dict(kind="common", defs=["Common"]),
        ]))
        summary = self.build()
        self.assertEqual(summary["duplicate_names"], ["Nodup"])
        expected = {
            "Strong": (0, None, "strong", False),
            "Nodup": (1, 1, "strong", True),
            "Any": (1, 2, "mergeable", False),
            "Largest": (1, 6, "mergeable", False),
            "NoAux": (1, None, "mergeable", False),
            "Common": (0, None, "mergeable", False),
            "Abs": (0, None, "strong", False),
        }
        preloaded = index.preload(self.db, set(expected), limit=30)
        for sym, (comdat, sel, strength, dup) in expected.items():
            live = index.lookup(self.db, sym, limit=30)
            self.assertEqual(live["duplicate"], dup, sym)
            p = live["providers"][0]
            self.assertEqual((p["comdat"], p["selection"], p["strength"]), (comdat, sel, strength), sym)
            self.assertEqual(json.dumps(preloaded(sym), separators=(",", ":")),
                             json.dumps(live, separators=(",", ":")), sym)

        # Simulate a legacy v5 DB without link_provider_selection: exact old JSON, no guessing.
        self.db.execute("DROP TABLE link_provider_selection")
        legacy_preloaded = index.preload(self.db, set(expected), limit=30)
        for sym, (comdat, _sel, _strength, _dup) in expected.items():
            live = index.lookup(self.db, sym, limit=30)
            p = live["providers"][0]
            self.assertEqual(set(p.keys()), {"tu", "kind", "comdat", "section"}, sym)
            self.assertEqual(p["comdat"], comdat, sym)
            self.assertEqual(json.dumps(legacy_preloaded(sym), separators=(",", ":")),
                             json.dumps(live, separators=(",", ":")), sym)

    def test_navigator_prepared_live_and_legacy_v5_db_reads(self):
        import navigate
        import navigator_index as nav_index

        rev = "d" * 40
        db_path = self.repo / "nav.db"
        self._put_obj(A, self._selection_coff([
            dict(kind="code", defs=["Nodup"], comdat=True, selection=1),
            dict(kind="code", defs=["Any"], comdat=True, selection=2),
            dict(kind="common", defs=["Common"]),
        ]))
        self._put_obj(B, self._selection_coff([
            dict(kind="code", defs=["Any"], comdat=True, selection=2),
        ]))
        conn = sqlite3.connect(db_path)
        try:
            conn.executescript("PRAGMA application_id=0x42464D45;" + nav_index.SCHEMA)
            with conn:
                conn.execute(
                    "INSERT INTO functions(rva,role,name,size,tu) VALUES (0x1000,'owned','Nodup',16,?)", (A,))
                conn.execute("INSERT INTO names VALUES ('Nodup', 0x1000, 'void Nodup()')")
                link_meta = index.build(conn, self.repo, self.rev, self.objects.parent)
                meta = dict(schema=nav_index.VERSION, revision=rev, checker=None,
                            hosted_verified=False, measured=0, link=link_meta)
                meta["prepared"] = navigate.render_owned(conn, meta)
                conn.execute("INSERT INTO metadata VALUES (?)", (json.dumps(meta),))
        finally:
            conn.close()

        nav = navigate.Navigator(db_path, rev)
        self.addCleanup(nav.close)
        self.assertTrue(nav.prepared)
        prep_resp = json.loads(nav.response({"revision": rev, "query": "0x1000"}))
        nav.prepared = False
        live_resp = json.loads(nav.response({"revision": rev, "query": "0x1000"}))
        self.assertEqual(prep_resp, live_resp)
        self.assertEqual(live_resp["function"]["primary_symbol"]["providers"][0],
                         {"tu": A, "kind": "code", "comdat": 1, "section": 1,
                          "selection": 1, "strength": "strong"})
        self.assertEqual(nav.find("link:Common")["link"]["providers"][0],
                         {"tu": A, "kind": "common", "comdat": 0, "section": 0,
                          "selection": None, "strength": "mergeable"})
        # Verify indexed query plans (no SCAN) on link: queries.
        stmts = []
        nav.db.set_trace_callback(stmts.append)
        try:
            nav.find("link:Any")
        finally:
            nav.db.set_trace_callback(None)
        for sql in stmts:
            plan = [r[3] for r in nav.db.execute("EXPLAIN QUERY PLAN " + sql)]
            self.assertFalse(any(step.startswith("SCAN ") for step in plan), (sql, plan))
        nav.close()

        # Downgrade the DB to an old v5 DB (no link_provider_selection, stale renderer).
        conn = sqlite3.connect(db_path)
        try:
            with conn:
                conn.execute("DROP TABLE link_provider_selection")
                old_meta = json.loads(conn.execute("SELECT record FROM metadata").fetchone()[0])
                old_meta["prepared"]["renderer"] = "legacy-renderer"
                conn.execute("UPDATE metadata SET record=?", (json.dumps(old_meta),))
        finally:
            conn.close()
        legacy = navigate.Navigator(db_path, rev)
        self.addCleanup(legacy.close)
        self.assertFalse(legacy.prepared)
        self.assertEqual(legacy.find("0x1000")["function"]["primary_symbol"]["providers"][0],
                         {"tu": A, "kind": "code", "comdat": 1, "section": 1})
        self.assertEqual(legacy.find("link:Any")["link"]["providers"][0],
                         {"tu": A, "kind": "code", "comdat": 1, "section": 2})


if __name__ == "__main__":
    unittest.main()
