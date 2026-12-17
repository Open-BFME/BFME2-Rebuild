"""Tests for ci/header-witness/h5_wide.py: the pre-sampling include closure, multi-header and per-context seeding,
top-level holds, and the bounded isolated remeasure of a retyped member (recorded VC7.1 compiles from
fixtures/retype-vc71.json, see vc71.py)."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "managed-nt2"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import h5_wide as wide  # noqa: E402
import pool_protocol  # noqa: E402
import test_h5_retype as retype  # noqa: E402

TUS = [f"src/u{i}.cpp" for i in range(10)]


def sides(base, head=None):
    return {"base": dict(base), "head": dict(head if head is not None else base)}


def rows_of(flags=None):
    return lambda paths: {path: {"tu": path, "flags": (flags or {}).get(path, ["-c", "-O2"])} for path in paths}


class Select(unittest.TestCase):
    def test_each_changed_header_is_seeded_with_a_known_includer_before_sampling(self):
        files = {path: b"int x;\n" for path in TUS}
        files.update({"include/A.h": b"struct A { int a; };\n", "include/B.h": b"struct B { int b; };\n",
                      "include/Wrap.h": b'#include "B.h"\n'})
        files["src/u8.cpp"] = b'#include "A.h"\nint a;\n'
        files["src/u9.cpp"] = b'#include <Wrap.h>\nint b;\n'
        head = dict(files, **{"include/A.h": b"struct A { int a; int c; };\n", "include/B.h": b"struct B { short b; };\n"})
        plan = {"changed_paths": ["include/A.h", "include/B.h"], "request_paths": TUS}
        paths, hosts, held = wide.select(plan, sides(files, head), rows_of())
        self.assertEqual(hosts, {"include/A.h": ["src/u8.cpp"], "include/B.h": ["src/u9.cpp"]})
        self.assertEqual(paths[:2], ["src/u8.cpp", "src/u9.cpp"])
        self.assertEqual(len(paths), wide.BUDGET)
        self.assertEqual(held, [])

    def test_each_distinct_compile_context_gets_its_own_host(self):
        files = {path: b'#include "C.h"\n' for path in TUS}
        files["include/C.h"] = b"struct C { char c; int i; };\n"
        plan = {"changed_paths": ["include/C.h"], "request_paths": TUS}
        flags = {"src/u7.cpp": ["-c", "-Zp1"], "src/u8.cpp": ["-c", "-J"], "src/u9.cpp": ["-c", "-Zp1"]}
        paths, hosts, held = wide.select(plan, sides(files), rows_of(flags))
        self.assertEqual(hosts["include/C.h"], ["src/u0.cpp", "src/u7.cpp", "src/u8.cpp"])
        self.assertEqual(paths[:3], ["src/u0.cpp", "src/u7.cpp", "src/u8.cpp"])
        many = {path: ["-c", f"-DCTX{i}"] for i, path in enumerate(TUS)}
        _, _, held = wide.select(plan, sides(files), rows_of(many))
        self.assertTrue(any("exceed the H5 budget" in item for item in held), held)

    def test_a_seventh_includer_transitive_typedef_edit_holds_at_the_top_level(self):
        files = {path: b"int x;\n" for path in TUS}
        files.update({"include/T.h": b"typedef int Count;\nstruct T { Count n; };\n",
                      "include/Mid.h": b'#include "T.h"\n', "src/u6.cpp": b'#include "Mid.h"\nint y;\n'})
        head = dict(files, **{"include/T.h": b"typedef short Count;\nstruct T { Count n; };\n"})
        plan = {"changed_paths": ["include/T.h"], "request_paths": TUS}
        paths, hosts, held = wide.select(plan, sides(files, head), rows_of())
        self.assertEqual(hosts, {"include/T.h": ["src/u6.cpp"]})
        self.assertEqual(paths[0], "src/u6.cpp")
        self.assertTrue(any("outside a class" in item and "include/T.h" in item for item in held), held)

    def test_an_unresolved_include_that_may_be_the_header_holds(self):
        files = {path: b"int x;\n" for path in TUS}
        files.update({"include/D.h": b"struct D { int d; };\n", "src/u3.cpp": b'#include "gone/d.h"\nint z;\n'})
        head = dict(files, **{"include/D.h": b"struct D { int d; int e; };\n"})
        plan = {"changed_paths": ["include/D.h"], "request_paths": TUS}
        _, _, held = wide.select(plan, sides(files, head), rows_of())
        self.assertTrue(any("does not resolve" in item for item in held), held)

    def test_a_downstream_class_that_embeds_a_changed_class_holds(self):
        files = {path: b"int x;\n" for path in TUS}
        files.update({"include/E.h": b"struct E { int e; };\n",
                      "include/User.h": b'#include "E.h"\nstruct Holder { E e; int after; };\n',
                      "src/u1.cpp": b'#include "User.h"\n'})
        head = dict(files, **{"include/E.h": b"struct E { int e; int more; };\n"})
        plan = {"changed_paths": ["include/E.h"], "request_paths": TUS}
        _, _, held = wide.select(plan, sides(files, head), rows_of())
        self.assertTrue(any("Holder" in item and "downstream" in item for item in held), held)

    def test_includes_resolve_case_insensitively(self):
        files = {"include/Game/Type.h": b"struct X { int a; };\n", "src/a.cpp": b'#include "game/TYPE.h"\n'}
        edges, unresolved = wide.include_graph(files, ["include"])
        self.assertEqual(edges["src/a.cpp"], ["include/Game/Type.h"])
        self.assertEqual(unresolved["src/a.cpp"], [])
        self.assertEqual(wide.reverse_closure(edges, "include/Game/Type.h"), {"src/a.cpp"})


class Failures(unittest.TestCase):
    def test_a_compiler_timeout_holds_at_the_top_level(self):
        files = {"include/A.h": b"struct A { int a; };\n", "src/u0.cpp": b'#include "A.h"\n'}
        head = dict(files, **{"include/A.h": b"struct A { int a; int b; };\n"})
        encode = lambda data: base64.b64encode(data).decode()       # noqa: E731

        class Git:
            def run(self, *args, check=True):
                rev, path = args[1].split(":", 1)
                data = (files if rev == "base" else head).get(path)
                return SimpleNamespace(returncode=0 if data is not None else 128, stdout=data or b"")

        def request(operation, wire):
            raise TimeoutError("compiler deadline")

        worker = SimpleNamespace(projection=lambda _git, rev: ({p: encode(d) for p, d in
                                                                 (files if rev == "base" else head).items()}, {}),
                                 encode=encode, decode=lambda text, limit: base64.b64decode(text),
                                 pack_sources=lambda files: files, MAX_OBJECT=1 << 24, MAX_SOURCE=1 << 20)
        native = lambda _git, _judge, rev, paths, _tools: [{"tu": p, "source": "s", "contract": "c", "flags": [],  # noqa
                                                            "env": {}} for p in paths]
        plan = {"changed_paths": ["include/A.h"], "request_paths": ["src/u0.cpp"], "base": "base"}
        with tempfile.TemporaryDirectory() as tmp:
            result = wide.run(plan, Path(tmp), Git(), "tip", None, {}, request, worker, Path(tmp) / "out",
                              {"repo": 1}, native_commands=native, measure_pair=None, profile="p" * 64)
            written = json.loads((Path(tmp) / "out" / "header-h5.json").read_text())
        self.assertEqual(written, result)
        self.assertEqual(result["headers"], {})
        self.assertIn("did not finish (TimeoutError)", result["held"][-1])


class Remeasure(unittest.TestCase):
    """A retyped member on a zero-gain wide change: its witness is an already-proven MATCH in a unit beyond the first
    six planned units, measured into work/remeasure only."""

    def test_a_value_bound_retype_passes_through_an_already_proven_witness_at_index_seven(self):
        witness_path = "src/send.cpp"
        unit = retype.unit_of("send")
        request_paths = [f"src/z{i}.cpp" for i in range(7)] + [witness_path]
        tip_files = {path: b"int z;\n" for path in request_paths[:7]}
        tip_files.update({retype.H: retype.HEAD, witness_path: unit})
        base_files = dict(tip_files, **{retype.H: retype.BASE,
                                        witness_path: unit.replace(b"take(m_ptr)", b"take((Bar *)m_ptr)")})
        encode = lambda data: base64.b64encode(data).decode()       # noqa: E731
        decode = lambda text, limit: base64.b64decode(text)         # noqa: E731

        class Git:
            files = {"base": base_files, "tip": tip_files}

            def run(self, *args, check=True):
                rev, path = args[1].split(":", 1)
                data = self.files[rev].get(path)
                return SimpleNamespace(returncode=0 if data is not None else 128, stdout=data or b"")

        def projection(_git, rev):
            files = Git.files["base" if rev == "base" else "tip"]
            return ({path: encode(data) for path, data in files.items()}, {})

        def native_commands(_git, _judge, rev, paths, _tools):
            files = Git.files["base" if rev == "base" else "tip"]
            return [{"tu": path, "source": hashlib.sha256(files[path]).hexdigest(), "contract": "c" * 64,
                     "flags": ["-c", "-O2"], "env": {}} for path in paths]

        def request(operation, wire):
            doc = json.loads(wire)
            results = []
            for row in doc["plan"]:
                source, header = decode(doc["source"][row["tu"]], 0), decode(doc["source"][retype.H], 0)
                found = retype.STORE.compile({retype.H: header, row["tu"]: source}, row["tu"], retype.FLAGS)
                out = {"tu": row["tu"], "contract": row["contract"], "source": row["source"]}
                if "diagnostic_summary" in row:
                    out["diagnostic_summary"] = pool_protocol.diagnostic_summary(
                        row["tu"], found["output"], [retype.H],
                        {"request": hashlib.sha256(wire).hexdigest(), "profile": doc["profile"], "tu": row["tu"],
                         "contract": row["contract"], "source": row["source"]})
                if found["object"] is None:
                    out.update(status="error", diagnostics="error")
                else:
                    reads = [["source", retype.H, hashlib.sha256(header).hexdigest()]] \
                        if b'#include "R.h"' in source else []
                    out.update(status="compiled", artifact=encode(found["object"]), includes=reads)
                results.append(out)
            return {"results": results}

        measured = []

        def measure_pair(_git, _judge, plan, _tools, base_dir, head_dir):
            measured.append((plan["request_paths"], plan["historical_base"], plan["historical_head"],
                             base_dir, head_dir))
            row, head_obj = retype.row_for("send", credit="proven")
            (head_dir / "obj").mkdir(parents=True)
            (head_dir / "obj" / "src_send.cpp.obj").write_bytes(head_obj)
            item = {"rva": hex(row["rva"]), "status": "MATCH", "proof": "proven", "symbol": row["symbol"]}
            return {witness_path: {"rows": [item]}}, {witness_path: {"rows": [item]}}

        worker = SimpleNamespace(projection=projection, encode=encode, decode=decode,
                                 pack_sources=lambda files: files, MAX_OBJECT=1 << 24, MAX_SOURCE=1 << 20)
        plan = {"changed_paths": [retype.H], "request_paths": request_paths, "base": "base"}
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "head" / "obj").mkdir(parents=True)
            result = wide.run(plan, work, Git(), "tip", None, {}, request, worker, work / "out", {"repo": 1},
                              native_commands=native_commands, measure_pair=measure_pair, profile="p" * 64)
            self.assertEqual(list((work / "head" / "obj").iterdir()), [])     # never written outside remeasure
            written = json.loads((work / "out" / "header-h5.json").read_text())
        self.assertEqual(written, result)
        self.assertEqual(measured, [([witness_path], "base", "tip", work / "remeasure" / "base",
                                     work / "remeasure" / "head")])
        reads = [r for r in result["headers"][retype.H]["access"]["reads"] if r["identity"] == "m_ptr"]
        self.assertEqual([(r["credit"], r["transition"], r["path"]) for r in reads],
                         [("proven", [9, 3], witness_path)])
        self.assertIn(witness_path, request_paths[6:])


if __name__ == "__main__":
    unittest.main()
