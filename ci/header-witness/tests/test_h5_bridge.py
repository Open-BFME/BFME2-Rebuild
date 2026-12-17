"""Tests for ci/header-witness/h5_bridge.py: the comparison-side plumbing, with a stand-in compiler request that serves
the recorded VC7.1 compiles of fixtures/evidence-vc71.json (see vc71.py) for exactly the bytes the bridge transmits."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
import unittest.mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "managed-nt2"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import h5_bridge as bridge  # noqa: E402
import h5_witness as witness  # noqa: E402
import pool_protocol  # noqa: E402
import vc71  # noqa: E402

FIXTURE = json.loads((HERE / "fixtures/evidence-vc71.json").read_text())
STORE = vc71.store("evidence-vc71.json")
FLAGS = [flag for flag in FIXTURE["flags"] if flag not in ("-nologo", "-c")]
H, TU = "include/Foo.h", "src/t.cpp"
BASE, SOURCE = FIXTURE["base"].encode(), FIXTURE["source"].encode()
BOM = b"\xef\xbb\xbf"


def recorded(header, source):
    return STORE.object({H: header, TU: source}, TU, FLAGS)


OTHER = "src/other.cpp"
OTHER_SOURCE = b"int other;\n"


class FakeGit:
    def __init__(self, head, source=SOURCE, base=BASE, table=None):
        self.files = {"base": {H: base, TU: source, OTHER: OTHER_SOURCE},
                      "tip": {H: head, TU: source, OTHER: OTHER_SOURCE}}
        if table is not None:
            self.files["base"]["config/member_names.tsv"] = table

    def run(self, *args, check=True):
        if args[0] == "show":
            rev, path = args[1].split(":", 1)
            data = self.files[rev].get(path)
            return subprocess.CompletedProcess(args, 0 if data is not None else 128, data or b"", b"")
        raise AssertionError(args)


def worker(git, calls, *, summaries=True):
    encode = lambda data: base64.b64encode(data).decode()          # noqa: E731
    decode = lambda text, limit: base64.b64decode(text)            # noqa: E731

    def projection(_git, rev):
        files = {path: data for path, data in git.files["base" if rev == "base" else "tip"].items()
                 if path.startswith(("src/", "include/"))}
        return ({path: encode(data) for path, data in files.items()},
                {path: hashlib.sha256(data).hexdigest() for path, data in files.items()})

    def request(operation, wire):
        doc = json.loads(wire)
        sources = doc["source"]
        results = []
        for row in doc["plan"]:
            unit, header = decode(sources[row["tu"]], 0), decode(sources[H], 0)
            if row["source"] != hashlib.sha256(unit).hexdigest():
                raise AssertionError("the compile row does not name the TU bytes sent")
            original = git.files["tip"].get(row["tu"])
            kind = "tu" if unit in (original, (original or b"").replace(b"m_", b"m_")) and b"__bfme_" not in unit \
                else "probe"
            calls.append((kind, (row["tu"],), unit, header))
            flags = FLAGS + [flag for flag in row.get("flags", ()) if flag.startswith("-Zp")]
            found = STORE.compile({H: header, row["tu"]: unit}, row["tu"], flags)
            out = {"tu": row["tu"], "contract": row["contract"], "source": row["source"]}
            if "diagnostic_summary" in row and summaries:
                out["diagnostic_summary"] = pool_protocol.diagnostic_summary(
                    row["tu"], found["output"], [H], {"request": hashlib.sha256(wire).hexdigest(),
                                                      "profile": doc["profile"], "tu": row["tu"],
                                                      "contract": row["contract"], "source": row["source"]})
            if found["object"] is None:
                out.update(status="error", diagnostics=pool_protocol.safe_diagnostics(row["tu"], found["output"], [H]))
            else:
                reads = [["source", H, hashlib.sha256(header).hexdigest()]] if b'#include "Foo.h"' in unit else []
                out.update(status="compiled", artifact=encode(found["object"]), includes=reads)
            results.append(out)
        return {"version": 1, "request": hashlib.sha256(wire).hexdigest(), "profile": doc["profile"],
                "results": results}

    return SimpleNamespace(projection=projection, encode=encode, decode=decode, pack_sources=lambda files: files,
                           MAX_OBJECT=1 << 24, MAX_SOURCE=1 << 20, profile="p" * 64, roots={}), request


def measurement(head_obj, credited, names=("useA", "useB")):
    _, symbols, _ = witness._coff(head_obj)

    def symbol(name):
        return next(item[1] for item in symbols if item[1].startswith(f"?{name}@@") and item[3] > 0)
    old = {TU: {"rows": [{"rva": hex(0x1000 + i), "status": "NONMATCH", "symbol": symbol(n)}
                         for i, n in enumerate(names)]}}
    new = {TU: {"rows": [{"rva": hex(0x1000 + i), "symbol": symbol(n),
                          "status": "MATCH" if n in credited else "NONMATCH",
                          "proof": "proven" if n in credited else None}
                         for i, n in enumerate(names)]}}
    return old, new


def run(case, includes=True, receipts=True, paths=(TU,), source=SOURCE, head=None, hosts=None, row_flags=None,
        base=BASE, table=None):
    head = FIXTURE["cases"][case]["head"].encode() if head is None else head
    head_obj = recorded(head, source)
    git, calls = FakeGit(head, source, base, table), []
    fake, request = worker(git, calls)
    old, new = measurement(head_obj, FIXTURE["cases"][case]["credited"] if case else ())
    with tempfile.TemporaryDirectory() as tmp:
        for side in ("base", "head"):
            (Path(tmp) / side / "obj").mkdir(parents=True)
            if receipts:
                (Path(tmp) / side / "obj" / "src_t.cpp.obj.includes.json").write_text(
                    json.dumps(["/job/" + H] if includes else ["/job/include/Other.h"]))
        (Path(tmp) / "head/obj" / "src_t.cpp.obj").write_bytes(head_obj)
        text = {TU: source, OTHER: OTHER_SOURCE, "src/t2.cpp": source}
        rows = [{"tu": tu, "source": hashlib.sha256(text[tu]).hexdigest(), "contract": "c" * 64,
                 "flags": (row_flags or {}).get(tu, []), "env": {}} for tu in paths]
        native = {"profile_sha256": "p" * 64, "compile": {"head": rows, "base": rows}}
        plan = {"changed_paths": [H, TU], "base": "base", "request_paths": list(paths)}
        if hosts:
            plan["h5_hosts"] = hosts
            for side in ("base", "tip"):
                git.files[side]["src/t2.cpp"] = source
        binding = {"repo": 1, "number": 9, "base": "b" * 40, "head": "h" * 40, "tree": "t" * 40,
                   "issuer": {"run": "5", "attempt": "1"}}
        result = bridge.narrow(plan, native, old, new, tmp, git, "tip", request, fake, Path(tmp) / "out", binding)
        written = json.loads((Path(tmp) / "out/header-h5.json").read_text())
    return result, written, calls


class Bridge(unittest.TestCase):
    def test_compatible_split_needs_no_tu_compile(self):
        result, written, calls = run("split (compatible)")
        self.assertEqual(written, result)
        self.assertEqual(written["binding"]["issuer"], {"run": "5", "attempt": "1"})
        self.assertTrue(result["headers"][H]["layout"]["compatible_shape"])
        self.assertTrue(result["headers"][H]["layout"]["safe_off"])
        self.assertEqual([c for c in calls if c[0] == "tu"], [])
        self.assertEqual([c[1] for c in calls if c[0] == "probe"], [(TU,), (TU,)])   # base and head

    def test_swap_with_both_functions_newly_matched_gets_two_witnesses(self):
        result, _, calls = run("swap a/b, both used")
        reads = result["headers"][H]["access"]["reads"]
        self.assertEqual(sorted((r["identity"], r["rva"]) for r in reads), [("a", 0x1000), ("b", 0x1001)])

    def test_a_probe_needs_a_tu_that_really_includes_the_header(self):
        result, _, calls = run("split (compatible)", includes=False)
        evidence = result["headers"][H]
        self.assertFalse(evidence["layout"]["complete"])
        self.assertIn("No translation unit", evidence["held"][0])
        self.assertEqual([c for c in calls if c[0] == "probe"], [])

    def test_without_receipts_the_host_must_include_the_header_itself(self):
        result, _, calls = run("split (compatible)", receipts=False)
        self.assertTrue(result["headers"][H]["layout"]["compatible_shape"])
        self.assertEqual(len([c for c in calls if c[0] == "probe"]), 2)
        result, _, _ = run("split (compatible)", receipts=False, paths=(OTHER,))
        self.assertFalse(result["headers"][H]["layout"]["complete"])
        self.assertIn("No translation unit", result["headers"][H]["held"][0])

    def test_the_forward_declaration_sits_ahead_of_the_first_inclusion_and_only_the_body_is_appended(self):
        for source in (SOURCE, BOM + SOURCE):
            with self.subTest(bom=source.startswith(BOM)):
                result, _, calls = run("split (compatible)", source=source)
                self.assertTrue(result["headers"][H]["layout"]["compatible_shape"], result["headers"][H]["held"])
                for _, _, unit, header in [c for c in calls if c[0] == "probe"]:
                    lead = BOM if source.startswith(BOM) else b""
                    self.assertTrue(unit.startswith(lead))
                    self.assertEqual(unit.count(BOM), len(lead) // 3)
                    first = unit[len(lead):].split(b"\n", 1)[0]
                    self.assertRegex(first, rb"\Astruct __bfme_layout_[0-9a-f]{12};\Z")
                    self.assertLess(unit.index(first), unit.index(b'#include "Foo.h"'))
                    self.assertEqual(unit.count(b'#include "Foo.h"'), 1)        # the probe's own include is dropped
                    self.assertTrue(unit[len(lead) + len(first) + 1:].startswith(source[len(lead):]))
                    self.assertIn(b"friend struct ::__bfme_layout_", header)
                    self.assertEqual(header.count(b"\n"), FIXTURE["cases"]["split (compatible)"]["head"].count("\n")
                                     if b"m_first" in header else BASE.count(b"\n"))

    def test_a_unit_that_does_not_include_the_header_cannot_supply_the_measurement(self):
        head = FIXTURE["cases"]["split (compatible)"]["head"].encode()
        git, calls = FakeGit(head), []
        fake, real = worker(git, calls)

        def lying(operation, wire):
            reply = real(operation, wire)
            for item in reply["results"]:
                item["includes"] = []                    # compiled, but the include list does not show the header
            return reply
        with tempfile.TemporaryDirectory() as tmp:
            for side in ("base", "head"):
                (Path(tmp) / side / "obj").mkdir(parents=True)
                (Path(tmp) / side / "obj" / "src_t.cpp.obj.includes.json").write_text(json.dumps(["/job/" + H]))
            rows = [{"tu": TU, "source": hashlib.sha256(SOURCE).hexdigest(), "contract": "c" * 64, "flags": [],
                     "env": {}}]
            plan = {"changed_paths": [H], "base": "base", "request_paths": [TU]}
            result = bridge.narrow(plan, {"profile_sha256": "p" * 64, "compile": {"head": rows, "base": rows}}, {},
                                   {}, tmp, git, "tip", lying, fake, Path(tmp) / "out", {"repo": 1})
        held = result["headers"][H]["held"]
        self.assertTrue(held and "does not include include/Foo.h" in held[0], held)

    def test_each_planned_context_is_measured_and_a_disagreement_holds(self):
        packed = BASE.replace(b"    int pub;", b"    char c;\n    int pub;")
        head = packed.replace(b"char m_unk0x10[8];", b"char m_unk0x10[8]; int j;")
        result, _, calls = run(None, head=head, base=packed, paths=(TU, "src/t2.cpp"),
                               hosts={H: [TU, "src/t2.cpp"]}, row_flags={"src/t2.cpp": ["-Zp1"]})
        held = result["headers"][H]["held"]
        self.assertTrue(any("another compile context" in item for item in held), held)
        self.assertTrue(any("another compile context" in item for item in result["held"]), result["held"])
        self.assertIn(("src/t2.cpp",), [c[1] for c in calls if c[0] == "probe"])
        result, _, _ = run(None, head=head, base=packed, paths=(TU, "src/t2.cpp"), hosts={H: [TU, "src/t2.cpp"]})
        self.assertEqual(sorted(a["kind"] for a in result["headers"][H]["layout"]["atoms"]), ["member", "size"])

    def test_the_member_name_table_is_read_from_the_base_tree(self):
        table = (b"declaring_qualified_class\tderived_name\toffset\twidth\tsource_kind\tlocator\n"
                 b"Foo\tm_first\t0x10\t2\tharvest\tx\n")
        result, _, _ = run("split (compatible)", table=table)
        held = result["headers"][H]["held"]
        self.assertTrue(any("member-name table says 16 and 2" in item for item in held), held)
        self.assertFalse(result["headers"][H]["layout"]["safe_off"])
        result, _, _ = run("split (compatible)", table=b"not a table\n")
        self.assertTrue(result["held"])

    def test_only_newly_credited_rows_witness(self):
        result, _, _ = run("swap a/b, only a used")
        self.assertEqual([r["identity"] for r in result["headers"][H]["access"]["reads"]], ["a"])

    def test_credited_rows_need_match_proof_and_a_change(self):
        old = {TU: {"rows": [{"rva": "0x10", "status": "MATCH", "proof": "proven", "symbol": "?f@@YAXXZ"}]}}
        new = {TU: {"rows": [{"rva": "0x10", "status": "MATCH", "proof": "proven", "symbol": "?f@@YAXXZ"},
                             {"rva": "0x20", "status": "MATCH", "proof": None, "symbol": "?g@@YAXXZ"},
                             {"rva": "0x30", "status": "MATCH", "proof": "proven", "symbol": "?h@@YAXXZ"}]}}
        self.assertEqual([row["rva"] for row in bridge.credited_rows(old, new)], [0x30])
        self.assertEqual([row["rva"] for row in bridge.proven_rows(old, new)], [0x10])

    def test_includer_compile_failure_reports_probe_compile_error_and_diagnostic(self):
        head_hdr = FIXTURE["cases"]["split (compatible)"]["head"].encode()
        head_obj = recorded(head_hdr, SOURCE)
        plan = {"changed_paths": [H], "request_paths": [TU], "base": "base", "number": 9, "repo": 1}
        native = {"profile_sha256": "p" * 64, "compile": {
            side: [{"tu": TU, "source": "s", "contract": "c", "flags": [], "env": {}}] for side in ("base", "head")}}
        with tempfile.TemporaryDirectory() as tmp:
            for side in ("base", "head"):
                (Path(tmp) / side / "obj").mkdir(parents=True)
                (Path(tmp) / side / "obj" / "src_t.cpp.obj.includes.json").write_text(json.dumps(["/job/" + H]))
            (Path(tmp) / "head/obj" / "src_t.cpp.obj").write_bytes(head_obj)
            git = FakeGit(head_hdr)
            w = SimpleNamespace(
                projection=lambda g, r: ({TU: base64.b64encode(SOURCE).decode(),
                                          H: base64.b64encode(BASE if r == "base" else head_hdr).decode()}, {}),
                encode=lambda b: base64.b64encode(b).decode(),
                decode=lambda s, lim: base64.b64decode(s),
                pack_sources=lambda d: d, MAX_OBJECT=10**7, MAX_SOURCE=10**7,
            )
            req = lambda op, wire: {"results": [{"tu": TU, "status": "error",           # noqa: E731
                                                 "diagnostics": "error C2259: abstract\nmore"}]}
            out = bridge.narrow(plan, native, {}, {}, tmp, git, "tip", req, w, Path(tmp) / "out", {"repo": 1})
        held = out["headers"][H]["held"]
        self.assertEqual(len(held), 1)
        self.assertIn("failed to compile on the base side", held[0])
        self.assertIn("error C2259: abstract", held[0])
        self.assertNotIn("No translation unit", held[0])


class Summary(unittest.TestCase):
    """The worker's diagnostic summary must bind the exact request; an older worker without it holds."""

    def setUp(self):
        self.row = {"tu": TU, "contract": "c" * 64, "source": "s" * 64}
        self.wire = b'{"plan":[]}'
        self.good = {"version": 1, "request": hashlib.sha256(self.wire).hexdigest(), "profile": "p" * 64, "tu": TU,
                     "contract": "c" * 64, "source": "s" * 64, "total_error_count": 0,
                     "all_error_lines_captured": True, "unclassified_count": 0, "error_lines": []}

    def test_a_bound_summary_is_returned(self):
        self.assertEqual(bridge.summary_of({"diagnostic_summary": self.good}, self.row, self.wire, "p" * 64), self.good)

    def test_a_missing_or_unbound_summary_holds(self):
        with self.assertRaisesRegex(witness.Held, "predates"):
            bridge.summary_of({}, self.row, self.wire, "p" * 64)
        for key, value in (("request", "0" * 64), ("profile", "q" * 64), ("tu", "src/x.cpp"), ("contract", "d" * 64),
                           ("source", "t" * 64), ("version", 2)):
            with self.subTest(key=key), self.assertRaises(witness.Held):
                bridge.summary_of({"diagnostic_summary": dict(self.good, **{key: value})}, self.row, self.wire, "p" * 64)


