"""Offline tests for tools/local_check (no compiler, Wine, Docker or network needed).

Run: python -m unittest discover -s tools/local_check -v
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backends  # noqa: E402
import precheck  # noqa: E402
import setup_toolchain  # noqa: E402
import verify_toolchain as vt  # noqa: E402
sys.path.append(str(precheck.REPO_ROOT / "ci" / "managed-check" / "tests"))
precheck.ci_modules()
from test_comdat_pairing import build_coff_obj  # noqa: E402

CL_SHA = "2ecf86a3edfd3deae498e08298e210e984537ce9e11759930561e43f40bd2515"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


FAKE_FILES = {
    "vc/Vc7/bin/cl.exe": b"cl", "vc/Vc7/bin/c1.dll": b"c1", "vc/Vc7/bin/c1xx.dll": b"c1xx",
    "vc/Vc7/bin/c2.dll": b"c2", "vc/Common7/IDE/mspdb71.dll": b"mspdb", "vc/Common7/IDE/msvcr71.dll": b"crt",
    "vcruntime/msvcp71.dll": b"cpp", "vcruntime/msvcr71.dll": b"crt",
}


def fake_manifest_text(files=FAKE_FILES, subtrees=""):
    rows = "\n".join(f"| `tools/{path}` | `{sha(data)}` |" for path, data in files.items())
    return f"""# Compiler Image

### {vt.SECTION_BINARIES}

| Relative path under `/opt/boat-compiler/tools/` | SHA-256 |
| --- | --- |
{rows}

### {vt.SECTION_SUBTREES}

| Subtree | File count | Listing SHA-256 |
| --- | ---: | --- |
{subtrees}
| **All `tools/` combined** | **8** | **`{"0" * 64}`** |

### {vt.SECTION_FILES}

| Relative path under `/opt/boat-compiler/tools/` | SHA-256 |
| --- | --- |

