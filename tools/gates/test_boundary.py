"""The runtime stdlib wall (R4): what tools/gates/ and ci/ may import, and what the repository may track.

    python3 -B -m unittest tools/gates/test_boundary.py

1. Every runtime module under tools/gates/ and ci/ (ci/progress/harvesters/ included; test files and tests/
   folders are not runtime) imports only the Python standard library or a module of this repository's tools/,
   ci/ or worklist/ trees (read from the AST, so imports inside functions count).
2. No module there imports IDA or the idagent tooling (ida, idaapi, idc, idautils, ida_*, idagent).
3. The import closure reachable from the progress workflow's entry points stays inside tools/gates/ and ci/ and
   resolves every non-stdlib name to a file.
4. Git tracks no IDA database or idagent file (*.i64, *.idb, *.til, .idagent*).
"""
import ast
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
WALL = (ROOT / "tools" / "gates", ROOT / "ci")
STDLIB = frozenset(getattr(sys, "stdlib_module_names", ())) | {"__future__"}
IDA = re.compile(r"^(?:ida|idaapi|idc|idautils|ida_\w+|idagent\w*|idapro\w*)$", re.I)
TRACKED_FORBIDDEN = re.compile(r"(?i)(?:\.i64|\.idb|\.til)$|(?:^|/)\.idagent")
# The directories the progress entry points put on sys.path (card.py, worklists.py, generate_worklists.py).
PROGRESS_PATH = ("ci/progress", "ci/state", "ci/managed-state", "ci/managed-check", "ci/managed-nt2", "tools/gates")
PROGRESS_ENTRIES = ("ci/progress/card.py", "ci/progress/worklists.py", "ci/progress/generate_worklists.py",
                    "ci/progress/branch.py", "ci/progress/design.py")


LOCAL_TREES = (ROOT / "tools", ROOT / "ci", ROOT / "worklist")
# Maintainer build-farm hooks the frozen nightly planner imports from a `farm-unavailable` folder that the public
# repository never ships (ci/nightly/planner/* is untouchable, R3c); they are neither third-party nor IDA.
ABSENT_FARM = {"ci/nightly/planner/hybrid.py": {"farm_compile", "farm_link"}}


def runtime(path):
    return "tests" not in path.parts and not path.name.startswith("test_")


def modules(trees=WALL, only_runtime=True):
    for base in trees:
        for path in sorted(base.rglob("*.py")):
            if "__pycache__" not in path.parts and (runtime(path) or not only_runtime):
                yield path


def imports(path):
    """[(top-level name, full dotted name, imported names)] of every import statement in PATH."""
    tree = ast.parse(path.read_bytes(), str(path))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(a.name.split(".")[0], a.name, ()) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append((node.module.split(".")[0], node.module, tuple(a.name for a in node.names)))
    return out


def local_names():
    names = set()
    for path in modules(LOCAL_TREES, only_runtime=False):
        names.add(path.stem)
        if path.name == "__init__.py":
            names.add(path.parent.name)
    for base in LOCAL_TREES:
        for folder in base.rglob("*"):
            if folder.is_dir() and (folder / "__init__.py").is_file():
                names.add(folder.name)
    return names


def resolve(name, search):
    """The file a top-level module NAME loads from SEARCH (a list of directories), else None."""
    for folder in search:
        if (folder / f"{name}.py").is_file():
            return folder / f"{name}.py"
        if (folder / name / "__init__.py").is_file():
            return folder / name / "__init__.py"
    return None


def closure(entries, path_dirs):
    """Every local file reachable from ENTRIES, resolving imports against the entry's folder then PATH_DIRS."""
    search_base = [ROOT / d for d in path_dirs]
    seen, pending, unresolved = set(), [ROOT / e for e in entries], []
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        search = [path.parent] + ([path.parent.parent] if path.name == "__init__.py" else []) + search_base
        for top, dotted, names in imports(path):
            if top in STDLIB:
                continue
            found = resolve(top, search)
            if found is None:
                unresolved.append((path.relative_to(ROOT).as_posix(), dotted))
                continue
            pending.append(found)
            if found.name == "__init__.py":
                for name in names:
                    sub = found.parent / f"{name}.py"
                    if sub.is_file():
                        pending.append(sub)
    return seen, unresolved


class StdlibWall(unittest.TestCase):
    def test_imports_are_stdlib_or_local(self):
        local = local_names()
        bad = []
        for path in modules():
            for top, dotted, _ in imports(path):
                exempt = ABSENT_FARM.get(path.relative_to(ROOT).as_posix(), set())
                if top not in STDLIB and top not in local and top not in exempt:
                    bad.append(f"{path.relative_to(ROOT).as_posix()}: {dotted}")
        self.assertEqual(bad, [], "runtime imports outside the standard library and this repository")

    def test_no_ida_or_idagent_imports(self):
        bad = [f"{path.relative_to(ROOT).as_posix()}: {dotted}" for path in modules(only_runtime=False)
               for top, dotted, _ in imports(path) if IDA.match(top)]
        self.assertEqual(bad, [])

    def test_progress_closure_stays_inside_the_wall(self):
        seen, unresolved = closure(PROGRESS_ENTRIES, PROGRESS_PATH)
        self.assertEqual(unresolved, [])
        outside = sorted(p.relative_to(ROOT).as_posix() for p in seen
                         if not any(base in p.parents for base in WALL))
        self.assertEqual(outside, [])
        reached = {p.relative_to(ROOT).as_posix() for p in seen}
        for name in ("ci/progress/harvesters/__init__.py", "ci/progress/harvesters/pe_exports.py",
                     "tools/gates/debt_inventory.py", "tools/gates/cpp.py", "tools/gates/ratchets.py"):
            self.assertIn(name, reached)

    def test_wall_detector_catches_a_foreign_import(self):
        with self.subTest("ida"):
            self.assertTrue(IDA.match("idaapi") and IDA.match("ida_bytes") and IDA.match("idagent"))
            self.assertFalse(IDA.match("identity"))
        source = "def f():\n    import numpy\n    from idc import GetFunctionName\n"
        tree = ast.parse(source)
        found = [n.names[0].name if isinstance(n, ast.Import) else n.module for n in ast.walk(tree)
                 if isinstance(n, (ast.Import, ast.ImportFrom))]
        self.assertEqual(sorted(found), ["idc", "numpy"])
        self.assertNotIn("numpy", STDLIB)

    def test_no_tracked_ida_databases(self):
        listing = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout
        names = [n for n in listing.decode("utf-8", "surrogateescape").split("\0") if n]
        self.assertGreater(len(names), 1000)
        self.assertEqual([n for n in names if TRACKED_FORBIDDEN.search(n)], [])
        for sample in ("a/b.i64", "x.IDB", "types.til", ".idagent/state", "deep/.idagent.json"):
            self.assertTrue(TRACKED_FORBIDDEN.search(sample), sample)
        self.assertFalse(TRACKED_FORBIDDEN.search("src/until.cpp"))


if __name__ == "__main__":
    unittest.main()
