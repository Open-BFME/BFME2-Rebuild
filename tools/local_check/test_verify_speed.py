"""Offline tests for the faster toolchain verification reads (synthetic files only).

Run: python -m unittest discover -s tools/local_check -p test_verify_speed.py -v
"""
import collections
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verify_toolchain as vt  # noqa: E402


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def rglob_listing(local_dir, manifest_prefix):
    """The listing algorithm the reader replaces: rglob, is_file, one full read per file, sorted lines."""
    local_dir = Path(local_dir)
    lines = []
    for path in local_dir.rglob("*"):
        if path.is_file():
            relative = path.relative_to(local_dir).as_posix()
            lines.append(f"{sha(path.read_bytes())}  {manifest_prefix}/{relative}\n".encode("utf-8"))
    lines.sort()
    return len(lines), sha(b"".join(lines))


BINARIES = {
    "vc/Vc7/bin/cl.exe": b"cl", "vc/Vc7/bin/c1.dll": b"c1", "vc/Vc7/bin/c1xx.dll": b"c1xx",
    "vc/Vc7/bin/c2.dll": b"c2", "vc/Common7/IDE/mspdb71.dll": b"mspdb", "vc/Common7/IDE/msvcr71.dll": b"crt",
    "vcruntime/msvcp71.dll": b"cpp", "vcruntime/msvcr71.dll": b"crt",
}
DX_PINS = {"Include/d3d9.h": b"d3d9", "Include/dinput.h": b"dinput"}


class Fixture(unittest.TestCase):
    """A tools-root layout whose subtrees overlap the pinned binaries and DirectX headers."""

    def setUp(self):
        self._scratch = tempfile.TemporaryDirectory()
        self.root = Path(self._scratch.name)
        for rel, data in BINARIES.items():
            write(self.root / rel, data)
        write(self.root / "vc/Vc7/bin/link.exe", b"link")
        write(self.root / "vc/Vc7/include/stdio.h", b"stdio")
        write(self.root / "vc/Vc7/include/sys/types.h", b"types")
        for rel, data in DX_PINS.items():
            write(self.root / "dx" / rel, data)
        write(self.root / "dx/Include/d3dx9.h", b"d3dx9")
        self.dxsdk = {name: sha(data) for name, data in DX_PINS.items()}

    def tearDown(self):
        self._scratch.cleanup()

    def roots(self):
        return vt.Roots.from_tools_root(self.root)

    def manifest(self, **subtree_overrides):
        binaries = {f"tools/{rel}": sha(data) for rel, data in BINARIES.items()}
        subtrees = {}
        for prefix, rel in (("tools/vc/Vc7/bin", "vc/Vc7/bin"), ("tools/vc/Common7/IDE", "vc/Common7/IDE"),
                            ("tools/vc/Vc7/include", "vc/Vc7/include"), ("tools/dx/Include", "dx/Include")):
            subtrees[prefix] = rglob_listing(self.root / rel, prefix)
        subtrees.update(subtree_overrides)
        return vt.Manifest(binaries, subtrees, {}, "digest")

    def summary(self, report):
        return report.ok, report.errors, report.warnings, report.checked, report.cl_sha256


class HashFileTests(unittest.TestCase):
    def test_distinct_spellings_do_not_collapse_parent_components(self):
        # A directory link may make the parent different from its lexical parent.
        self.assertNotEqual(vt._digest_key(Path("alias", "..", "cl.exe")),
                            vt._digest_key(Path("cl.exe")))

    def test_short_reads_do_not_end_a_digest(self):
        with mock.patch.object(vt.os, "open", return_value=13), \
                mock.patch.object(vt.os, "read", side_effect=[b"ab", b"c", b""]), \
                mock.patch.object(vt.os, "close") as close:
            self.assertEqual(vt.sha256_file("file"), sha(b"abc"))
        close.assert_called_once_with(13)

    def test_digest_matches_hashlib_at_chunk_boundaries(self):
        chunk = vt._HASH_CHUNK_SIZE
        with tempfile.TemporaryDirectory() as scratch:
            for size in (0, 1, chunk - 1, chunk, chunk + 1, 3 * chunk + 7):
                data = bytes(index % 251 for index in range(size))
                path = write(Path(scratch) / f"f{size}", data)
                self.assertEqual(vt.sha256_file(path), sha(data), size)
                self.assertEqual(vt.sha256_file(os.fspath(path)), sha(data), size)

    def test_unreadable_paths_raise(self):
        with tempfile.TemporaryDirectory() as scratch:
            with self.assertRaises(FileNotFoundError):
                vt.sha256_file(Path(scratch) / "absent")
            with self.assertRaises(OSError):
                vt.sha256_file(scratch)