## Directory layout
"""


class ManifestTests(unittest.TestCase):
    def test_real_document(self):
        manifest = vt.load_manifest()
        self.assertEqual(manifest.binaries["tools/vc/Vc7/bin/cl.exe"], CL_SHA)
        self.assertEqual(len(manifest.binaries), 8)
        self.assertIn("tools/vcruntime/msvcp71.dll", manifest.binaries)
        self.assertEqual(manifest.subtrees["tools/vc/Vc7/include"][0], 155)
        self.assertEqual(manifest.subtrees["tools/vc/Vc7/PlatformSDK"][0], 1136)
        self.assertEqual(len(manifest.subtrees), 14)   # the combined row is not a subtree
        self.assertEqual(len(manifest.files), 15)

    def test_synthetic_document(self):
        manifest = vt.parse_manifest(fake_manifest_text())
        self.assertEqual(manifest.binaries["tools/vc/Vc7/bin/cl.exe"], sha(b"cl"))
        self.assertEqual(manifest.subtrees, {})

    def test_missing_section_fails_closed(self):
        with self.assertRaises(vt.ManifestError):
            vt.parse_manifest("# nothing here\n")

    def test_missing_cl_pin_fails_closed(self):
        files = {k: v for k, v in FAKE_FILES.items() if not k.endswith("cl.exe")}
        with self.assertRaises(vt.ManifestError):
            vt.parse_manifest(fake_manifest_text(files))

    def test_dxsdk_manifest(self):
        entries = vt.parse_dxsdk_manifest(f"{'a' * 64}    88071  Include/d3d.h\nnot a row\n")
        self.assertEqual(entries, {"Include/d3d.h": "a" * 64})
        real = vt.parse_dxsdk_manifest(vt.DXSDK_MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(len(real), 62)


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.root = Path(self.scratch.name)
        for path, data in FAKE_FILES.items():
            write(self.root / path, data)
        self.manifest = vt.parse_manifest(fake_manifest_text())

    def tearDown(self):
        self.scratch.cleanup()

    def test_pass(self):
        report = vt.verify(vt.Roots(vc71=self.root / "vc"), self.manifest)
        self.assertTrue(report.ok, report.errors)
        self.assertEqual(report.cl_sha256, sha(b"cl"))
        self.assertEqual(report.roots.vcruntime, (self.root / "vcruntime").resolve())
        self.assertEqual(report.checked["tools/vc/Vc7/bin/c1xx.dll"], "ok")

    def test_tools_root_layout(self):
        report = vt.verify(vt.Roots.from_tools_root(self.root), self.manifest)
        self.assertTrue(report.ok, report.errors)

    def test_missing_file(self):
        (self.root / "vc/Vc7/bin/c2.dll").unlink()
        report = vt.verify(vt.Roots(vc71=self.root / "vc"), self.manifest)
        self.assertFalse(report.ok)
        self.assertEqual(report.checked["tools/vc/Vc7/bin/c2.dll"], "missing")
        self.assertIn("missing tools/vc/Vc7/bin/c2.dll", report.errors[0])

    def test_wrong_digest(self):
        write(self.root / "vc/Vc7/bin/cl.exe", b"a service-pack compiler")
        report = vt.verify(vt.Roots(vc71=self.root / "vc"), self.manifest)
        self.assertFalse(report.ok)
        self.assertEqual(report.checked["tools/vc/Vc7/bin/cl.exe"], "mismatch")
        self.assertIn(sha(b"cl"), report.errors[0])
        self.assertEqual(report.cl_sha256, "")

    def test_not_a_vc_root(self):
        report = vt.verify(vt.Roots(vc71=self.root / "elsewhere"), self.manifest)
        self.assertFalse(report.ok)
        self.assertIn("not a Visual Studio .NET 2003 root", report.errors[0])

    def test_listing_digest_matches_sha256sum_format(self):
        include = self.root / "vc/Vc7/include"
        write(include / "b.h", b"b")
        write(include / "sub/a.h", b"a")
        lines = sorted([f"{sha(b'b')}  tools/vc/Vc7/include/b.h\n".encode(),
                        f"{sha(b'a')}  tools/vc/Vc7/include/sub/a.h\n".encode()])
        self.assertEqual(vt.listing_digest(include, "tools/vc/Vc7/include"), (2, sha(b"".join(lines))))

    def test_subtree_difference_warns_or_fails_when_strict(self):
        include = self.root / "vc/Vc7/include"
        write(include / "a.h", b"a")
        count, digest = vt.listing_digest(include, "tools/vc/Vc7/include")
        exact = vt.parse_manifest(fake_manifest_text(subtrees=f"| `tools/vc/Vc7/include` | {count} | `{digest}` |"))
        self.assertEqual(vt.verify(vt.Roots(vc71=self.root / "vc"), exact).checked["tools/vc/Vc7/include"], "ok")
        write(include / "extra.h", b"x")
        loose = vt.verify(vt.Roots(vc71=self.root / "vc"), exact)
        self.assertTrue(loose.ok)
        self.assertEqual(loose.checked["tools/vc/Vc7/include"], "differs")
        self.assertFalse(vt.verify(vt.Roots(vc71=self.root / "vc"), exact, strict=True).ok)

    def test_overlay_files_are_required_once_the_root_is_given(self):
        files = dict(FAKE_FILES)
        text = fake_manifest_text(files).replace(
            "| --- | --- |\n\n## Directory layout",
            f"| --- | --- |\n| `tools/overlay/base/stl/_list.h` | `{sha(b'list')}` |\n\n## Directory layout")
        manifest = vt.parse_manifest(text)
        self.assertTrue(vt.verify(vt.Roots(vc71=self.root / "vc"), manifest).ok)   # not given: skipped
        report = vt.verify(vt.Roots(vc71=self.root / "vc", overlay=self.root / "overlay"), manifest)
        self.assertFalse(report.ok)
        write(self.root / "overlay/base/stl/_list.h", b"list")
        self.assertTrue(vt.verify(vt.Roots(vc71=self.root / "vc", overlay=self.root / "overlay"), manifest).ok)

    def test_compiler_inside_checkout_is_refused(self):
        with mock.patch.object(vt, "REPO_ROOT", self.root):
            report = vt.verify(vt.Roots(vc71=self.root / "vc"), self.manifest)
        self.assertFalse(report.ok)
        self.assertIn("inside this checkout", report.errors[-1])

    def test_main_exit_codes(self):
        config = self.root / "cfg" / "toolchain.json"
        with mock.patch.object(vt, "load_manifest", return_value=self.manifest), \
                mock.patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(vt.main(["--vc71-root", str(self.root / "vc"), "--config", str(config)]), 0)
            self.assertTrue(config.is_file())
            write(self.root / "vc/Vc7/bin/c1.dll", b"tampered")
            self.assertEqual(vt.main(["--vc71-root", str(self.root / "vc"), "--no-save"]), 1)
        with mock.patch("sys.stderr", new_callable=io.StringIO):
            self.assertEqual(vt.main([]), 2)


class ConfigTests(unittest.TestCase):
    def test_locations(self):
        self.assertEqual(vt.config_path({"LOCALAPPDATA": r"C:\Users\me\AppData\Local"}, "nt"),
                         Path(r"C:\Users\me\AppData\Local") / "bfme2-rebuild" / "toolchain.json")
        self.assertEqual(vt.config_path({}, "posix", home="/u/me"),
                         Path("/u/me/.config/bfme2-rebuild/toolchain.json"))
        self.assertEqual(vt.config_path({"XDG_CONFIG_HOME": "/xdg"}, "posix"),
                         Path("/xdg/bfme2-rebuild/toolchain.json"))
        self.assertEqual(vt.config_path({vt.CONFIG_ENV: "/custom.json", "LOCALAPPDATA": "x"}, "nt"),
                         Path("/custom.json"))

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as scratch:
            report = vt.Report(vt.Roots(vc71=Path(scratch) / "vc"), cl_sha256=CL_SHA)
            path = Path(scratch) / "deep" / "toolchain.json"
            vt.save_config(report, path, demangler="/usr/local/bin/demangle")
            data = vt.load_config(path)
            self.assertEqual(data["cl_sha256"], CL_SHA)
            self.assertEqual(data["demangler"], "/usr/local/bin/demangle")
            self.assertEqual(vt.roots_from_config(data).vc71, Path(scratch) / "vc")

    def test_refuses_checkout_location_and_foreign_files(self):
        report = vt.Report(vt.Roots(vc71=Path("/vc")))
        with self.assertRaises(ValueError):
            vt.save_config(report, vt.REPO_ROOT / "toolchain.json")
        with tempfile.TemporaryDirectory() as scratch:
            other = Path(scratch) / "other.json"
            other.write_text(json.dumps({"version": 99}), encoding="utf-8")
            with self.assertRaises(ValueError):
                vt.load_config(other)


class BackendCommandTests(unittest.TestCase):
    CONFIG = {"roots": {"vc71": r"C:\VS2003", "runner": r"D:\open-bfme-2"}, "demangler": "/opt/demangle"}

    def test_wsl_paths(self):
        self.assertEqual(backends.wsl_path(r"C:\Users\me\repo"), "/mnt/c/Users/me/repo")
        self.assertEqual(backends.wsl_path(r"\\wsl$\Ubuntu\opt\vc"), "/opt/vc")
        self.assertEqual(backends.wsl_path(r"\\wsl.localhost\Ubuntu\opt"), "/opt")
        self.assertEqual(backends.wsl_path("/already/posix"), "/already/posix")
        with self.assertRaises(ValueError):
            backends.wsl_path(r"\\server\share\x")

    def test_judge_environment(self):
        env = backends.judge_environment(self.CONFIG, repo_git_dir=r"C:\repo\.git", retail=r"C:\repo\game.dat",
                                         convert=backends.wsl_path)
        self.assertEqual(env["VC71_ROOT"], "/mnt/c/VS2003")
        self.assertEqual(env["BFME_JUDGE_RUNNER"], "/mnt/d/open-bfme-2")
        self.assertEqual(env["BFME_JUDGE_REPO"], "/mnt/c/repo/.git")
        self.assertEqual(env["LC_ALL"], "C")
        self.assertNotIn("BFME_JUDGE_STATE", env)

    def test_host_command(self):
        command = backends.host_judge_command("abc", ["src/a.cpp"], python="python3", repo_root="/r")
        self.assertEqual(command, ["python3", str(Path("/r") / "tools/judge/bin/judge.py"), "--json", "abc",
                                   "src/a.cpp"])

    def test_wsl_command(self):
        command = backends.wsl_judge_command("abc", ["src/a.cpp"], {"B": "2", "A": "1"},
                                             repo_root=r"C:\repo")
        self.assertEqual(command[:5], ["wsl.exe", "-e", "env", "A=1", "B=2"])
        self.assertIn("wineboot -i", command[command.index("-c") + 1])
        self.assertEqual(command[-4:], ["/mnt/c/repo/tools/judge/bin/judge.py", "--json", "abc", "src/a.cpp"])

    def test_docker_command(self):
        command = backends.docker_judge_command("abc", ["src/a.cpp"], self.CONFIG, repo_root=r"C:\repo",
                                                git_common_dir=r"C:\repo\.git")
        text = " ".join(command)
        self.assertEqual(command[:5], ["docker", "run", "--rm", "--network", "none"])
        self.assertIn(r"type=bind,source=C:\VS2003,target=/opt/vc71,readonly", text)
        self.assertIn(r"type=bind,source=C:\repo,target=/work,readonly", text)
        self.assertIn(r"type=bind,source=C:\repo\.git,target=/git,readonly", text)
        self.assertIn(r"type=bind,source=D:\open-bfme-2,target=/opt/runner,readonly", text)
        self.assertIn("type=volume,source=bfme2-judge-state,target=/state", text)
        self.assertEqual(command[command.index("bfme2-local-check"):], ["bfme2-local-check", "--json", "abc",
                                                                       "src/a.cpp"])

    def test_object_directory_reaches_every_backend(self):
        tail = ["--obj-dir", "/tmp/x/obj", "abc", "src/a.cpp"]
        command = backends.host_judge_command("abc", ["src/a.cpp"], objects="/tmp/x/obj")
        self.assertEqual(command[-5:], ["--json", *tail])
        command = backends.wsl_judge_command("abc", ["src/a.cpp"], {}, repo_root=r"C:\repo",
                                             objects=r"C:\Temp\x\obj")
        self.assertEqual(command[-5:], ["--json", "--obj-dir", "/mnt/c/Temp/x/obj", "abc", "src/a.cpp"])
        command = backends.docker_judge_command("abc", ["src/a.cpp"], self.CONFIG, repo_root=r"C:\repo",
                                                git_common_dir=r"C:\repo\.git", objects=r"C:\Temp\x\obj")
        image = command.index("bfme2-local-check")
        self.assertEqual(command[image - 2:image], ["--mount", r"type=bind,source=C:\Temp\x\obj,target=/objects"])
        self.assertEqual(command[image + 1:], ["--json", "--obj-dir", "/objects", "abc", "src/a.cpp"])

    def test_docker_command_mounts_vcruntime_when_configured(self):
        cfg = {"roots": {"vc71": r"C:\VS2003", "vcruntime": r"C:\vs2003", "runner": r"D:\open-bfme-2"}}
        command = backends.docker_judge_command("abc", ["src/a.cpp"], cfg, repo_root=r"C:\repo",
                                                git_common_dir=r"C:\repo\.git")
        self.assertIn(r"type=bind,source=C:\vs2003,target=/opt/vcruntime,readonly", " ".join(command))

    def test_docker_build_uses_tools_context(self):
        command = backends.docker_build_command(repo_root="/r")
        self.assertEqual(command[-1], str(Path("/r/tools")))
        self.assertEqual(command[command.index("-f") + 1], str(Path("/r/tools/local_check/Dockerfile")))

    def test_default_backend(self):
        none = lambda name: None  # noqa: E731
        has = lambda name: "/usr/bin/" + name  # noqa: E731
        self.assertEqual(backends.default_backend(compile_only=True, os_name="nt", which=none), "native")
        self.assertEqual(backends.default_backend(compile_only=False, os_name="nt", which=has), "wsl")
        self.assertEqual(backends.default_backend(compile_only=False, os_name="nt", which=none), "docker")
        self.assertEqual(backends.default_backend(compile_only=False, os_name="posix", which=has), "host")
        self.assertEqual(backends.default_backend(compile_only=False, os_name="posix", which=none), "docker")
        self.assertEqual(backends.default_backend(compile_only=True, os_name="posix", which=has), "wine")


class CompilerBackendTests(unittest.TestCase):
    """The judge's own compile rules, executed for native cl.exe and for wine cl.exe."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        root = Path(self.scratch.name)
        self.roots = vt.Roots(vc71=root / "vc", vcruntime=root / "vcruntime", stlport46=root / "stlport-4.6",
                              overlay=root / "overlay", dxsdk=root / "dx")
        (root / "vc/Vc7/PlatformSDK/Include").mkdir(parents=True)
        self.root = root

    def tearDown(self):
        self.scratch.cleanup()

    def backend(self, kind):
        return backends.CompilerBackend(kind, self.roots, overlay=self.root / "overlay")

    def test_rule_loader_refuses_drift(self):
        with tempfile.TemporaryDirectory() as scratch:
            stale = Path(scratch) / "judge.py"
            stale.write_text("BASE = []\ndef compiler_base(text):\n    return BASE\n", encoding="utf-8")
            with self.assertRaises(RuntimeError) as caught:
                backends.load_judge_rules({}, stale)
            self.assertIn("compile_settings", str(caught.exception))

    def test_native_command_default_stlport46(self):
        backend = self.backend("native")
        argv, env = backend.command("src/Game/A.cpp", "// FUNCTION: BFME2 0x1\nint a;\n", self.root / "o.obj")
        self.assertEqual(argv[0], str(self.root / "vc/Vc7/bin/cl.exe"))
        self.assertEqual(argv[1:13], backend.rules["BASE"])
        self.assertEqual(argv[13], "-showIncludes")
        self.assertIn("-D_STLP_USE_STATIC_LIB", argv)
        self.assertIn("-I" + str(self.root / "overlay" / "base"), argv)
        self.assertIn("-I" + str(self.root / "stlport-4.6" / "stlport"), argv)
        self.assertEqual(argv[-3:], ["-Iinclude", "-Fo" + str(self.root / "o.obj"), r"src\Game\A.cpp"])
        self.assertEqual(env["INCLUDE"], str(self.root / "vc/Vc7/include"))
        self.assertTrue(env["PATH"].startswith(str(self.root / "vc/Vc7/bin")))
        self.assertIn(str(self.root / "vcruntime"), env["PATH"])
        self.assertNotIn("WINEPATH", env)

    def test_wine_command_matches_boat_spelling(self):
        backend = self.backend("wine")
        text = "// cl-arch: x87\n// msvcstl\n// psdk\n// cl: /DFOO -W3\n"
        argv, env = backend.command("src/zlib-1.1.4/x.c", text, self.root / "o.obj")
        self.assertEqual(argv[0], "wine")
        self.assertNotIn("-arch:SSE", argv)
        self.assertIn("-DFOO", argv)
        self.assertIn("-W3", argv)
        self.assertIn("-I" + backends.wine_z_path((self.root / "vc/Vc7/PlatformSDK/Include").resolve()), argv)
        self.assertTrue(argv[-2].startswith("-FoZ:"))
        self.assertEqual(env["WINEDEBUG"], "-all")
        self.assertEqual(env["WINEDLLOVERRIDES"], "mscoree,mshtml=")
        self.assertEqual(env["WINEPATH"].count(";"), 2)

    def test_upstream_profile_and_refused_flag(self):
        backend = self.backend("native")
        argv, _ = backend.command("src/zlib-1.1.4/x.c", "// cl-profile: upstream\n", self.root / "o.obj")
        self.assertEqual(argv[1:4], ["-nologo", "-c", "-Gy"])
        with self.assertRaises(ValueError):
            backend.command("src/a.cpp", "// msvcstl\n// cl: /Fe:evil\n", self.root / "o.obj")

    def test_environment_drops_option_variables(self):
        backend = self.backend("native")
        env = backend.environment(base={"CL": "/Od", "_CL_": "/X", "PATH": "p", "KEEP": "1"})
        self.assertNotIn("CL", env)
        self.assertNotIn("_CL_", env)
        self.assertEqual(env["KEEP"], "1")

    def test_compile_unit_reports_errors_and_success(self):
        backend = self.backend("native")
        job = self.root / "job"
        write(job / "src/a.cpp", b"// msvcstl\nint a;\n")

        def failing(argv, **kwargs):
            self.assertEqual(kwargs["stdout"], subprocess.PIPE)
            return subprocess.CompletedProcess(argv, 2, b"src\\a.cpp(2) : error C2065: 'x' : undeclared\n")

        def succeeding(argv, **kwargs):
            write(Path(argv[-2][3:]), b"obj")
            return subprocess.CompletedProcess(argv, 0, b"")

        self.assertEqual(backends.compile_unit(backend, job, "src/a.cpp", run=failing),
                         (False, ["src\\a.cpp(2) : error C2065: 'x' : undeclared"]))
        self.assertEqual(backends.compile_unit(backend, job, "src/a.cpp", run=succeeding), (True, []))

    def test_compile_unit_keeps_the_pipe_for_backends_without_a_kind(self):
        job = self.root / "job"
        write(job / "src/a.cpp", b"int a;\n")
        legacy = types.SimpleNamespace(command=lambda tu, text, obj: (["cl.exe", tu], {}))

        def run(argv, **kwargs):
            self.assertEqual(kwargs["stdout"], subprocess.PIPE)
            return subprocess.CompletedProcess(argv, 2, "src\\a.cpp(1) : error C2143: text\n")

        self.assertEqual(backends.compile_unit(legacy, job, "src/a.cpp", run=run),
                         (False, ["src\\a.cpp(1) : error C2143: text"]))

    def test_wine_compile_waits_for_the_child_and_cleans_private_capture(self):
        job = self.root / "job"
        tu = "src/a.cpp"
        write(job / tu, b"// msvcstl\nint a;\n")
        obj = job / "obj" / "src_a.cpp.obj"
        paths = []

        def run(argv, **kwargs):
            self.assertEqual(kwargs["timeout"], 17)
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertEqual(kwargs["stderr"], subprocess.STDOUT)
            self.assertEqual(argv[0], "wine")
            self.assertIn("-showIncludes", argv)
            log = kwargs["stdout"]
            paths.append(Path(log.name))
            self.assertFalse(obj.exists())
            log.write(b"Note: including file: header.h\n")
            log.write(b"".join(b"warning C4%03d: w\n" % n for n in range(30)) if case == "many"
                      else b"error C1083: missing \xff\n")
            if case == "timeout":
                raise subprocess.TimeoutExpired(argv, 17)
            if case == "unavailable":
                raise OSError("unavailable")
            if case == "success":
                obj.write_bytes(b"new")
            return subprocess.CompletedProcess(argv, 2 if case in ("error", "many") else 0, None)

        for case in ("error", "no_object", "many", "success", "timeout", "unavailable"):
            with self.subTest(case=case):
                write(obj, b"stale")
                ok, lines = backends.compile_unit(self.backend("wine"), job, tu, timeout=17, run=run)
                self.assertFalse(paths[-1].exists())
                self.assertEqual(ok, case == "success")
                if case in ("error", "no_object"):
                    self.assertEqual(lines, ["error C1083: missing \ufffd"])
                elif case == "many":
                    self.assertEqual(lines, [f"warning C4{n:03d}: w" for n in range(25)])
                elif case == "timeout":
                    self.assertEqual(lines, ["cl.exe did not finish within 17 s"])
                elif case == "unavailable":
                    self.assertEqual(lines, ["cannot start wine: unavailable"])
                else:
                    self.assertEqual(lines, [])

    def test_wine_capture_creation_error_does_not_start_the_compiler(self):
        job = self.root / "job"
        write(job / "src/a.cpp", b"int a;\n")
        run = mock.Mock()
        with mock.patch.object(tempfile, "NamedTemporaryFile", side_effect=OSError("full")):
            outcome = backends.compile_unit(self.backend("wine"), job, "src/a.cpp", run=run)
        run.assert_not_called()
        self.assertEqual(outcome, (False, ["cannot create compiler output file: full"]))

    def test_wine_compile_returns_while_a_service_holds_the_output(self):
        """A synthetic compiler leaves a child holding its stdout, as a Wine service can."""
        job = self.root / "job"
        write(job / "src/a.cpp", b"// msvcstl\nint a;\n")
        write(self.root / "vc/Vc7/bin/cl.exe", b"""\
import os, subprocess, sys, time
from pathlib import Path
mode = os.environ["FAKE_CL_MODE"]
if mode == "hang":
    time.sleep(60)
ticket = Path(os.environ["FAKE_CL_HOLDER"])
ticket.touch()
watch = '''import sys, time
from pathlib import Path
deadline = time.monotonic() + 20
while Path(sys.argv[1]).exists() and time.monotonic() < deadline:
    time.sleep(0.05)
'''
subprocess.Popen([sys.executable, "-c", watch, str(ticket)],
                 stdin=subprocess.DEVNULL, stdout=1, stderr=2)
sys.stdout.write("Note: including file: header.h\\n")
sys.stdout.write("src\\\\a.cpp(2) : error C2065: 'x' : undeclared\\n")
sys.stdout.flush()
if mode == "success":
    Path("obj/src_a.cpp.obj").write_bytes(b"obj")
sys.exit(0 if mode == "success" else 2)
""")
        backend = backends.CompilerBackend("wine", self.roots, overlay=self.root / "overlay", wine=sys.executable)
        names = []
        real = tempfile.NamedTemporaryFile

        def recording(*args, **kwargs):
            log = real(*args, **kwargs)
            names.append(Path(log.name))
            return log

        expected = {"error": (False, ["src\\a.cpp(2) : error C2065: 'x' : undeclared"]),
                    "success": (True, []), "hang": (False, ["cl.exe did not finish within 2 s"])}
        for mode, outcome in expected.items():
            ticket = self.root / ("holder-" + mode)
            self.addCleanup(ticket.unlink, missing_ok=True)
            with self.subTest(mode=mode), mock.patch.dict(os.environ, {
                    "FAKE_CL_MODE": mode, "FAKE_CL_HOLDER": str(ticket)}), \
                    mock.patch.object(tempfile, "NamedTemporaryFile", recording):
                started = time.monotonic()
                result = backends.compile_unit(backend, job, "src/a.cpp", timeout=2 if mode == "hang" else 30)
                elapsed = time.monotonic() - started
                self.assertEqual(result, outcome)
                self.assertLess(elapsed, 15)
                self.assertEqual(ticket.exists(), mode != "hang")
                ticket.unlink(missing_ok=True)
                deadline = time.monotonic() + 10
                while names[-1].exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertFalse(names[-1].exists())


