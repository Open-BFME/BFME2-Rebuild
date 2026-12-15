"""Tests for tools/local_check/verify_rename_batch.py (run: python3 -B -m unittest tools/local_check/test_verify_rename_batch.py)."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_rename_batch as vrb  # noqa: E402

DONOR = "src/unk/G0006577F.cpp"
DEST = "src/Code/Libraries/Source/WWVegas/WWLib/multilist.cpp"
PEER = "src/unk/O00070000.cpp"


def row(rva, obj, name, role="owned", **extra):
    base = {"rva": rva, "size": 16, "section": ".text", "role": role, "parent_rva": "", "fold_group": "",
            "name": name, "name_evidence": "N:ledger", "confidence": "low", "evidence": "?",
            "object_id": obj, "object_evidence": "gap-unit", "parent": None, "object": obj,
            "accepted_names": [name], "seed_tier": "B", "membership_hypothesis": "hypothesis:mm1-gap-unit"}
    base.update(extra)
    return base


def fixture():
    """The donor of the blueprint: G0006577F.cpp keeps a MISSING and a PARTIAL 34.5 row when its MATCH row moves."""
    ledger = {"objects": [{"object_id": "G0006577F", "tu": DONOR}, {"object_id": "O00065900", "tu": DEST},
                          {"object_id": "O00070000", "tu": PEER}],
              "rows": [row("0x0006577F", "G0006577F", "?Thread_Safe_Set_Flag@FastCriticalSectionClass@@QAEXXZ"),
                       row("0x000657AC", "G0006577F", "?apply@Rva000657ACDwordImmSetter@@QAEXXZ"),
                       row("0x00065815", "G0006577F", "??0GenericMultiListClass@@QAE@XZ"),
                       row("0x00065900", "O00065900", "??1GenericMultiListClass@@QAE@XZ"),
                       row("0x00070000", "O00070000", "?peer@@YAXXZ"),
                       row("0x00070100", "O00070000", "?thunk@@YAXXZ", role="thunk", parent_rva="0x00065815")]}
    state = {DONOR: {"functions": {"0x0006577F": ["MISSING", 0, False], "0x000657AC": ["PARTIAL", 34.5, False],
                                   "0x00065815": ["MATCH", 100, True]}, "verified": False},
             DEST: {"functions": {"0x00065900": ["MATCH", 100, True]}, "verified": True},
             PEER: {"functions": {"0x00070000": ["PARTIAL", 80.0, False]}, "verified": False}}
    return ledger, state


def moved(ledger, state):
    after = copy.deepcopy(ledger)
    for r in after["rows"]:
        if r["rva"] == "0x00065815":
            r["object"] = r["object_id"] = "O00065900"
            r["object_evidence"] = "X:closure"
    new = copy.deepcopy(state)
    new[DEST]["functions"]["0x00065815"] = new[DONOR]["functions"].pop("0x00065815")
    return after, new


MAPPING = {"moves": [{"rva": "0x00065815", "from": DONOR, "to": DEST}]}


def sidecars_for(**rows_by_tu):
    objs = {DONOR: "G0006577F", DEST: "O00065900", PEER: "O00070000"}
    return {tu: {"snapshot": "snap1", "object": obj, "rows": list(rows_by_tu.get(tu, []))} for tu, obj in objs.items()}


class VerifyBatch(unittest.TestCase):
    def test_declared_move_is_clean_and_peers_are_included(self):
        ledger, state = fixture()
        after, new = moved(ledger, state)
        refusals, transitions, tus = vrb.verify(ledger, after, state, new, MAPPING)
        self.assertEqual(refusals, [])
        self.assertIn("donor", tus[DONOR])
        self.assertIn("destination", tus[DEST])
        self.assertIn("EH or provider peer", tus[PEER])
        self.assertEqual(transitions, [])

    def test_donor_only_rollback_from_34_5_to_34_4_is_refused(self):
        ledger, state = fixture()
        after, new = moved(ledger, state)
        new[DONOR]["functions"]["0x000657AC"] = ["PARTIAL", 34.4, False]
        refusals, _, _ = vrb.verify(ledger, after, state, new, MAPPING)
        self.assertEqual(len(refusals), 1, refusals)
        self.assertIn("0x000657ac", refusals[0].lower())
        self.assertIn("(PARTIAL, 345, False) to (PARTIAL, 344, False)", refusals[0])

    def test_peer_drift_missing_duplicate_and_repaired_rows_are_refused(self):
        ledger, state = fixture()
        after, new = moved(ledger, state)
        peer = copy.deepcopy(new)
        peer[PEER]["functions"]["0x00070000"] = ["PARTIAL", 79.9, False]
        self.assertTrue(any("0x00070000" in r for r in vrb.verify(ledger, after, state, peer, MAPPING)[0]))
        gone = copy.deepcopy(new)
        del gone[DONOR]["functions"]["0x0006577F"]
        self.assertTrue(any("missing" in r for r in vrb.verify(ledger, after, state, gone, MAPPING)[0]))
        twice = copy.deepcopy(new)
        twice[DONOR]["functions"]["0x00065815"] = ["MATCH", 100, True]
        self.assertTrue(any("judged in both" in r for r in vrb.verify(ledger, after, state, twice, MAPPING)[0]))
        elsewhere = copy.deepcopy(after)
        for r in elsewhere["rows"]:
            if r["rva"] == "0x00065815":
                r["object"] = r["object_id"] = "O00070000"
        self.assertTrue(any("re-paired" in r for r in vrb.verify(ledger, elsewhere, state, new, MAPPING)[0]))
        undeclared = vrb.verify(ledger, after, state, new, {"moves": []})[0]
        self.assertTrue(any("without a declared move" in r for r in undeclared))

    def test_collision_set_swap_is_refused_even_with_declared_renames(self):
        ledger, state = fixture()
        for r in ledger["rows"]:
            if r["rva"] == "0x00070000":
                r["accepted_names"] = ["?peer@@YAXXZ", "?shared@@YAXXZ"]
            if r["rva"] == "0x00070100":
                r["accepted_names"] = ["?thunk@@YAXXZ", "?shared@@YAXXZ"]
        after, new = moved(ledger, state)
        for r in after["rows"]:
            if r["rva"] == "0x00070000":
                r["accepted_names"] = ["?peer@@YAXXZ"]
            if r["rva"] == "0x0006577F":
                r["accepted_names"] = [r["name"], "?shared@@YAXXZ"]
        mapping = dict(MAPPING, symbols=[
            {"rva": "0x00070000", "from": "?peer@@YAXXZ", "to": "?peer@@YAXXZ"},
            {"rva": "0x0006577F", "from": "?Thread_Safe_Set_Flag@FastCriticalSectionClass@@QAEXXZ",
             "to": "?Thread_Safe_Set_Flag@FastCriticalSectionClass@@QAEXXZ"}])
        refusals, _, _ = vrb.verify(ledger, after, state, new, mapping)
        self.assertTrue(any(r.startswith("collisions: the rows sharing ?shared@@YAXXZ") for r in refusals), refusals)

    def test_file_transitions_are_reported_not_refused(self):
        ledger, state = fixture()
        after, new = moved(ledger, state)
        new[DEST]["verified"] = False
        refusals, transitions, _ = vrb.verify(ledger, after, state, new, MAPPING)
        self.assertEqual(refusals, [])
        self.assertIn(f"{DEST}: VERIFIED True -> False", transitions)

    def test_ledger_groups_sidecars_and_paths(self):
        ledger, state = fixture()
        after, new = moved(ledger, state)
        extent = copy.deepcopy(after)
        extent["rows"][2]["size"] = 17
        self.assertTrue(any("field size" in r for r in vrb.verify(ledger, extent, state, new, MAPPING)[0]))
        added = copy.deepcopy(after)
        added["rows"].append(row("0x00080000", "O00070000", "?new@@YAXXZ"))
        self.assertTrue(any("added" in r for r in vrb.verify(ledger, added, state, new, MAPPING)[0]))
        relink = copy.deepcopy(after)
        relink["rows"][5]["parent_rva"] = "0x00065900"
        self.assertTrue(any("parent link" in r for r in vrb.verify(ledger, relink, state, new, MAPPING)[0]))
        side = sidecars_for(**{DONOR: [{"role": "comdat", "rva": "0x00065850", "name": "?c@@"}]})
        moved_side = sidecars_for(**{DEST: [{"role": "comdat", "rva": "0x00065850", "name": "?c@@"}]})
        self.assertEqual(vrb.verify(ledger, after, state, new, MAPPING, side, moved_side)[0], [])
        self.assertTrue(vrb.verify(ledger, after, state, new, MAPPING, side, sidecars_for())[0])
        refused = vrb.verify(ledger, after, state, new, MAPPING, changed=["config/map.json", DEST, "tools/gates/gate.py"])
        self.assertEqual(refused[0], ["paths: the batch changes tools/gates/gate.py, outside config/map.json, "
                                      "affected expected/ sidecars and the affected files"])

    def test_unmeasured_owned_row_before_duplicates_and_misplaced_sidecars_are_refused(self):
        ledger, state = fixture()
        after, new = moved(ledger, state)
        # Missing 0x000657AC from BOTH before and after measurements must be refused!
        b_missing = copy.deepcopy(state)
        a_missing = copy.deepcopy(new)
        del b_missing[DONOR]["functions"]["0x000657AC"]
        del a_missing[DONOR]["functions"]["0x000657AC"]
        refusals = vrb.verify(ledger, after, b_missing, a_missing, MAPPING)[0]
        self.assertTrue(any("0x000657ac" in r.lower() and "missing from the before state" in r for r in refusals), refusals)
        # Before-side duplicate row across two TUs must be refused!
        b_dup = copy.deepcopy(state)
        b_dup[PEER]["functions"]["0x000657AC"] = ["PARTIAL", 34.5, False]
        refusals_dup = vrb.verify(ledger, after, b_dup, new, MAPPING)[0]
        self.assertTrue(any("judged in both" in r and "before" in r for r in refusals_dup), refusals_dup)
        # Before-side duplicate ledger row must be refused!
        b_ledger_dup = copy.deepcopy(ledger)
        b_ledger_dup["rows"].append(copy.deepcopy(b_ledger_dup["rows"][1]))
        refusals_ldup = vrb.verify(b_ledger_dup, after, state, new, MAPPING)[0]
        self.assertTrue(any("before the batch" in r or "more than once" in r for r in refusals_ldup), refusals_ldup)
        # Before-only and after-only surplus measurements must both be refused!
        b_surplus = copy.deepcopy(state)
        b_surplus[PEER]["functions"]["0x00080000"] = ["PARTIAL", 50.0, False]
        refusals_bs = vrb.verify(ledger, after, b_surplus, new, MAPPING)[0]
        self.assertTrue(any("surplus measurement before" in r for r in refusals_bs), refusals_bs)
        a_surplus = copy.deepcopy(new)
        a_surplus[PEER]["functions"]["0x00080000"] = ["PARTIAL", 50.0, False]
        refusals_as = vrb.verify(ledger, after, state, a_surplus, MAPPING)[0]
        self.assertTrue(any("surplus measurement after" in r for r in refusals_as), refusals_as)
        # Misplaced sidecar path outside affected expected/<tu>.json must be refused!
        refused_path = vrb.verify(ledger, after, state, new, MAPPING,
                                  changed=["config/map.json", "expected/unk/Unrelated.cpp.json"])[0]
        self.assertTrue(any("Unrelated.cpp.json" in r for r in refused_path), refused_path)
        # Sidecar row teleporting to an unrelated peer must be refused!
        side_before = sidecars_for(**{PEER: [{"role": "comdat", "rva": "0x00065850", "name": "?c@@"}]})
        side_bad = sidecars_for(**{DEST: [{"role": "comdat", "rva": "0x00065850", "name": "?c@@"}]})
        refused_tele = vrb.verify(ledger, after, state, new, MAPPING, side_before, side_bad)[0]
        self.assertTrue(any("without a declared donor->destination pair" in r for r in refused_tele), refused_tele)
        # Missing empty donor sidecar and wrong object ID must both be refused!
        s_ok = sidecars_for()
        s_missing = {k: v for k, v in s_ok.items() if k != DONOR}
        refused_miss = vrb.verify(ledger, after, state, new, MAPPING, s_ok, s_missing)[0]
        self.assertTrue(any("missing sidecar" in r and DONOR in r for r in refused_miss), refused_miss)
        s_wrong_obj = copy.deepcopy(s_ok)
        s_wrong_obj[DONOR]["object"] = "O00070000"
        refused_obj = vrb.verify(ledger, after, state, new, MAPPING, s_ok, s_wrong_obj)[0]
        self.assertTrue(any("declares object" in r for r in refused_obj), refused_obj)
        # Malformed sidecar document must be refused (even if empty/missing 'rows' or 'snapshot'/'object').
        s_bad_doc = copy.deepcopy(s_ok)
        s_bad_doc[DONOR] = {"bad": 1}
        refused_bad_doc = vrb.verify(ledger, after, state, new, MAPPING, s_bad_doc, s_ok)[0]
        self.assertTrue(any("malformed" in r for r in refused_bad_doc), refused_bad_doc)

    def test_command_line_on_a_repository(self):
        ledger, state = fixture()
        after, new = moved(ledger, state)
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@example.invalid", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder) / "r"
            run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], env=env, check=True,  # noqa: E731
                                            capture_output=True).stdout.decode().strip()
            subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
            (repo / "config").mkdir()
            (repo / "config/map.json").write_text(json.dumps(ledger))
            for tu, doc in sidecars_for().items():
                p = repo / vrb.sidecar_path(tu)
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(doc))
            run("add", "-A")
            run("commit", "-q", "-m", "before")
            base = run("rev-parse", "HEAD")
            (repo / "config/map.json").write_text(json.dumps(after))
            run("commit", "-q", "-am", "after")
            for name, doc in (("before.json", state), ("after.json", new), ("map.json", MAPPING)):
                (Path(folder) / name).write_text(json.dumps(doc))
            args = ["--repo", str(repo), "--before", base, "--after", "HEAD", "--mapping", str(Path(folder) / "map.json"),
                    "--before-state", str(Path(folder) / "before.json"), "--after-state", str(Path(folder) / "after.json")]
            self.assertEqual(vrb.main(args + ["--json", str(Path(folder) / "out.json")]), 0)
            self.assertTrue(json.loads((Path(folder) / "out.json").read_text())["ok"])
            # Deleting the empty donor sidecar on HEAD must fail CLI with exit 1!
            donor_sc = repo / vrb.sidecar_path(DONOR)
            donor_sc.unlink()
            run("commit", "-q", "-am", "delete donor sidecar")
            self.assertEqual(vrb.main(args), 1)
            # Restoring with wrong object ID must also fail CLI with exit 1!
            donor_sc.write_text(json.dumps({"snapshot": "snap1", "object": "O00070000", "rows": []}))
            run("add", "-A")
            run("commit", "-q", "-am", "wrong object donor sidecar")
            self.assertEqual(vrb.main(args), 1)
            # Restoring valid sidecar passes, then 34.5 -> 34.4 rollback fails with exit 1!
            donor_sc.write_text(json.dumps({"snapshot": "snap1", "object": "G0006577F", "rows": []}))
            run("commit", "-q", "-am", "restore donor sidecar")
            self.assertEqual(vrb.main(args), 0)
            new[DONOR]["functions"]["0x000657AC"] = ["PARTIAL", 34.4, False]
            (Path(folder) / "after.json").write_text(json.dumps(new))
            self.assertEqual(vrb.main(args), 1)


if __name__ == "__main__":
    unittest.main()
