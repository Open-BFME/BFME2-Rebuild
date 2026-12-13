"""Synthetic Git trees only. No runner, Wine, compiler, or retail inputs."""
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import expected_rows as checker


SNAPSHOT = "e" * 64
OBJECT = "retained:one"
TU = "src/Group/A.cpp"
SIDE = "expected/Group/A.cpp.json"


def row(rva, role, owner=OBJECT):
    # object_id records provenance. Only object binds this row to the TU.
    return dict(rva=hex(rva), size=4, role=role, section=".text", object=owner,
                object_id="unknown", name=f"symbol{rva}", accepted_names=[f"symbol{rva}"],
                evidence="ledger", parent=None)


def serialized(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


class ExpectedRowsTests(unittest.TestCase):
    def git(self, *args, data=None):
        return subprocess.run([*self.client.command, "-c", "core.autocrlf=false", *args],
                              env=self.client.env, input=data, capture_output=True, check=True).stdout

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = Path(scratch.name)
        self.client = checker.Git(self.repo)
        self.git("init", "-q")
        self.roles = checker.emitted_roles()
        self.wanted = [row(8 * i, role) for i, role in enumerate(sorted(self.roles), 1)]
        self.ledger = dict(snapshot=SNAPSHOT,
                           objects=[dict(object_id=OBJECT, tu=TU), dict(object_id="two", tu="src/b.c"),
                                    dict(object_id="lib", tu=None, seedable=False)],
                           rows=[row(1, "owned"), row(2, "padding", ""), row(3, "owned", "two"),
                                 row(4, "comdat", "lib"), row(5, "jumptable"), *reversed(self.wanted)])
        self.side = dict(snapshot=SNAPSHOT, object=OBJECT, rows=deepcopy(self.wanted))
        self.empty = dict(snapshot=SNAPSHOT, object="two", rows=[])

    def write(self, path, data):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def tree(self, *, side_data=None):
        self.write(TU, b"// synthetic\n")
        self.write("src/b.c", b"// synthetic\n")
        self.write("config/map.json", serialized(self.ledger))
        self.write(SIDE, side_data if side_data is not None else serialized(self.side))
        self.write("expected/b.c.json", serialized(self.empty))
        self.write("expected/Group/A.cpp.neighbours.json", b"ignored\n")
        self.git("add", ".")
        return self.git("write-tree").decode().strip()

    def invoke(self, tree, *args):
        diagnostics = io.StringIO()
        output = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with output, redirect_stdout(output), redirect_stderr(diagnostics):
            status = checker.main(["--repo", str(self.repo), "--rev", tree, *args])
            output.flush()
            return status, output.buffer.getvalue(), diagnostics.getvalue()

    def refused(self, tree, message):
        status, data, diagnostics = self.invoke(tree, "--patch")
        self.assertEqual((status, data), (2, b""), diagnostics)
        self.assertIn(message, diagnostics)

    def test_literal_judge_roles_only(self):
        self.assertEqual(self.roles, {"comdat", "icf_fold", "ehhandler", "funclet", "unwind",
                                      "initializer", "terminator", "thunk", "import_thunk"})
        path = self.repo / "fake_judge.py"
        path.write_text("raise AssertionError()\nEMITTED = {'future'}", encoding="utf-8")
        self.assertEqual(checker.emitted_roles(path), {"future"})
        for source in ("", "EMITTED = make_roles()", "EMITTED = {'a'}\nEMITTED = {'b'}",
                       "EMITTED = {1}", "EMITTED = {compute()}"):
            path.write_text(source, encoding="utf-8")
            with self.subTest(source=source), self.assertRaises(ValueError):
                checker.emitted_roles(path)

    def test_clean_numeric_order_all_emitted_and_empty(self):
        tree = self.tree()
        self.write(SIDE, b"worktree is not the requested tree")
        for args in ((), ("--patch",)):
            status, data, diagnostics = self.invoke(tree, *args)
            self.assertEqual((status, data), (0, b""), diagnostics)
            self.assertIn("2 sidecars, 9 emitted rows", diagnostics)

    def test_patch_is_portable_and_changes_only_stale_fields(self):
        original = self.side["rows"][0]
        self.side["rows"][0] = dict(reversed(list(original.items())))
        self.side["rows"][1]["evidence"] = self.wanted[1]["evidence"] = "caf\u00e9"
        expected = serialized(self.side)
        self.side["rows"][0].update(name="stale", accepted_names=["old"])
        before = serialized(self.side)
        tree = self.tree()
        status, data, diagnostics = self.invoke(tree)
        self.assertEqual((status, data), (1, b""), diagnostics)
        self.assertIn(SIDE, diagnostics)
        status, patch, diagnostics = self.invoke(tree, "--patch")
        self.assertEqual(status, 0, diagnostics)
        self.assertEqual(self.invoke(tree, "--patch")[1], patch)
        self.assertEqual(patch.count(b"diff --git "), 1)
        self.assertIn(f"--- a/{SIDE}\n+++ b/{SIDE}\n".encode(), patch)
        self.assertEqual(self.git("write-tree").strip().decode(), tree)
        self.git("apply", "--cached", "--check", "-", data=patch)
        self.git("apply", "--cached", "-", data=patch)
        self.assertEqual(self.git("diff", "--cached", "--name-only", tree).decode().splitlines(), [SIDE])
        self.assertEqual(self.git("show", ":" + SIDE), expected)
        self.assertEqual((self.repo / SIDE).read_bytes(), before)
        after = self.git("write-tree").decode().strip()
        self.assertEqual(self.invoke(after, "--patch")[:2], (0, b""))

    def test_order_only_patch_with_crlf_and_no_final_newline(self):
        expected = serialized(self.side).rstrip(b"\n").replace(b"\n", b"\r\n")
        self.side["rows"].reverse()
        tree = self.tree(side_data=serialized(self.side).rstrip(b"\n").replace(b"\n", b"\r\n"))
        status, patch, diagnostics = self.invoke(tree, "--patch")
        self.assertEqual(status, 0, diagnostics)
        self.assertIn("row order", diagnostics)
        self.git("apply", "--cached", "--whitespace=nowarn", "-", data=patch)
        self.assertEqual(self.git("show", ":" + SIDE), expected)

    def test_no_partial_patch_if_later_sidecar_is_foreign(self):
        self.side["rows"][0]["name"] = "stale"
        self.empty["object"] = OBJECT
        self.refused(self.tree(), "foreign object")

    def test_object_contract(self):
        for obj in (None, [], {}, {"tu": TU}, {"object_id": OBJECT}, {"object_id": "", "tu": TU},
                    {"object_id": 1, "tu": TU}, {"object_id": "two", "tu": TU},
                    {"object_id": OBJECT, "tu": TU, "seedable": "false"},
                    {"object_id": OBJECT, "tu": "src/b.c"}, {"object_id": OBJECT, "tu": None}):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                checker.ledger_index(dict(self.ledger, objects=[obj, self.ledger["objects"][1]]))
        self.ledger["objects"].pop(0)
        self.refused(self.tree(), "exactly one object")

    def test_malformed_map_cannot_produce_an_empty_success(self):
        for fields in ({"snapshot": None}, {"objects": []}, {"rows": []}, {"rows": {}},
                       {"rows": [{}]}, {"rows": [dict(self.wanted[0], accepted_names=None)]}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                checker.ledger_index(dict(self.ledger, **fields))

    def test_unsafe_paths_and_case_aliases(self):
        for tu in ("src/../A.cpp", "src//A.cpp", "src/./A.cpp", "src/X\\A.cpp", "/src/X.cpp",
                   "src/.git/X.cpp", "src/nul.c", "src/X.cpp:stream.cpp", "src/X. /A.cpp",
                   "src/X\nY.cpp", "src/B.C", "elsewhere/X.cpp", "src/file.h"):
            with self.subTest(tu=tu), self.assertRaises(ValueError):
                self.ledger["objects"][0]["tu"] = tu
                checker.ledger_index(self.ledger)

    def test_missing_sources_or_sidecars_and_nonregular_files(self):
        tree = self.tree()
        for path, message in ((TU, "missing sources"), (SIDE, "missing sidecars"),
                              ("config/map.json", "missing or not a regular file")):
            with self.subTest(path=path):
                self.git("read-tree", tree)
                self.git("update-index", "--force-remove", "--", path)
                self.refused(self.git("write-tree").decode().strip(), message)
        self.git("read-tree", tree)
        link = self.git("hash-object", "-w", "--stdin", data=b"../../secret").decode().strip()
        self.git("update-index", "--cacheinfo", "120000", link, SIDE)
        self.refused(self.git("write-tree").decode().strip(), "not a regular Git file")

    def test_missing_map_rows_even_for_empty_sidecar(self):
        self.ledger["rows"] = [r for r in self.ledger["rows"] if r["object"] != "two"]
        self.refused(self.tree(), "missing map rows")

    def test_absent_pair_cannot_drop_a_mapped_tu(self):
        self.ledger["objects"].append(dict(object_id="three", tu="src/c.cpp", seedable=True))
        self.refused(self.tree(), "mapped TUs missing")

    def test_duplicate_numeric_rvas_cannot_hide_behind_the_index(self):
        duplicate = dict(self.wanted[0], rva="0x00000008")
        self.ledger["rows"].append(dict(duplicate, object="two", role="owned"))
        self.refused(self.tree(), "duplicate map RVA")
        self.ledger["rows"].pop()
        self.side["rows"].append(duplicate)
        self.refused(self.tree(), "duplicate sidecar RVA")

    def test_missing_extra_and_foreign_rows(self):
        self.side["rows"].pop()
        self.refused(self.tree(), "missing or extra")
        self.side["rows"] = self.wanted + [row(1, "owned")]
        self.refused(self.tree(), "missing or extra")
        self.side["rows"] = [dict(self.wanted[0], object="two"), *self.wanted[1:]]
        self.refused(self.tree(), "foreign row")

    def test_invalid_metadata_or_row_structure(self):
        for fields in ({"object": "two"}, {"snapshot": "0" * 64}, {"rows": None},
                       {"extra": "retain me"}, {"rows": [None]}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                checker.check_side(serialized(dict(self.side, **fields)), SNAPSHOT, OBJECT, self.wanted)
        for fields in ({"role": "owned"}, {"size": 2}, {"size": True}, {"object_id": "two"},
                       {"parent": "0x40"}, {"extra": "private"}, {"name": 1}, {"accepted_names": "a"},
                       {"accepted_names": [None]}, {"rva": " 0x8"}, {"role": None},
                       {"evidence": {"manual": "retain me"}}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                side = deepcopy(self.side)
                side["rows"][0].update(fields)
                checker.check_side(serialized(side), SNAPSHOT, OBJECT, self.wanted)

    def test_bad_json_or_lossy_serialization(self):
        for raw in (b"[]", b"{", b"\xff", b'{"rows":[],"rows":[]}', b'{"k":{"x":0,"x":0}}',
                    b'{"value":NaN}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                checker.document(raw)
        self.side["rows"][0]["name"] = "stale"
        self.refused(self.tree(side_data=b"  " + serialized(self.side)), "round-trip")


if __name__ == "__main__":
    unittest.main()