class WalkTests(unittest.TestCase):
    def test_walk_matches_rglob_is_file(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / "tree"
            for rel in ("a.h", ".hidden", "sub/b.h", "sub/deeper/c.h", "sub/.dot/d.h", "été/e.h", "x y/f g.h"):
                write(root / rel, rel.encode("utf-8"))
            (root / "empty/nested").mkdir(parents=True)
            outside = write(Path(scratch) / "outside/target.h", b"target")
            try:
                os.symlink(outside, root / "file-link.h")
                os.symlink(outside.parent, root / "dir-link", target_is_directory=True)
            except (OSError, NotImplementedError):
                pass
            expected = sorted(path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file())
            walked = vt._walk_files(root)
            self.assertEqual(sorted(relative for _, relative in walked), expected)
            for full_path, relative in walked:
                self.assertEqual(Path(full_path), root.joinpath(*relative.split("/")))

    def test_listing_digest_matches_previous_algorithm(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / "include"
            for index in range(40):
                write(root / f"d{index % 3}" / f"h{index}.h", os.urandom(index * 97))
            write(root / "same1.h", b"same")
            write(root / "same2.h", b"same")
            expected = rglob_listing(root, "tools/vc/Vc7/include")
            for workers in (1, 2, 4):
                self.assertEqual(vt.listing_digest(root, "tools/vc/Vc7/include", workers=workers), expected)
            self.assertEqual(vt.listing_digest(root, "tools/vc/Vc7/include"), expected)

    def test_listing_digest_of_missing_directory_is_empty(self):
        with tempfile.TemporaryDirectory() as scratch:
            empty = (0, sha(b""))
            self.assertEqual(rglob_listing(Path(scratch) / "absent", "tools/x"), empty)
            self.assertEqual(vt.listing_digest(Path(scratch) / "absent", "tools/x"), empty)
            self.assertEqual(vt.listing_digest(write(Path(scratch) / "file", b"x"), "tools/x"), empty)

    def test_directory_without_permission_is_left_out(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / "tree"
            write(root / "kept.h", b"kept")
            write(root / "locked/hidden.h", b"hidden")
            full = vt.listing_digest(root, "tools/x")
            real_scandir = os.scandir

            def scandir(path):
                if Path(path).name == "locked":
                    raise PermissionError(13, "denied", path)
                return real_scandir(path)

            with mock.patch.object(vt.os, "scandir", side_effect=scandir):
                count, digest = vt.listing_digest(root, "tools/x")
            self.assertEqual(count, 1)
            self.assertNotEqual(digest, full[1])

    def test_other_walk_errors_propagate(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch) / "tree"
            write(root / "sub/a.h", b"a")
            real_scandir = os.scandir

            def scandir(path):
                if Path(path).name == "sub":
                    raise OSError(5, "I/O error", path)
                return real_scandir(path)

            with mock.patch.object(vt.os, "scandir", side_effect=scandir):
                with self.assertRaises(OSError):
                    vt.listing_digest(root, "tools/x")


class VerifyTests(Fixture):
    def test_reports_match_across_worker_counts(self):
        manifest = self.manifest()
        reports = [self.summary(vt.verify(self.roots(), manifest, dxsdk_entries=self.dxsdk, workers=workers))
                   for workers in (1, 2, 4, 8)]
        self.assertTrue(reports[0][0], reports[0])
        self.assertEqual(reports[0][4], sha(b"cl"))
        self.assertTrue(all(report == reports[0] for report in reports))
        self.assertEqual(set(reports[0][3].values()) - {"skipped"}, {"ok"})

    def test_each_distinct_file_is_read_once(self):
        manifest = self.manifest()
        reads = collections.Counter()
        real = vt.sha256_file

        def counting(path):
            reads[os.path.normpath(os.fspath(path))] += 1
            return real(path)

        for workers in (1, 4):
            reads.clear()
            with mock.patch.object(vt, "sha256_file", side_effect=counting):
                report = vt.verify(self.roots(), manifest, dxsdk_entries=self.dxsdk, workers=workers)
            self.assertTrue(report.ok, report.errors)
            on_disk = {os.path.normpath(os.fspath(path)) for path in self.root.rglob("*") if path.is_file()}
            self.assertEqual(set(reads), on_disk)
            self.assertEqual(max(reads.values()), 1)

    def test_binaries_only_reads_only_the_binaries(self):
        reads = []
        real = vt.sha256_file
        with mock.patch.object(vt, "sha256_file", side_effect=lambda path: reads.append(path) or real(path)):
            report = vt.verify(self.roots(), self.manifest(), dxsdk_entries=self.dxsdk, binaries_only=True,
                               workers=4)
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(len(reads), len(BINARIES))
        self.assertEqual(set(report.checked), {f"tools/{rel}" for rel in BINARIES})

    def test_changed_shared_file_fails_both_checks(self):
        manifest = self.manifest()
        write(self.root / "vc/Vc7/bin/c1xx.dll", b"patched")
        write(self.root / "dx/Include/d3d9.h", b"patched")
        for workers in (1, 4):
            report = vt.verify(self.roots(), manifest, dxsdk_entries=self.dxsdk, workers=workers)
            self.assertFalse(report.ok)
            self.assertEqual(report.checked["tools/vc/Vc7/bin/c1xx.dll"], "mismatch")
            self.assertEqual(report.checked["tools/dx/Include/d3d9.h"], "mismatch")
            self.assertEqual(report.checked["tools/vc/Vc7/bin"], "differs")
            self.assertEqual(report.checked["tools/dx/Include"], "differs")
            self.assertIn(sha(b"patched"), " ".join(report.errors))
            strict = vt.verify(self.roots(), manifest, dxsdk_entries=self.dxsdk, workers=workers, strict=True)
            self.assertEqual(sum("listing SHA-256" in error for error in strict.errors), 2)

    def test_missing_binary_is_still_an_error(self):
        manifest = self.manifest()
        (self.root / "vc/Vc7/bin/c2.dll").unlink()
        report = vt.verify(self.roots(), manifest, dxsdk_entries=self.dxsdk, workers=4)
        self.assertFalse(report.ok)
        self.assertEqual(report.checked["tools/vc/Vc7/bin/c2.dll"], "missing")
        self.assertEqual(report.checked["tools/vc/Vc7/bin"], "differs")

    def test_no_digest_survives_between_calls(self):
        manifest = self.manifest()
        self.assertTrue(vt.verify(self.roots(), manifest, workers=4).ok)
        write(self.root / "vc/Vc7/bin/cl.exe", b"other cl")
        report = vt.verify(self.roots(), manifest, workers=4)
        self.assertEqual(report.checked["tools/vc/Vc7/bin/cl.exe"], "mismatch")
        self.assertEqual(report.cl_sha256, "")

    def test_check_file_reads_paths_absent_from_the_digest_map(self):
        report = vt.Report(self.roots().resolved())
        vt._check_file(report, report.roots, "tools/vc/Vc7/bin/cl.exe", sha(b"cl"), True, digests={"x": "y"})
        self.assertEqual(report.checked["tools/vc/Vc7/bin/cl.exe"], "ok")
        self.assertEqual(report.cl_sha256, sha(b"cl"))

    def test_first_read_failure_in_check_order_is_raised(self):
        manifest = self.manifest()
        real = vt.sha256_file

        def failing(path):
            name = Path(path).name
            if name in ("c1.dll", "types.h"):
                raise PermissionError(13, "denied", os.fspath(path))
            return real(path)

        for workers in (1, 4):
            with mock.patch.object(vt, "sha256_file", side_effect=failing):
                with self.assertRaises(PermissionError) as caught:
                    vt.verify(self.roots(), manifest, dxsdk_entries=self.dxsdk, workers=workers)
            self.assertEqual(Path(caught.exception.filename).name, "c1.dll")


class WorkerCountTests(unittest.TestCase):
    def test_explicit_values_are_bounded(self):
        self.assertEqual(vt.hash_workers(1, environ={}), 1)
        self.assertEqual(vt.hash_workers(3, environ={vt.WORKERS_ENV: "1"}), 3)
        self.assertEqual(vt.hash_workers(1000, environ={}), vt.MAX_HASH_WORKERS)
        for bad in (0, -1):
            with self.assertRaises(ValueError):
                vt.hash_workers(bad, environ={})
        with self.assertRaises(ValueError):
            vt.hash_workers("many", environ={})

    def test_environment_then_platform_default(self):
        self.assertEqual(vt.hash_workers(environ={vt.WORKERS_ENV: "2"}, os_name="posix"), 2)
        self.assertEqual(vt.hash_workers(environ={vt.WORKERS_ENV: "99"}, os_name="posix"), vt.MAX_HASH_WORKERS)
        for ignored in ("0", "-3", "lots", " "):
            self.assertEqual(vt.hash_workers(environ={vt.WORKERS_ENV: ignored}, os_name="posix"), 1)
        self.assertEqual(vt.hash_workers(environ={}, os_name="posix", cpu_count=32), 1)
        self.assertEqual(vt.hash_workers(environ={}, os_name="nt", cpu_count=32), vt.WINDOWS_DEFAULT_HASH_WORKERS)
        self.assertEqual(vt.hash_workers(environ={}, os_name="nt", cpu_count=2), 2)
        self.assertEqual(vt.hash_workers(environ={}, os_name="nt", cpu_count=None), vt.hash_workers(
            environ={}, os_name="nt", cpu_count=os.cpu_count()))

    def test_cli_rejects_non_positive_workers(self):
        with mock.patch("sys.stderr"):
            with self.assertRaises(SystemExit) as caught:
                vt.main(["--vc71-root", "unused", "--workers", "0"])
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