class FromCompare(unittest.TestCase):
    """The comparison-side entry: built from the comparison's own modules, bound to the run attempt, size-bounded."""

    def stubs(self, captured):
        def narrow(plan, native, old, new, work, git, tip, request, worker, out_root, binding, *, use_proven=False):
            captured.update(request=request, worker=worker, binding=binding, use_proven=use_proven)
            Path(out_root).mkdir(exist_ok=True)
            Path(out_root, "header-h5.json").write_text("x" * captured.get("size", 10))
        modules = {
            "header_worker_proof": SimpleNamespace(plan="PLAN", collect="COLLECT"),
            "measure": SimpleNamespace(COMPILER="c" * 64, request="REQUEST"),
            "pool_protocol": SimpleNamespace(encode="ENC", decode="DEC", pack_sources="PACK", MAX_OBJECT=7,
                                             MAX_FILE=8),
            "common": SimpleNamespace(PIN={"profile_sha256": "p" * 64}),
            "pool_compare": SimpleNamespace(projection="PROJECTION"),
        }
        return narrow, modules

    def call(self, size=10):
        captured = {"size": size}
        narrow, modules = self.stubs(captured)
        plan = {"repo": 1, "number": 9, "base": "b" * 40, "head": "h" * 40, "tree": "t" * 40}
        with tempfile.TemporaryDirectory() as tmp, \
                unittest.mock.patch.dict(sys.modules, modules), unittest.mock.patch.object(bridge, "narrow", narrow):
            written = bridge.from_compare(plan, {}, {}, {}, tmp, None, "tip", {"r": 1}, Path(tmp) / "h5",
                                          env={"GITHUB_RUN_ID": "77", "GITHUB_RUN_ATTEMPT": "2"})
            exists = (Path(tmp) / "h5/header-h5.json").exists()
        return written, exists, captured

    def test_the_worker_and_binding_come_from_the_comparison(self):
        written, exists, captured = self.call()
        self.assertTrue(written and exists)
        worker = captured["worker"]
        self.assertEqual((worker.projection, worker.encode, worker.profile, worker.roots),
                         ("PROJECTION", "ENC", "p" * 64, {"r": 1}))
        self.assertEqual(captured["request"], "REQUEST")
        self.assertTrue(captured["use_proven"])
        self.assertEqual(captured["binding"], {"repo": 1, "number": 9, "base": "b" * 40, "head": "h" * 40,
                                               "tree": "t" * 40, "issuer": {"run": "77", "attempt": "2"}})

    def test_an_oversized_receipt_is_removed(self):
        written, exists, _ = self.call(size=bridge.MAX_RECEIPT + 1)
        self.assertEqual((written, exists), (False, False))


if __name__ == "__main__":
    unittest.main()
