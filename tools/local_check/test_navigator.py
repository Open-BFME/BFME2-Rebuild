"""Small contracts for revision-bound, ready-to-search diagnostics."""
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import navigate
import navigator_index as index


class NavigationTests(unittest.TestCase):
    revision = "e" * 40
    checker = "f" * 64
    tu = "src/Measure.cpp"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "lookup.db"
        self.meta = dict(schema=index.VERSION, revision=self.revision,
                         checker=self.checker, measured=1, hosted_verified=False)
        db = sqlite3.connect(self.db)
        try:
            db.executescript("PRAGMA application_id=0x42464D45;" + index.SCHEMA)
            with db:
                db.execute("""INSERT INTO functions(rva, role, name, size, tu, line, status,
                             percent, proven, verified) VALUES(291,'owned','?Measure',17,
                             ?,4,'MATCH',100,0,0)""", (self.tu,))
                db.execute("INSERT INTO names VALUES ('?Measure',291,'Measure')")
                db.execute("INSERT INTO tokens VALUES ('measure',291)")
                db.execute("INSERT INTO sources VALUES (?, 'measure.cpp', 'a')", (self.tu,))
                db.execute("INSERT INTO impact VALUES (?, 1, ?)", (self.tu, json.dumps([self.tu])))
                self.meta["prepared"] = navigate.render_owned(db, self.meta)
                db.execute("INSERT INTO metadata VALUES (?)", (json.dumps(self.meta),))
        finally:
            db.close()

    def view(self):
        session = navigate.Navigator(self.db, self.revision, self.checker)
        self.addCleanup(session.close)
        return session

    def test_read_only_pipe_equals_join_and_keeps_unproven_match_separate(self):
        view = self.view()
        self.assertTrue(view.prepared)
        request = dict(revision=self.revision, query="0x123")
        line = view.response(request)
        self.assertNotIn(b"\n", line)
        decoded = json.loads(line)
        self.assertFalse(decoded["hosted_verified"])
        self.assertEqual(decoded["function"]["status"], "MATCH")
        self.assertIs(decoded["function"]["proven"], False)
        self.assertIs(decoded["function"]["verified"], False)
        self.assertEqual(decoded["function"]["focus_args"][3], self.revision)
        view.prepared = False
        self.assertEqual(decoded, view.answer(request))
        for q in ("symbol:?Measure", "measure", "file:Measure.cpp", "status:MATCH"):
            self.assertEqual(view.find(q)["function"], decoded["function"])
        self.assertEqual(view.find("pending:Measure.cpp")["matches"], [])
        with self.assertRaises(sqlite3.OperationalError):
            view.query("DELETE FROM functions")

    def test_explicit_pins_for_both_open_and_requests(self):
        for rev, checker in (("a"*40, None), (self.revision, "e"*64)):
            with self.assertRaises(ValueError):
                navigate.Navigator(self.db, rev, checker)
        view = self.view()
        for params in ({"revision": "d"*40}, {"checker": "b"*64},
                       {"limit": True}, {"limit": 101}, {"query": "0x124"}):
            with self.assertRaises(ValueError):
                view.response(dict(revision=self.revision, query="0x123") | params)

    def test_incorrect_payload_identity_refused_and_old_renderer_falls_back(self):
        db = sqlite3.connect(self.db)
        try:
            with db:
                db.execute("UPDATE prepared SET payload=?", (zlib.compress(b'{"rva":"0x00000124"}'),))
        finally:
            db.close()
        with self.assertRaises(ValueError):
            self.view().find("0x123")
        with patch.object(navigate, "renderer_identity", return_value="changed"):
            self.assertEqual(self.view().find("0x123")["function"]["line"], 4)

    def test_state_requires_exact_tus_rvas_revision_and_checker(self):
        source = self.db.with_suffix(".json")
        unit = dict(error=False, gate_sha256=[], proven=[], verified=False,
                    rows={"0x00000123": ["MATCH", 100]})
        state = dict(schema=1, sha=self.revision, checker=self.checker, tus={self.tu: unit})

        def bind(**changes):
            source.write_text(json.dumps(state | changes))
            return index.bind_measurements(source.parent, self.revision, source,
                                           self.checker, {291: self.tu})

        with patch.object(index, "authoritative_units", return_value=[self.tu]):
            self.assertEqual(bind(), {291: ("MATCH", 100, False, False)})
            for update in (dict(tus={}), dict(tus={self.tu: unit | {"rows": {}}}),
                           dict(sha="0"*40), dict(checker="1"*64),
                           dict(tus={self.tu: unit | {"rows": {"0x00000124": ["MATCH", 100]}}})):
                with self.assertRaises(ValueError):
                    bind(**update)

    def test_document_rejects_duplicate_keys_and_nonfinite_numbers(self):
        self.assertEqual(index.document(b'{"a":1,"b":{"c":2}}'), {"a": 1, "b": {"c": 2}})
        for bad in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}', b'[]'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                index.document(bad)

    def test_parse_workers_do_not_spawn_from_stdin_and_respect_affinity(self):
        with patch.object(sys.modules["__main__"], "__file__", "<stdin>", create=True):
            self.assertEqual(index._parse_workers(), 1)
        with patch.object(sys.modules["__main__"], "__file__", __file__, create=True), \
                patch.object(index.os, "sched_getaffinity", return_value={0, 2}, create=True):
            self.assertEqual(index._parse_workers(), 2)

    def test_literal_includes_bytes_matches_checker_parser(self):
        from precheck import ci_modules
        intake, _, _, _, protocol = ci_modules()
        samples = [
            b"",
            b'#include "Foo/Bar.h"\n#include <Baz\\Qux.h>\n',
            b'/* #include "Ignored.h" */\n#include "Real.h"\n',
            b'// #include "Ignored.h"\n#include "Real.h" // comment\n',
            b'#include MACRO_HEADER\n',
            b'??=include "Trigraph.h"\n%:include "Digraph.h"\n',
            b'#inc\\\nlude "Spliced.h"\n',
            b'#include <a//b.h>\n',
        ]
        for raw in samples:
            with self.subTest(raw=raw):
                self.assertEqual(index.literal_includes_bytes(raw),
                                 intake.literal_includes(protocol.encode(raw)))
        for raw in (b'#include MACRO_HEADER\n', b'#include <a//b.h>\n'):
            with self.subTest(unresolved=raw):
                self.assertEqual(index.literal_includes_bytes(raw), (None,))
                self.assertEqual(intake.literal_includes(protocol.encode(raw)), (None,))


if __name__ == "__main__":
    unittest.main()
