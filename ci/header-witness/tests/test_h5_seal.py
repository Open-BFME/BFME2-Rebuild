"""Seal integrity for the bundles this check spans (R3, R4): every manifest entry is an exact lowercase SHA-256 with
LF endings that verifies, each runtime directory is sealed whole, and the reachable import closure of the H5 runtime
stays inside sealed bundles and the Python standard library."""
import ast
import hashlib
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
BUNDLES = ("ci/header-witness", "ci/header", "ci/managed-nt2", "ci/managed-check")
ENTRY = re.compile(rb"([0-9a-f]{64})  ([^\s].*)")
SEARCH = ("ci/header-witness", "ci/managed-check", "ci/managed-nt2", "ci/header", "ci/managed-state", "ci/admission",
          "ci/landing", "tools/gates", "tools/judge", "tools/judge/bin", "tools/judge/runner-tools",
          "ci/managed-check/inline_virtual")
ROOTS = ("ci/header-witness/h5_wide.py", "ci/header-witness/h5_bridge.py", "ci/header-witness/h5_reader.py",
         "ci/header-witness/inline_ancestry.py", "ci/header/compose.py", "ci/managed-nt2/pool_worker.py")


def manifest(directory):
    raw = (ROOT / directory / "bundle.sha256").read_bytes()
    entries = {}
    for line in raw.split(b"\n")[:-1]:
        found = ENTRY.fullmatch(line)
        if not found:
            raise AssertionError(f"{directory}/bundle.sha256: malformed line {line!r}")
        entries[found.group(2).decode()] = found.group(1).decode()
    return raw, entries


def imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.module.split(".")[0]


def local(name):
    for directory in SEARCH:
        candidate = ROOT / directory / f"{name}.py"
        if candidate.is_file():
            return candidate
    return None


class Manifests(unittest.TestCase):
    def test_every_entry_is_exact_and_verifies(self):
        for directory in BUNDLES:
            with self.subTest(directory=directory):
                raw, entries = manifest(directory)
                self.assertTrue(raw.endswith(b"\n") and b"\r" not in raw)
                self.assertEqual(list(entries), sorted(entries))
                for name, digest in entries.items():
                    self.assertEqual(hashlib.sha256((ROOT / directory / name).read_bytes()).hexdigest(), digest,
                                     f"{directory}/{name}")

    def test_each_runtime_directory_is_sealed_whole(self):
        for directory in ("ci/header-witness", "ci/managed-nt2", "ci/header"):
            with self.subTest(directory=directory):
                _, entries = manifest(directory)
                present = {path.name for path in (ROOT / directory).iterdir()
                           if path.is_file() and path.suffix in (".py", ".md")}
                self.assertEqual(set(entries), present)

    def test_the_checker_pin_and_the_approved_runners_are_unchanged(self):
        text = (ROOT / "ci/managed-check/common.py").read_text()
        self.assertIn('"checker": "8adf605152d61e594e11df173a6ffae091a083217268dd549faefc58e1fed942"', text)
        for label in ("boat-small/from=bfme2-compiler-v1", "bfme2-srv1-compiler-v1", "bfme2-srv1-compiler-v2"):
            self.assertIn(f'"{label}": {{', text)


class ImportClosure(unittest.TestCase):
    def test_the_h5_runtime_closure_is_sealed_and_standard_library_only(self):
        seen, todo, foreign = set(), [ROOT / path for path in ROOTS], set()
        while todo:
            path = todo.pop()
            if path in seen:
                continue
            seen.add(path)
            for name in imports(path):
                found = local(name)
                if found is not None:
                    todo.append(found)
                elif name not in sys.stdlib_module_names:
                    foreign.add((path.relative_to(ROOT).as_posix(), name))
        self.assertEqual(foreign, set())
        sealed = 0
        for path in seen:
            relative = path.relative_to(ROOT).as_posix()
            # The nearest enclosing bundle must list the module (tools/gates is sealed by the source policy).
            owner = next((parent for parent in path.parents if (parent / "bundle.sha256").is_file()
                          and parent != ROOT and ROOT in parent.parents), None)
            if relative.startswith("ci/"):
                self.assertIsNotNone(owner, relative)
            if owner is not None:
                entries = manifest(owner.relative_to(ROOT).as_posix())[1]
                self.assertIn(path.relative_to(owner).as_posix(), entries, relative)
                sealed += 1
        self.assertGreater(sealed, 20)
        names = {path.relative_to(ROOT).as_posix() for path in seen}
        for required in ("ci/header-witness/h5_evidence.py", "ci/header-witness/h5_layout.py",
                         "ci/header-witness/h5_witness.py", "ci/managed-nt2/pool_protocol.py"):
            self.assertIn(required, names)


if __name__ == "__main__":
    unittest.main()