def judge_doc(rows, *, error=None, tu="src/a.cpp"):
    item = {"tu": tu, "rows": rows, "gates": [], "expected": [], "verification_blockers": [],
            "object_verified": False}
    if error:
        item["error"] = error
    return {"summary": {}, "results": [item]}


class OrchestrationTests(unittest.TestCase):
    def run_main(self, *, gate_status="pass", base_rows=None, head_rows=None, head_error=None, refusals=(),
                 extra=()):
        calls = []
        plan = precheck.Plan("b", "h", changed=["src/a.cpp"], affected=["src/a.cpp"], refusals=list(refusals))

        def judge_factory(backend, config, repo, image):
            def judge(revision, tus, objects):
                calls.append((backend, revision, tuple(tus)))
                return judge_doc(base_rows if len(calls) == 1 else head_rows,
                                 error=None if len(calls) == 1 else head_error)
            return judge

        with mock.patch.object(precheck, "check_local_main"), \
                mock.patch("sys.stdout", new_callable=io.StringIO):
            code = precheck.main(["--backend", "host", "--base", "HEAD", *extra],
                                 gate=lambda repo, base, head: (gate_status, "report"),
                                 planner=lambda repo, base, head: plan, judge_factory=judge_factory,
                                 toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        return code, calls

    def test_gate_failure_stops_before_judging(self):
        code, calls = self.run_main(gate_status="fail")
        self.assertEqual(code, 1)
        self.assertEqual(calls, [])

    def test_header_preview_failure_stops_before_judging(self):
        calls = []
        plan = precheck.Plan("b", "h", changed=["include/a.h"], affected=["src/a.cpp"])
        with mock.patch.object(precheck, "has_changed_headers", return_value=True), \
                mock.patch.object(precheck, "check_local_main"), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = precheck.main(["--backend", "host", "--base", "HEAD"],
                                 gate=lambda *a: ("pass", ""),
                                 header_preview=lambda *a: ("fail", "include/a.h:1 [H8] bad"),
                                 planner=lambda *a: plan,
                                 judge_factory=lambda *a, **k: calls.append("judge"),
                                 toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        self.assertEqual(code, 1)
        self.assertEqual(calls, [])
        self.assertIn("HEADER PREVIEW FAIL", out.getvalue())

    def test_header_preview_pass_with_held_continues_to_judging(self):
        preview_calls = []
        judge_calls = []
        plan = precheck.Plan("b", "h", changed=["include/a.h"], affected=["src/a.cpp"])
        rows = [{"rva": "0x401000", "status": "MATCH", "name": "A::f"}]

        def judge_factory(backend, config, repo, image):
            def judge(revision, tus, objects):
                judge_calls.append(revision)
                return judge_doc(rows)
            return judge

        with mock.patch.object(precheck, "has_changed_headers", return_value=True), \
                mock.patch.object(precheck, "check_local_main"), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = precheck.main(["--backend", "host", "--base", "HEAD"],
                                 gate=lambda *a: ("pass", ""),
                                 header_preview=lambda *a: (preview_calls.append(a) or ("pass", "Header preview: pass (held pending hosted Boat evidence: H4)")),
                                 planner=lambda *a: plan,
                                 judge_factory=judge_factory,
                                 toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        self.assertEqual(code, 0)
        self.assertEqual(len(preview_calls), 1)
        self.assertEqual(len(judge_calls), 2)
        self.assertIn("held pending hosted Boat evidence: H4", out.getvalue())

    def test_skip_gate_skips_header_preview_and_src_only_skips_header_preview(self):
        preview_calls = []
        plan = precheck.Plan("b", "h", changed=["include/a.h"], affected=["src/a.cpp"])
        rows = [{"rva": "0x401000", "status": "MATCH", "name": "A::f"}]
        judge_factory = lambda *a, **k: (lambda rev, tus, obj: judge_doc(rows))
        with mock.patch.object(precheck, "has_changed_headers", return_value=True), \
                mock.patch.object(precheck, "check_local_main"), \
                mock.patch("sys.stdout", new_callable=io.StringIO):
            code = precheck.main(["--backend", "host", "--base", "HEAD", "--skip-gate"],
                                 gate=lambda *a: ("fail", "should not run"),
                                 header_preview=lambda *a: (preview_calls.append(a) or ("fail", "should not run")),
                                 planner=lambda *a: plan,
                                 judge_factory=judge_factory,
                                 toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        self.assertEqual(code, 0)
        self.assertEqual(preview_calls, [])

        # Without --skip-gate on a src/-only change (has_changed_headers == False), header_preview is not called.
        with mock.patch.object(precheck, "has_changed_headers", return_value=False), \
                mock.patch.object(precheck, "check_local_main"), \
                mock.patch("sys.stdout", new_callable=io.StringIO):
            code2 = precheck.main(["--backend", "host", "--base", "HEAD"],
                                  gate=lambda *a: ("pass", ""),
                                  header_preview=lambda *a: (preview_calls.append(a) or ("fail", "should not run")),
                                  planner=lambda *a: plan,
                                  judge_factory=judge_factory,
                                  toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        self.assertEqual(code2, 0)
        self.assertEqual(preview_calls, [])

    def test_intake_refusal_stops_before_judging(self):
        code, calls = self.run_main(refusals=[("new_tu", "src/b.cpp")])
        self.assertEqual(code, 1)
        self.assertEqual(calls, [])

    def test_no_regression_passes(self):
        rows = [{"rva": "0x401000", "status": "MATCH", "name": "A::f"}]
        code, calls = self.run_main(base_rows=[{"rva": "0x401000", "status": "PARTIAL", "pct": 50.0}],
                                    head_rows=rows)
        self.assertEqual(code, 0)
        head = precheck.git(precheck.REPO_ROOT, "rev-parse", "HEAD")
        self.assertEqual(calls, [("host", head, ("src/a.cpp",)), ("host", head, ("src/a.cpp",))])

    def test_lost_match_fails(self):
        code, _ = self.run_main(base_rows=[{"rva": "0x401000", "status": "MATCH"}],
                                head_rows=[{"rva": "0x401000", "status": "PARTIAL", "pct": 90.0}])
        self.assertEqual(code, 1)

    def test_new_compile_error_fails(self):
        code, _ = self.run_main(base_rows=[{"rva": "0x401000", "status": "MATCH"}],
                                head_rows=[{"rva": "0x401000", "status": "COMPILE_ERROR"}],
                                head_error="error C2065")
        self.assertEqual(code, 1)

    def test_json_report(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = Path(scratch) / "r.json"
            code, _ = self.run_main(base_rows=[{"rva": "0x401000", "status": "MATCH"}],
                                    head_rows=[{"rva": "0x401000", "status": "MATCH"}], extra=["--json", str(out)])
            self.assertEqual(code, 0)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["rules"], [])
            self.assertEqual(data["functions"][0]["label"], "PASS")

    def test_setup_error_exit_code(self):
        def missing(path):
            raise precheck.SetupError("no toolchain configuration")

        with mock.patch("sys.stdout", new_callable=io.StringIO), \
                mock.patch("sys.stderr", new_callable=io.StringIO):
            code = precheck.main(["--backend", "host", "--base", "HEAD"], gate=lambda *a: ("pass", ""),
                                 planner=lambda *a: precheck.Plan("b", "h", ["src/a.cpp"], ["src/a.cpp"]),
                                 toolchain=missing)
        self.assertEqual(code, 2)

    def test_verdict_labels(self):
        verdict = precheck.judge_verdict(
            judge_doc([{"rva": "0x1", "status": "MATCH"}, {"rva": "0x2", "status": "PARTIAL", "pct": 10.0},
                       {"rva": "0x3", "status": "MATCH"}]),
            judge_doc([{"rva": "0x1", "status": "MATCH"}, {"rva": "0x2", "status": "MATCH"},
                       {"rva": "0x3", "status": "MISSING"}]),
            ["src/a.cpp"])
        labels = {row["rva"]: row["label"] for row in verdict["functions"]}
        self.assertEqual(labels, {"0x1": "PASS", "0x2": "PASS (gained)", "0x3": "MISMATCH (lost MATCH)"})
        self.assertIn("regression", verdict["rules"])
        self.assertEqual(verdict["counts"]["gained"], 1)
        self.assertEqual(verdict["counts"]["lost_credit"], 1)

    def test_host_runner_uses_a_minimal_environment(self):
        with tempfile.TemporaryDirectory() as scratch:
            seen = []

            def run(argv, **kwargs):
                seen.append((argv, kwargs))
                return subprocess.CompletedProcess(argv, 0, json.dumps({"summary": {}, "results": []}), "")

            config = {"roots": {"vc71": "/vc", "runner": "/runner"}, "demangler": "/d"}
            with mock.patch.dict(os.environ, {"BFME_JUDGE_STATE": scratch, "SOME_DISPATCH_SETTING": "1"}):
                runner = precheck.JudgeRunner("host", config, precheck.REPO_ROOT, run=run)
                self.assertEqual(runner("abc", ["src/a.cpp"]), {"summary": {}, "results": []})
            # A fresh state directory: the Wine prefix is initialized first, then the judge runs.
            self.assertEqual([call[0][0] for call in seen[:2]], ["wineboot", "wineserver"])
            self.assertEqual(Path(seen[0][1]["env"]["WINEPREFIX"]), Path(scratch) / "wine")
            argv, kwargs = seen[2]
            self.assertEqual(argv[2:], ["--json", "abc", "src/a.cpp"])
            self.assertNotIn("SOME_DISPATCH_SETTING", kwargs["env"])
            self.assertEqual(kwargs["env"]["BFME_JUDGE_DEMANGLER"], "/d")
            self.assertEqual(Path(kwargs["env"]["BFME_JUDGE_WINEPREFIX"]), Path(scratch) / "wine")

    def test_parse_judge_output(self):
        doc = {"summary": {}, "results": []}
        self.assertEqual(precheck.parse_judge_output("[farm] note\n" + json.dumps(doc) + "\n"), doc)
        with self.assertRaises(precheck.SetupError):
            precheck.parse_judge_output("no json")

    def test_compile_only_regression(self):
        plan = precheck.Plan("b", "h", ["src/a.cpp"], ["src/a.cpp", "src/b.cpp"])
        outcomes = {("base", "src/a.cpp"): (True, []), ("head", "src/a.cpp"): (False, ["error C2065"]),
                    ("base", "src/b.cpp"): (False, ["old"]), ("head", "src/b.cpp"): (False, ["old"])}
        verdict = precheck.compile_verdict(
            None, "/repo", plan, export=lambda repo, revision, job: None,
            compile_unit=lambda backend, job, tu: outcomes[(Path(job).name, tu)])
        self.assertEqual(verdict["regressions"], ["src/a.cpp"])
        self.assertEqual(verdict["rules"], ["compile"])
        self.assertEqual(verdict["units"]["src/b.cpp"]["base"], "COMPILE ERROR")


def coff_object(label, *, body=b"\x55\x8b\xec\xc3", extra=()):
    """A real COFF object whose unwind code carries LABEL and calls a second local label."""
    target = "$L" + str(int(label[2:]) + 1)
    return build_coff_obj([
        {"symbol": label, "storage": 3, "data": body + b"\xe9\0\0\0\0", "relocs": [(len(body) + 1, 20, target)]},
        {"symbol": target, "storage": 3, "data": b"\x90\xc3"},
        *({"symbol": name, "data": b"\xc3"} for name in extra)])


class LocalLabelTests(unittest.TestCase):
    """Shifted $L<n> labels compare through real COFF objects, as hosted Boat compares them."""

    TU = "src/a.cpp"

    def run_main(self, base, head):
        """Run main with one (rejected symbols, COFF bytes or None) pair per side."""
        sides, seen = iter((base, head)), []

        def judge(revision, tus, objects):
            symbols, data = next(sides)
            seen.append(objects)
            self.assertEqual(list(objects.iterdir()), [])
            if data is not None:
                (objects / "src_a.cpp.obj").write_bytes(data)
            document = judge_doc([{"rva": "0x401000", "status": "MATCH"}], tu=self.TU)
            document["results"][0].update(
                unexpected_symbols=list(symbols),
                rejected_extras=[{"symbol": name, "why": "no retail identity"} for name in symbols])
            return document

        plan = precheck.Plan("b", "h", changed=["include/a.h"], affected=[self.TU])
        with mock.patch.object(precheck, "check_local_main"), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            code = precheck.main(["--backend", "host", "--base", "HEAD"], gate=lambda *a: ("pass", ""),
                                 planner=lambda *a: plan, judge_factory=lambda *a, **k: judge,
                                 toolchain=lambda path: {"roots": {"vc71": "/vc"}})
        self.assertEqual(len(set(seen)), 2)
        self.assertFalse(any(path.exists() for path in seen), "temporary objects must be removed")
        return code, out.getvalue()

    def test_shifted_label_with_equal_code_passes(self):
        code, text = self.run_main((["$L9622"], coff_object("$L9622")), (["$L9624"], coff_object("$L9624")))
        self.assertEqual(code, 0, text)
        self.assertIn("PASS: no regression against the base.", text)

    def test_shifted_label_with_different_code_fails(self):
        changed = coff_object("$L9624", body=b"\x55\x8b\xed\xc3")
        code, text = self.run_main((["$L9622"], coff_object("$L9622")), (["$L9624"], changed))
        self.assertEqual(code, 1)
        self.assertIn("REGRESSION: unexpected-code", text)

    def test_same_label_with_different_code_fails(self):
        changed = coff_object("$L9622", body=b"\x55\x8b\xed\xc3")
        code, text = self.run_main((["$L9622"], coff_object("$L9622")), (["$L9622"], changed))
        self.assertEqual(code, 1)
        self.assertIn("REGRESSION: unexpected-code", text)

    def test_new_symbol_fails_beside_a_shifted_label(self):
        name = "?fresh@@YAXXZ"
        code, text = self.run_main((["$L9622"], coff_object("$L9622")),
                                   (["$L9624", name], coff_object("$L9624", extra=[name])))
        self.assertEqual(code, 1)
        self.assertIn("REGRESSION: unexpected-code", text)
        self.assertIn(f"unexpected emitted code symbol `{name}`", text)
        self.assertNotIn("$L9624", text)

    def test_missing_or_unreadable_object_fails_closed(self):
        good = coff_object("$L9622"), coff_object("$L9624")
        for base, head in ((None, None), (None, good[1]), (good[0], None), (good[0], b"not COFF")):
            with self.subTest(base=base is not None, head=head):
                code, text = self.run_main((["$L9622"], base), (["$L9624"], head))
                self.assertEqual(code, 1)
                self.assertIn("REGRESSION: unexpected-code", text)

    def test_objects_are_removed_when_the_judge_fails(self):
        seen = []

        def judge(revision, tus, objects):
            seen.append(objects)
            raise precheck.SetupError("judge.py exited 1")

        with self.assertRaises(precheck.SetupError):
            precheck.judge_sides(judge, "b", "h", precheck.Plan("b", "h", affected=[self.TU]))
        self.assertFalse(seen[0].exists())

    def test_judge_exports_fresh_and_cached_objects_only(self):
        export = backends.load_judge_rules({"Path": Path, "shutil": shutil}, backends.JUDGE,
                                           ("export_objects",))["export_objects"]
        with tempfile.TemporaryDirectory() as scratch:
            job, entry, out = (Path(scratch) / name for name in ("job", "entry", "out"))
            write(job / "obj" / "src_fresh.cpp.obj", b"fresh")
            write(job / "obj" / "src_error.cpp.obj", b"partial")
            write(entry / "object.obj", b"cached")
            write(out / "src_gone.cpp.obj", b"stale")
            cached = {"tu": "src/cached.cpp", "cache_hit": True, "cache_artifact": str(entry)}
            export(out, job, [{"tu": "src/fresh.cpp"}, cached, {"tu": "src/gone.cpp"},
                              {"tu": "src/error.cpp", "error": "error C2065"}])
            self.assertEqual({path.name: path.read_bytes() for path in out.iterdir()},
                             {"src_fresh.cpp.obj": b"fresh", "src_cached.cpp.obj": b"cached"})
            export(out, None, [cached])  # every unit was cached, so the judge made no job directory


class PlanTests(unittest.TestCase):
    """The include closure and refusals come from ci/managed-check/intake.py on a real Git repository."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.repo = Path(self.scratch.name)
        self.git("init", "-q", "-b", "main")
        write(self.repo / "include/x.h", b"int x();\n")
        write(self.repo / "src/a.cpp", b'#include "x.h"\nint a;\n')
        write(self.repo / "src/b.cpp", b"int b;\n")
        write(self.repo / "expected/a.cpp.json", b"{}\n")
        write(self.repo / "expected/b.cpp.json", b"{}\n")
        self.base = self.commit("base")

    def tearDown(self):
        self.scratch.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t",
                               *args], capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def test_header_change_affects_includers(self):
        write(self.repo / "include/x.h", b"int x(int);\n")
        plan = precheck.plan_changes(self.repo, self.base, self.commit("head"))
        self.assertEqual(plan.changed, ["include/x.h"])
        self.assertEqual(plan.affected, ["src/a.cpp"])
        self.assertEqual(plan.refusals, [])
        self.assertEqual(plan.route, "compile")

    def test_new_unit_is_refused(self):
        write(self.repo / "src/c.cpp", b"int c;\n")
        plan = precheck.plan_changes(self.repo, self.base, self.commit("head"))
        self.assertIn(("new_tu", "src/c.cpp"), plan.refusals)

    def test_non_source_paths_are_left_to_the_gate(self):
        write(self.repo / "docs/note.md", b"x\n")
        plan = precheck.plan_changes(self.repo, self.base, self.commit("head"))
        self.assertEqual((plan.changed, plan.affected), ([], []))

    def test_run_header_preview_catches_h8_noinline_and_reports_held_candidates(self):
        # Src-only edit does not trigger header preview.
        write(self.repo / "src/b.cpp", b"int b = 1;\n")
        src_head = self.commit("src-only")
        self.assertFalse(precheck.has_changed_headers(self.repo, self.base, src_head))

        # H8 __declspec(noinline) violation in include/ fails header preview.
        write(self.repo / "include/x.h", b"struct Foo { __declspec(noinline) int x(); };\n")
        bad_head = self.commit("bad-header")
        self.assertTrue(precheck.has_changed_headers(self.repo, self.base, bad_head))
        status, report = precheck.run_header_preview(self.repo, self.base, bad_head)
        self.assertEqual(status, "fail")
        self.assertIn("[H8]", report)
        self.assertIn("include/x.h:1", report)

        # Removing a declaration without Removed-Declaration stays pass (held pending hosted Boat) with note.
        write(self.repo / "include/x.h", b"// removed x\n")
        held_head = self.commit("removed-decl")
        status2, report2 = precheck.run_header_preview(self.repo, self.base, held_head)
        self.assertEqual(status2, "pass")
        self.assertIn("held pending hosted Boat evidence", report2)
        self.assertIn("Removed-Declaration", report2)

    def test_fork_precheck_workflow_syncs_main_and_skips_duplicate_gate(self):
        wf = (precheck.REPO_ROOT / ".github" / "workflows" / "fork-precheck.yml").read_text(encoding="utf-8")
        self.assertIn("git branch -f main upstream/main", wf)
        self.assertIn("git merge-base upstream/main HEAD", wf)
        self.assertIn("--skip-gate", wf)


class SetupToolchainTests(unittest.TestCase):
    def test_default_cache_dir(self):
        self.assertEqual(
            setup_toolchain.default_cache_dir({"LOCALAPPDATA": r"C:\Users\me\AppData\Local"}, "nt"),
            Path(r"C:\Users\me\AppData\Local") / "bfme2-rebuild" / "toolchain",
        )
        self.assertEqual(
            setup_toolchain.default_cache_dir({}, "posix", home="/u/me"),
            Path("/u/me/.cache/bfme2-rebuild/toolchain"),
        )
        self.assertEqual(
            setup_toolchain.default_cache_dir({setup_toolchain.CACHE_ENV: "/custom/tc"}, "posix"),
            Path("/custom/tc"),
        )

    def test_refuses_cache_inside_checkout(self):
        with tempfile.TemporaryDirectory() as scratch:
            fake_repo = Path(scratch) / "repo"
            fake_repo.mkdir()
            with self.assertRaises(setup_toolchain.ToolchainSetupError):
                setup_toolchain.setup(
                    cache_dir=fake_repo / "tc",
                    config_file=Path(scratch) / "cfg.json",
                    repo_root=fake_repo,
                    quiet=True,
                )

    def test_sparse_fetch_verifies_and_saves_config(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            cache = root / "cache"
            config = root / "cfg" / "toolchain.json"
            manifest = vt.parse_manifest(fake_manifest_text())
            rev = "a" * 40
            commands = []

            def fake_run(argv, **kwargs):
                commands.append(argv)
                if "clone" in argv and "open-bfme-1" in argv[-1]:
                    b1 = Path(argv[-1])
                    vs = b1 / "inputs" / "toolchains" / "vs2003"
                    vc = vs / "Program Files" / "Microsoft Visual Studio .NET 2003"
                    for rel, data in FAKE_FILES.items():
                        if rel.startswith("vc/"):
                            write(vc / rel[len("vc/"):], data)
                        elif rel.startswith("vcruntime/"):
                            write(vs / rel[len("vcruntime/"):], data)
                elif "checkout" in argv and "FETCH_HEAD" in argv:
                    b2 = Path(argv[2])
                    (b2 / "tools").mkdir(parents=True, exist_ok=True)
                    (b2 / "vendor" / "stlport-4.6" / "stlport").mkdir(parents=True, exist_ok=True)
                elif "rev-parse" in argv and "HEAD" in argv:
                    return subprocess.CompletedProcess(argv, 0, rev + "\n", "")
                return subprocess.CompletedProcess(argv, 0, "", "")

            with mock.patch.object(vt, "load_manifest", return_value=manifest), \
                    mock.patch.object(vt, "DXSDK_MANIFEST", root / "no-dxsdk.manifest"):
                result = setup_toolchain.setup(
                    cache_dir=cache,
                    config_file=config,
                    runner_rev=rev,
                    build_demangler=False,
                    run=fake_run,
                    quiet=True,
                )
                self.assertTrue(result["ok"])
                self.assertEqual(result["cl_sha256"], sha(b"cl"))
                self.assertTrue(config.is_file())
                data = vt.load_config(config)
                self.assertEqual(data["cl_sha256"], sha(b"cl"))
                self.assertTrue(any("core.autocrlf=false" in arg for cmd in commands for arg in cmd))
                self.assertTrue(any(rev in cmd for cmd in commands))

                # Second run reuses the verified sparse checkouts without re-cloning.
                commands.clear()
                result2 = setup_toolchain.setup(
                    cache_dir=cache,
                    config_file=config,
                    runner_rev=rev,
                    build_demangler=False,
                    run=fake_run,
                    quiet=True,
                )
                self.assertTrue(result2["ok"])
                self.assertFalse(any("clone" in cmd for cmd in commands))

    def test_load_toolchain_auto_setup_and_opt_out(self):
        with tempfile.TemporaryDirectory() as scratch:
            missing_cfg = Path(scratch) / "toolchain.json"
            with mock.patch.object(vt, "config_path", return_value=missing_cfg):
                with self.assertRaises(precheck.SetupError):
                    precheck.load_toolchain(None, auto_setup=False)

                called = []

                def fake_setup(*, config_file):
                    called.append(config_file)
                    raise setup_toolchain.ToolchainSetupError("offline")

                with mock.patch.object(setup_toolchain, "setup", side_effect=fake_setup):
                    with self.assertRaises(precheck.SetupError) as caught:
                        precheck.load_toolchain(None, auto_setup=True)
                    self.assertEqual(called, [missing_cfg])
                    self.assertIn("setup_toolchain.py", str(caught.exception))


def host_runner(config=None, run=subprocess.run):
    """A host JudgeRunner that needs no Git checkout."""
    with mock.patch.object(precheck, "git_common_dir", return_value=Path("/repo/.git")):
        return precheck.JudgeRunner("host", config or {"roots": {"vc71": "/vc"}}, precheck.REPO_ROOT, run=run)


def booting(run, booted=None):
    """Wrap RUN: wineboot and wineserver succeed (recording the prefix name in BOOTED)."""
    def wrapped(argv, **kwargs):
        if argv[0] in ("wineboot", "wineserver"):
            if booted is not None:
                booted.append((argv[0], Path(kwargs["env"]["WINEPREFIX"]).name))
            return subprocess.CompletedProcess(argv, 0)
        return run(argv, **kwargs)
    return wrapped


def bound_doc(revision, rows, *, tu="src/a.cpp", verdict="d" * 64, error=None):
    document = judge_doc(rows, tu=tu, error=error)
    document["summary"].update(sha=revision, tus=1, verdict_sha256=verdict)
    return document


class HostPairTests(unittest.TestCase):
    """Concurrent paired host judgments and shared Wine prefix setup, with synthetic judges only."""

    def test_overlap_respects_worker_limit_cache_keys_and_serial_fallback(self):
        runner = host_runner()
        src = precheck.Plan("b", "h", ["src/a.cpp"], ["src/a.cpp"])
        for setting, count, allowed in (("1", 1, False), ("2", 1, True), ("3", 2, False),
                                        ("4", 2, True), ("invalid", 1, False), ("32", 9, False)):
            paths = [f"src/{i}.cpp" for i in range(count)]
            with self.subTest(setting=setting, count=count), mock.patch.dict(
                    os.environ, {"JUDGE_WORKERS": setting, "BFME_PRECHECK_SERIAL": "0"}):
                self.assertEqual(runner.can_overlap(precheck.Plan("b", "h", paths, paths)), allowed)
        with mock.patch.dict(os.environ, {"JUDGE_WORKERS": "4", "BFME_PRECHECK_SERIAL": "1"}):
            self.assertFalse(runner.can_overlap(src))
        with mock.patch.dict(os.environ, {"JUDGE_WORKERS": "4", "BFME_PRECHECK_SERIAL": "0", "JUDGE_CACHE": "1"}):
            for backend in ("wsl", "docker"):
                with mock.patch.object(precheck, "git_common_dir", return_value=Path("/repo/.git")):
                    other = precheck.JudgeRunner(backend, {}, precheck.REPO_ROOT)
                self.assertFalse(other.can_overlap(src))
            header = precheck.Plan("b", "h", ["include/a.h"], ["src/a.cpp"])
            self.assertTrue(runner.can_overlap(src))
            self.assertFalse(runner.can_overlap(header))  # an unchanged includer shares its request key
            for disabled in ("off", "false", "no"):  # only the exact "0" counts as disabled here
                with mock.patch.dict(os.environ, {"JUDGE_CACHE": disabled}):
                    self.assertFalse(runner.can_overlap(header))
            with mock.patch.dict(os.environ, {"JUDGE_CACHE": "0"}):
                self.assertTrue(runner.can_overlap(header))

    def test_non_runner_judges_stay_serial(self):
        order = []

        def judge(revision, tus, objects):
            order.append(revision)
            return judge_doc([{"rva": "0x401000", "status": "MATCH"}])

        with mock.patch.dict(os.environ, {"JUDGE_WORKERS": "12", "BFME_PRECHECK_SERIAL": "0"}):
            precheck.judge_sides(judge, "b", "h", precheck.Plan("b", "h", ["src/a.cpp"], ["src/a.cpp"]))
        self.assertEqual(order, ["b", "h"])

    def test_host_pair_runs_together_boots_once_and_keeps_side_order(self):
        plan = precheck.Plan("b", "h", ["src/a.cpp"], ["src/a.cpp"])
        for fault in (None, "head failed", "wrong revision", "other checker"):
            booted, exports = [], {}
            together = threading.Barrier(2, timeout=10)
            head_done = threading.Event()

            def run(argv, **kwargs):
                self.assertEqual([step for step, _ in booted], ["wineboot", "wineserver"])
                self.assertEqual(argv[2:4], ["--json", "--obj-dir"])
                self.assertEqual(argv[6:], plan.affected)
                self.assertEqual(kwargs["env"]["JUDGE_CACHE"], "1")
                objects, revision = Path(argv[4]), argv[5]
                exports[revision] = objects
                self.assertEqual(objects.parent.name, {"b": "base", "h": "head"}[revision])
                together.wait()  # both judges are running at once
                if revision == "h":
                    head_done.set()
                    if fault == "head failed":
                        return subprocess.CompletedProcess(argv, 1, "", "head failed")
                else:
                    self.assertTrue(head_done.wait(10))  # base finishes last but is still reported first
                label = "$L9622" if revision == "b" else "$L9624"
                (objects / "src_a.cpp.obj").write_bytes(coff_object(label))
                document = bound_doc("b" if fault == "wrong revision" else revision,
                                     [{"rva": "0x401000", "status": "PARTIAL" if revision == "b" else "MATCH"}],
                                     verdict="e" * 64 if fault == "other checker" and revision == "h" else "d" * 64)
                document["results"][0].update(unexpected_symbols=[label],
                                              rejected_extras=[{"symbol": label, "why": "no retail identity"}])
                return subprocess.CompletedProcess(argv, 0, json.dumps(document), "")

            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as state, mock.patch.dict(
                    os.environ, {"BFME_JUDGE_STATE": state, "BFME_PRECHECK_SERIAL": "0",
                                 "JUDGE_WORKERS": "2", "JUDGE_CACHE": "1"}):
                runner = host_runner(run=booting(run, booted))
                if fault:
                    with self.assertRaisesRegex(precheck.SetupError,
                                                "head failed|identify revision h|verdict identity"):
                        precheck.judge_sides(runner, "b", "h", plan)
                else:
                    verdict = precheck.judge_sides(runner, "b", "h", plan)
                    self.assertEqual(verdict["counts"]["gained"], 1)
                    self.assertEqual(verdict["rules"], [])
                self.assertEqual(booted, [("wineboot", "wine"), ("wineserver", "wine")])
                self.assertEqual(len(set(exports.values())), 2)
                self.assertFalse(any(path.exists() for path in exports.values()))

    def test_overlapped_and_serial_pairs_reach_the_same_verdict(self):
        """Receipt parity: the same judge documents and objects give the same verdict either way."""
        plan = precheck.Plan("b", "h", ["src/a.cpp", "src/b.cpp"], ["src/a.cpp", "src/b.cpp"])
        rows = {"b": {"src/a.cpp": [{"rva": "0x401000", "status": "MATCH"}],
                      "src/b.cpp": [{"rva": "0x402000", "status": "PARTIAL", "pct": 40.0}]},
                "h": {"src/a.cpp": [{"rva": "0x401000", "status": "PARTIAL", "pct": 90.0}],
                      "src/b.cpp": [{"rva": "0x402000", "status": "MATCH", "name": "B::g"}]}}
        labels = {"b": ("$L9622", "$L100"), "h": ("$L9624", "$L102")}

        def run(argv, **kwargs):
            objects, revision, tus = Path(argv[4]), argv[5], argv[6:]
            results = []
            for tu, label in zip(tus, labels[revision], strict=True):
                (objects / (tu.replace("/", "_") + ".obj")).write_bytes(coff_object(label))
                item = bound_doc(revision, rows[revision][tu], tu=tu)["results"][0]
                item.update(unexpected_symbols=[label], rejected_extras=[{"symbol": label, "why": "no retail identity"}])
                results.append(item)
            document = {"summary": {"sha": revision, "tus": len(tus), "verdict_sha256": "d" * 64}, "results": results}
            return subprocess.CompletedProcess(argv, 0, json.dumps(document), "")

        verdicts, modes = {}, {}
        for serial in ("1", "0"):
            with tempfile.TemporaryDirectory() as state, mock.patch.dict(
                    os.environ, {"BFME_JUDGE_STATE": state, "BFME_PRECHECK_SERIAL": serial,
                                 "JUDGE_WORKERS": "4", "JUDGE_CACHE": "1"}):
                runner = host_runner(run=booting(run))
                modes[serial] = runner.can_overlap(plan)
                verdicts[serial] = precheck.judge_sides(runner, "b", "h", plan)
        self.assertEqual(modes, {"1": False, "0": True})
        self.assertEqual(json.dumps(verdicts["1"], sort_keys=True, default=list),
                         json.dumps(verdicts["0"], sort_keys=True, default=list))
        self.assertIn("regression", verdicts["0"]["rules"])
        self.assertEqual(verdicts["0"]["counts"]["gained"], 1)

    def test_every_judge_must_cover_each_requested_unit_once(self):
        plan = precheck.Plan("b", "h", ["src/a.cpp"], ["src/a.cpp", "src/b.cpp"])
        for names in (["src/a.cpp"], ["src/a.cpp", "src/a.cpp"], ["src/a.cpp", "src/c.cpp"]):
            def judge(revision, tus, objects):
                return {"results": [judge_doc([], tu=tu)["results"][0] for tu in names]}

            with self.subTest(names=names), self.assertRaisesRegex(precheck.SetupError, "requested units"):
                precheck.judge_sides(judge, "b", "h", plan)

    def test_serial_runner_results_are_bound_to_revision_and_checker(self):
        plan = precheck.Plan("b", "h", ["include/a.h"], ["src/a.cpp"])  # unchanged includer: serial
        for fault in ("revision", "checker", "missing checker", "malformed checker"):
            def run(argv, **kwargs):
                revision = argv[-2]
                document = bound_doc("x" if fault == "revision" and revision == "h" else revision,
                                     [{"rva": "0x401000", "status": "MATCH"}],
                                     verdict="e" * 64 if fault == "checker" and revision == "h" else "d" * 64)
                if fault == "missing checker":
                    del document["summary"]["verdict_sha256"]
                if fault == "malformed checker":
                    document["summary"]["verdict_sha256"] = "not a digest"
                return subprocess.CompletedProcess(argv, 0, json.dumps(document), "")

            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as state, mock.patch.dict(
                    os.environ, {"BFME_JUDGE_STATE": state, "BFME_PRECHECK_SERIAL": "0", "JUDGE_CACHE": "1"}):
                runner = host_runner(run=booting(run))
                self.assertFalse(runner.can_overlap(plan))
                with self.assertRaisesRegex(precheck.SetupError, "identify revision h|verdict identity"):
                    precheck.judge_sides(runner, "b", "h", plan)

    def test_custom_runners_keep_their_own_commands(self):
        class CustomRunner(precheck.JudgeRunner):
            def command(self, revision, tus, objects=None):
                raise AssertionError("overlap must not replace a custom command")

        with mock.patch.object(precheck, "git_common_dir", return_value=Path("/repo/.git")), \
                mock.patch.dict(os.environ, {"JUDGE_WORKERS": "4", "BFME_PRECHECK_SERIAL": "0"}):
            runner = CustomRunner("host", {}, precheck.REPO_ROOT)
            plan = precheck.Plan("b", "h", ["src/a.cpp"], ["src/a.cpp"])
            self.assertFalse(runner.can_overlap(plan))

    def test_wine_boot_uses_devnull_a_bounded_timeout_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as scratch:
            state = Path(scratch).resolve()
            seen = []

            def run_ok(argv, **kwargs):
                seen.append((list(argv), dict(kwargs)))
                return subprocess.CompletedProcess(argv, 0)

            with mock.patch.dict(os.environ, {"BFME_JUDGE_STATE": str(state)}):
                env = host_runner(run=run_ok)._host_env()
            self.assertEqual(Path(env["BFME_JUDGE_WINEPREFIX"]), state / "wine")
            self.assertEqual([argv for argv, _ in seen], [["wineboot", "-i"], ["wineserver", "-w"]])
            for _argv, kwargs in seen:
                self.assertNotIn("capture_output", kwargs)
                for stream in ("stdin", "stdout", "stderr"):
                    self.assertEqual(kwargs[stream], subprocess.DEVNULL)
                self.assertGreater(kwargs["timeout"], 0)
                self.assertLessEqual(kwargs["timeout"], precheck.WINE_BOOT_TIMEOUT)
                self.assertEqual(Path(kwargs["env"]["WINEPREFIX"]), state / "wine")
                self.assertEqual(kwargs["env"]["WINEDEBUG"], "-all")
            self.assertFalse((state / "wine" / ".bfme-boot-pending").exists())

            # A booted prefix needs neither the lock nor Wine.
            seen.clear()
            real_exists = Path.exists
            booted_drive = state / "wine" / "dosdevices/z:"
            with mock.patch.object(Path, "exists", lambda path: path == booted_drive or real_exists(path)), \
                    mock.patch.object(precheck, "_prefix_lock", side_effect=AssertionError("must not lock")), \
                    mock.patch.dict(os.environ, {"BFME_JUDGE_STATE": str(state)}):
                host_runner(run=run_ok)._host_env()
            self.assertEqual(seen, [])

            def raises(error):
                def run(argv, **kwargs):
                    raise error(argv) if error is FileNotFoundError else error(argv, 1)
                return run

            cases = (("wineboot timed out", raises(subprocess.TimeoutExpired)),
                     ("wineserver timed out", lambda argv, **kw: (
                         subprocess.CompletedProcess(argv, 0) if argv[0] == "wineboot"
                         else raises(subprocess.TimeoutExpired)(argv))),
                     ("cannot start wineboot", raises(FileNotFoundError)),
                     ("wineboot failed", lambda argv, **kw: subprocess.CompletedProcess(argv, 1)))
            for index, (message, run) in enumerate(cases):
                fresh = state / f"fail{index}"
                with self.subTest(case=message), mock.patch.dict(os.environ, {"BFME_JUDGE_STATE": str(fresh)}):
                    with self.assertRaisesRegex(precheck.SetupError, message):
                        host_runner(run=run)._host_env()
                    self.assertTrue((fresh / "wine" / ".bfme-boot-pending").is_dir())

    def test_interrupted_boot_retries_until_it_completes(self):
        with tempfile.TemporaryDirectory() as scratch:
            state = Path(scratch).resolve()
            drive = state / "wine" / "dosdevices/z:"
            calls = []
            real_exists = Path.exists

            def run(argv, **kwargs):
                calls.append(argv[0])
                if len(calls) == 2:  # Wine made its drive, then wineserver timed out
                    raise subprocess.TimeoutExpired(argv, 1)
                return subprocess.CompletedProcess(argv, 0)

            with mock.patch.dict(os.environ, {"BFME_JUDGE_STATE": str(state)}), \
                    mock.patch.object(Path, "exists", lambda path: (path == drive and bool(calls)) or real_exists(path)):
                runner = host_runner(run=run)
                with self.assertRaisesRegex(precheck.SetupError, "wineserver timed out"):
                    runner._host_env()
                self.assertTrue((state / "wine" / ".bfme-boot-pending").is_dir())
                runner._host_env()
                self.assertFalse((state / "wine" / ".bfme-boot-pending").exists())
                runner._host_env()
            self.assertEqual(calls, ["wineboot", "wineserver"] * 2)

    def test_concurrent_prefix_setup_boots_once_and_a_held_lock_times_out(self):
        with tempfile.TemporaryDirectory() as scratch:
            state = Path(scratch).resolve()
            drive = state / "wine" / "dosdevices/z:"
            made, calls, errors = threading.Event(), [], []
            inside = threading.Event()
            real_exists = Path.exists

            def run(argv, **kwargs):
                calls.append(argv[0])
                inside.set()
                if argv[0] == "wineserver":
                    time.sleep(0.3)  # let the other caller reach the lock
                    made.set()
                return subprocess.CompletedProcess(argv, 0)

            def worker():
                try:
                    host_runner(run=run)._host_env()
                except Exception as error:  # noqa: BLE001
                    errors.append(error)

            with mock.patch.dict(os.environ, {"BFME_JUDGE_STATE": str(state)}), \
                    mock.patch.object(Path, "exists", lambda path: (path == drive and made.is_set()) or real_exists(path)):
                first = threading.Thread(target=worker)
                first.start()
                self.assertTrue(inside.wait(10))
                second = threading.Thread(target=worker)
                second.start()
                first.join(10)
                second.join(10)
            self.assertEqual(errors, [])
            self.assertEqual(calls, ["wineboot", "wineserver"])

            held = state / "held"
            with precheck._prefix_lock(held.parent / f".{held.name}.lock"), \
                    mock.patch.object(precheck, "PREFIX_LOCK_TIMEOUT", 0.2), \
                    mock.patch.dict(os.environ, {"BFME_JUDGE_STATE": str(state)}):
                started = []
                runner = host_runner(run=lambda argv, **kw: started.append(argv))
                result = []
                thread = threading.Thread(target=lambda: result.append(
                    self._capture(runner._initialize_wine, {"BFME_JUDGE_WINEPREFIX": str(held)})))
                thread.start()
                thread.join(10)
            self.assertIsInstance(result[0], precheck.SetupError)
            self.assertIn("timed out waiting for the Wine prefix lock", str(result[0]))
            self.assertEqual(started, [])

    @staticmethod
    def _capture(function, *args):
        try:
            function(*args)
        except Exception as error:  # noqa: BLE001
            return error
        return None


if __name__ == "__main__":
    unittest.main()
