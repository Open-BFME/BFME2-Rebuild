"""PR-7a acceptance: the shared VC++ 7.1 lexer, the judge's source and object policy, its gate transport, and the
dormant unit-anchored object-drift comparator.

Live tests compile with the pinned VC++ 7.1 cl.exe 13.10.3077 from tools/local_check/setup_toolchain.py's
toolchain.json (native on Windows, Wine elsewhere). Without a toolchain they skip; BFME_REQUIRE_VC71=1 makes a
missing or failing compiler an error instead."""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
JUDGE = REPO / "tools" / "judge"
GATES = REPO / "tools" / "gates"
MANAGED_CHECK = REPO / "ci" / "managed-check"
for _path in (MANAGED_CHECK, JUDGE, GATES):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import common  # noqa: E402  (puts ci/managed-nt2 on the path for reporting)
import reporting  # noqa: E402
import cpp  # noqa: E402
import source_constructs as sc  # noqa: E402
import asm_policy  # noqa: E402
import binary_model as bm  # noqa: E402
import emission_policy as ep  # noqa: E402
import checker_identity  # noqa: E402

SKIRMISH = "src/Code/GameEngine/Source/GameLogic/SkirmishAI/SkirmishAI.cpp"
SB_SERVER = "src/gamespy-sdk/GameSpy/serverbrowsing/sb_server.c"
APT_UNPLACED = ("src/unk/G006D2D90.cpp", "src/unk/G006D3230.cpp", "src/unk/G006DBB20.cpp", "src/unk/G006DFDF0.cpp",
                "src/unk/G006E03A0.cpp", "src/unk/G006E6C00.cpp", "src/unk/O006D8A50.cpp", "src/unk/O006E01A0.cpp")
STRIPPED_PRAGMAS = ("inline_recursion", "section", "data_seg", "bss_seg", "const_seg", "check_stack",
                    "pointers_to_members", "vtordisp", "runtime_checks", "strict_gs_check", "fenv_access",
                    "float_control", "fp_contract")


def read_text(rel):
    return (REPO / rel).read_bytes().decode("utf-8", "replace")


def manifest(rel):
    out = {}
    for line in (REPO / rel).read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        out[name] = digest
    return out


def literal_pattern(path, name):
    """The pattern string of `NAME = re.compile(...)` in PATH, read without importing the module."""
    tree = ast.parse((REPO / path).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets] == [name]:
            return ast.literal_eval(node.value.args[0])
    raise AssertionError(f"{name} not found in {path}")


class Seals(unittest.TestCase):
    def test_placeholder_name_matches_progress_card(self):
        self.assertEqual(bm.PLACEHOLDER_NAME.pattern, literal_pattern("ci/progress/card.py", "PLACEHOLDER_NAME"))
        self.assertEqual(bm.PLACEHOLDER_NAME.flags, re.compile(bm.PLACEHOLDER_NAME.pattern).flags)

    def test_cpp_cross_seal(self):
        """tools/gates/cpp.py moves the checker pin (SHARED_GATES) and the progress seal together."""
        cpp_sha = hashlib.sha256((GATES / "cpp.py").read_bytes()).hexdigest()
        self.assertEqual(manifest("ci/progress/bundle.sha256")["../../tools/gates/cpp.py"], cpp_sha)
        self.assertEqual(checker_identity.SHARED_GATES, ["cpp.py"])
        self.assertEqual(common.PIN["checker"], checker_identity.verdict_digest(JUDGE))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            shutil.copytree(JUDGE, tmp / "judge", ignore=shutil.ignore_patterns("__pycache__"))
            (tmp / "gates").mkdir()
            (tmp / "gates" / "cpp.py").write_bytes((GATES / "cpp.py").read_bytes() + b"\n")
            self.assertNotEqual(checker_identity.verdict_digest(tmp / "judge"), common.PIN["checker"])

    def test_checker_pin_matches_verdict_digest(self):
        self.assertEqual(common.PIN["checker"], checker_identity.verdict_digest(JUDGE))

    def test_judge_manifest_lists_every_sealed_file(self):
        sealed = manifest("tools/judge/bundle.sha256")
        for name in ("bin/judge.py", "asm_policy.py", "asm_allowlist.py", "emission_policy.py", "binary_model.py",
                     "source_constructs.py"):
            self.assertEqual(sealed[name], hashlib.sha256((JUDGE / name).read_bytes()).hexdigest(), name)

    def test_import_boundary(self):
        """tools/judge imports the standard library, its own modules, runner-tools and only cpp.py from tools/gates;
        never ci/managed-check."""
        own = {p.stem for p in JUDGE.glob("*.py")} | {p.stem for p in (JUDGE / "runner-tools").glob("*.py")}
        allowed = set(sys.stdlib_module_names) | own | {"cpp", "fcntl", "capstone", "pefile"}
        managed = {p.stem for p in MANAGED_CHECK.glob("*.py")} - own - set(sys.stdlib_module_names)
        for path in list(JUDGE.glob("*.py")) + [JUDGE / "bin" / "judge.py"]:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = [node.module.split(".")[0]]
                for name in names:
                    self.assertIn(name, allowed, f"{path.name} imports {name}")
                    self.assertNotIn(name, managed, f"{path.name} imports ci/managed-check {name}")
        text = (JUDGE / "source_constructs.py").read_text(encoding="utf-8")
        imported = {n.split(".")[0] for n in re.findall(r"^(?:from|import)\s+([\w.]+)", text, re.M)}
        self.assertEqual(imported - set(sys.stdlib_module_names), {"cpp"})


class Lexer(unittest.TestCase):
    def test_vc71_splices_only_backslash_newline(self):
        self.assertEqual(cpp.SPLICE.pattern, r"\\\n")
        rules_text = read_text("tools/gates/rules.py")
        self.assertIn('_RAW_SPLICE = re.compile(rb"\\\\\\r?\\n")', rules_text)
        spaced = cpp.Source("#define A 1 \\  \nint b;\n")
        self.assertEqual([[t.value for t in spaced.tokens[a:b]] for a, b in spaced.directives()],
                         [["#", "define", "A", "1", "\\"]])
        joined = cpp.Source("#define A 1 \\\nint b;\n")
        self.assertEqual(len(list(joined.directives())), 1)
        self.assertEqual([t.value for t in joined.tokens], ["#", "define", "A", "1", "int", "b", ";"])

    def test_raw_strings_default_off(self):
        source = cpp.Source('const char *s = R"x(abc)x";\n')
        self.assertIn("R", source.ordered)

    def test_phase_three_directives(self):
        source = cpp.Source('#/*\n*/pragma optimize("", off)\nint x;\n#define A /* one\n two */ 1\nint y;\n')
        spans = [[t.value for t in source.tokens[a:b]] for a, b in source.directives()]
        self.assertEqual(spans, [["#", "pragma", "optimize", "(", '""', ",", "off", ")"], ["#", "define", "A", "1"]])
        self.assertEqual(sc.pragma_findings('#/*\n*/pragma optimize("", off)\n'), [("pragma", 'optimize ( "" , off )')])
        inline = cpp.Source("int x; /*\n*/ #pragma once\n")
        self.assertEqual(list(inline.directives()), [])


class SourcePolicy(unittest.TestCase):
    def phrases(self, text, label="src/x.cpp", macros=frozenset()):
        return sc.scan(text, label, macros=macros)

    def test_banned_keywords_every_spelling(self):
        for word in ("_asm", "__asm", "_emit", "__emit", "__if_exists", "__if_not_exists", "__identifier",
                     "_single_inheritance", "__single_inheritance", "_multiple_inheritance",
                     "__multiple_inheritance", "_virtual_inheritance", "__virtual_inheritance"):
            with self.subTest(word=word):
                self.assertEqual(self.phrases(f"void f() {{ {word} x; }}\n"), [(sc.BANNED, ("src/x.cpp", "keyword", word))])
        for word in ("_assume", "__assume"):
            self.assertEqual(self.phrases(f"void f() {{ {word}(0); }}\n"), [(sc.SHORTCUT, ("src/x.cpp", "keyword", word))])
        self.assertEqual(self.phrases('const char *s = "__asm"; // __emit\n'), [])

    def test_declspec_token_scan(self):
        refused = [
            "_declspec(\n#if 0\n(\n#endif\nnaked) void f();\n",
            "__declspec(uuid(G1)) struct A;\n",
            "__declspec(MY_SPEC) int b;\n",
            "__declspec() int c;\n",
            "__declspec(naked) void d();\n",
            "__declspec(noinline) void e();\n",
            "__declspec(dllimport(1)) int f;\n",
            "__declspec(uuid) struct B;\n",
            '__declspec(uuid("a" "b")) struct C;\n',
            "__declspec(selectany) int g;\n",
            "__declspec(align(16)) struct D {};\n",
            "#define D __declspec\nD(naked) void h();\n",
            "__declspec(dllimport\n",
            "_declspec(thread) int t;\n",
            "#define X(noreturn) __declspec(noreturn)\nX(naked) void q();\n",
        ]
        for text in refused:
            with self.subTest(text=text):
                found = sc.declspec_findings(text, "src/x.cpp")
                self.assertTrue(found, text)
                self.assertTrue(all(p == sc.BANNED for p, _ in self.phrases(text) if _[1] == "declspec"))
        allowed = [
            '__declspec(uuid("ee883b17-0778-4b18-a12b-e44c0d298412")) struct IFE;\n',
            "__declspec(dllimport) int __stdcall F(int);\n",
            "class __declspec(dllexport) X { int a; };\n",
            "__declspec(noreturn) void G();\n",
            "__declspec(nothrow) H();\n",
            "_declspec(dllimport noreturn) void I();\n",
            "#define ZEXPORT __declspec(dllexport) WINAPI\n",
        ]
        for text in allowed:
            with self.subTest(text=text):
                self.assertEqual(sc.declspec_findings(text, "src/x.cpp"), [])

    def test_declspec_grandfathered_rows_only(self):
        for path, line, spec in ((SKIRMISH, 32, "noinline"), (SKIRMISH, 38, "noinline"), (SB_SERVER, 128, "thread")):
            text = read_text(path)
            self.assertEqual(sc.declspec_findings(text, path), [], path)
            self.assertIn(spec, text.split("\n")[line - 1])
            shifted = "\n" + text
            self.assertEqual(sc.declspec_findings(shifted, path), [], "a line-shifted grandfathered specifier stays allowed")
            self.assertTrue(sc.declspec_findings(text + f"\n__declspec({spec}) void extra_x();\n", path))
            self.assertTrue(sc.declspec_findings(text, "src/Other.cpp"))

    def _repo_files(self, *roots):
        proc = subprocess.run(["git", "-C", str(REPO), "ls-files", *roots], capture_output=True, text=True)
        if proc.returncode == 0 and proc.stdout.strip():
            return [line for line in proc.stdout.splitlines() if line]
        out = []
        for root in roots:
            base = REPO / root
            if base.is_dir():
                out.extend(p.relative_to(REPO).as_posix() for p in sorted(base.rglob("*")) if p.is_file())
        return out

    def test_existing_tree_has_no_new_findings(self):
        """Every unchanged src/ and include/ file outside the inline-assembly allowances scans clean (the 3,186-file
        census): PeerDefs.cpp, SystemTime.h, sb_server.c, SkirmishAI.cpp and every dllimport/dllexport/uuid user."""
        files = self._repo_files("src", "include")
        asm_users = {"include/Apt/Assert.h", "include/WW3D2/dxwrapper.h", "include/WWMath/FloatToLong.h",
                     "include/WWMath/wwmath.h", "src/Code/Libraries/Source/WWVegas/WWLib/cpudetect.cpp"}
        seen = 0
        for rel in files:
            if not rel.endswith((".c", ".cpp", ".h", ".hpp", ".inl")):
                continue
            seen += 1
            text = read_text(rel)
            hits = sc.scan(text, rel)
            if rel in asm_users:
                self.assertTrue(all(key[1:] == ("keyword", "__asm") for _, key in hits), (rel, hits))
            else:
                self.assertEqual(hits, [], rel)
        self.assertGreater(seen, 3000)
        for rel in ("src/Code/GameEngine/Source/GameNetwork/GameSpy/PeerDefs.cpp", "include/Common/SystemTime.h"):
            self.assertIn("declspec", read_text(rel))

    def test_pragma_allowlist(self):
        self.assertFalse(set(STRIPPED_PRAGMAS + ("code_seg", "inline_depth", "auto_inline", "optimize")) & sc._SAFE_PRAGMAS)
        self.assertNotIn("exestr", sc._BENIGN_COMMENT_KINDS)
        for head in STRIPPED_PRAGMAS + ("code_seg", "inline_depth", "auto_inline", "optimize"):
            with self.subTest(head=head):
                self.assertEqual(len(sc.pragma_findings(f"#pragma {head}(1)\n")), 1)
                self.assertEqual(len(sc.pragma_findings(f"void f() {{ __pragma({head}(1)) }}\n")), 1)
        self.assertEqual(len(sc.pragma_findings('#pragma comment(exestr, "build")\n')), 1)
        for ok in ("#pragma once", "#pragma pack(push, 4)", "#pragma warning(disable: 4100)",
                   '#pragma comment(lib, "winmm")', '#pragma message("x")', "#pragma init_seg(lib)"):
            self.assertEqual(sc.pragma_findings(ok + "\n"), [], ok)

    def test_cross_file_macro_rescan(self):
        header, unit = "#define BAD optimize\n", '#pragma BAD("", off)\n'
        macros = sc.defined_macros(header) | sc.defined_macros(unit)
        self.assertTrue(sc.scan(unit, "src/x.cpp", macros=macros))
        header, unit = "#define once optimize\n", "#pragma once\n"
        self.assertEqual(sc.scan(unit, "src/x.cpp"), [])
        self.assertTrue(sc.scan(unit, "src/x.cpp", macros=sc.defined_macros(header)))
        header, unit = "#define MY_SPEC naked\n", "__declspec(MY_SPEC) void f();\n"
        self.assertTrue(sc.scan(unit, "src/x.cpp", macros=sc.defined_macros(header)))
        header, unit = "#define dllimport naked\n", "__declspec(dllimport) void f();\n"
        self.assertEqual(sc.scan(unit, "src/x.cpp"), [])
        self.assertTrue(sc.scan(unit, "src/x.cpp", macros=sc.defined_macros(header)))
        judge = (JUDGE / "bin" / "judge.py").read_text(encoding="utf-8")
        self.assertIn("macros|=source_constructs.defined_macros(text)", judge)
        self.assertIn("source_constructs.scan(asm_free,label,macros=macros)", judge)

    def test_class_in_cpp_tokens(self):
        text = ("struct A {};\nclass B : public C<int> {\n};\n// struct Z {}\n/* class Q {} */\n"
                "const char *s = \"struct S {\";\ntypedef struct T {} T;\nvoid f() {\n  struct L { int x; };\n}\n"
                "template <class U> struct V {};\n; struct E {};\n#define M struct N {}\n")
        self.assertEqual(sc.class_in_cpp(text, "src/x.cpp"), ["A", "B", "T", "L", "V", "E"])
        self.assertEqual(sc.class_in_cpp(text, "src/zlib-1.1.4/x.c"), ["A", "B"])
        regex = re.compile(r"^\s*(class|struct)\s+[A-Za-z_]\w*\s*(:[^;{]*)?\{", re.M)
        files = self._repo_files("src")
        for rel in files:
            if rel.endswith((".cpp", ".c")) and not sc.VENDORED_TU.match(rel):
                text = read_text(rel)
                self.assertEqual(bool(sc.class_in_cpp(text, rel)), bool(regex.search(re.sub(r"//.*", "", text))), rel)


class AptAssertScope(unittest.TestCase):
    def setUp(self):
        self.text = read_text("include/Apt/Assert.h")
        asm_policy.REPO_ENTRIES = []

    def test_apt_units_strip_the_break(self):
        for tu in ("src/Code/Libraries/Source/Apt/Apt.cpp",) + APT_UNPLACED:
            with self.subTest(tu=tu):
                stripped, problems = asm_policy.strip_allowed(self.text, "include/Apt/Assert.h", tu=tu)
                self.assertEqual(problems, [])
                self.assertEqual(sc.scan(stripped, "include/Apt/Assert.h"), [])

    def test_other_units_keep_the_break(self):
        for tu in ("src/Code/GameEngine/Source/GameClient/Gui/AptPlayer.cpp", "src/unk/G006D2D91.cpp"):
            stripped, problems = asm_policy.strip_allowed(self.text, "include/Apt/Assert.h", tu=tu)
            self.assertEqual(sc.scan(stripped, "include/Apt/Assert.h"),
                             [(sc.BANNED, ("include/Apt/Assert.h", "keyword", "__asm"))])
        stripped, _ = asm_policy.strip_allowed(self.text, "include/Apt/Assert.h")
        self.assertEqual(sc.scan(stripped, "include/Apt/Assert.h"), [], "tu=None keeps the old behaviour")
        judge = (JUDGE / "bin" / "judge.py").read_text(encoding="utf-8")
        self.assertIn("asm_policy.strip_allowed(text, tu, tu=tu)", judge)
        self.assertIn("asm_policy.strip_allowed(text,label,tu=tu)", judge)

    def test_single_underscore_asm_is_not_allowlisted(self):
        text = self.text.replace("__asm int 3", "_asm int 3")
        stripped, _ = asm_policy.strip_allowed(text, "include/Apt/Assert.h", tu="src/Code/Libraries/Source/Apt/Apt.cpp")
        self.assertTrue(sc.scan(stripped, "include/Apt/Assert.h"))


class GateTransport(unittest.TestCase):
    def test_phrases_are_reporting_gates(self):
        self.assertEqual(list(sc.GATE_PHRASES), list(reporting.GATES))
        judge = (JUDGE / "bin" / "judge.py").read_text(encoding="utf-8") + (JUDGE / "emission_policy.py").read_text(encoding="utf-8")
        found = re.findall(r"occurrences\.(?:append|extend)\(\(?'([^']+)'", judge)
        found += re.findall(r"\('([^']+)', \('(?:drectve|select-any data)'", judge)
        self.assertGreaterEqual(len(found), 8)
        for phrase in found:
            self.assertIn(phrase, reporting.GATES, phrase)

    def test_every_gate_string_starts_with_a_phrase(self):
        text = "_asm int 3\n#pragma code_seg(\".x\")\n__declspec(naked) void f();\nvoid g() { __assume(0); }\n"
        for gate in sc.gate_strings(sc.scan(text, "src/x.cpp")):
            self.assertTrue(any(gate.startswith(p + ": ") for p in reporting.GATES), gate)
            self.assertRegex(gate, r": [0-9a-f]{16}#\d+\Z")
        with self.assertRaises(ValueError):
            sc.gate_strings([("not a phrase", ("k",))])

    def test_multiset_one_to_two_and_line_shift(self):
        one = sc.gate_strings(sc.scan("void f() { _asm int 3 }\n", "src/x.cpp"))
        two_same = sc.gate_strings(sc.scan("void f() { _asm int 3 }\nvoid g() { _asm int 3 }\n", "src/x.cpp"))
        two_other = sc.gate_strings(sc.scan("void f() { _asm int 3 }\nvoid g() { __emit 1 }\n", "src/x.cpp"))
        shifted = sc.gate_strings(sc.scan("\n\n\nvoid g() { _asm int 3 }\n\nvoid f() { _asm int 3 }\n", "src/x.cpp"))
        self.assertEqual(len(one), 1)
        self.assertEqual(len(set(two_same)), 2)
        self.assertEqual(len(set(two_other)), 2)
        self.assertEqual(set(shifted), set(two_same))
        self.assertLess(set(one), set(two_same))
        # The managed-check consumers still find their phrase in each string.
        import compare
        added = set(two_same) - set(one)
        self.assertEqual(len(added), 1)
        self.assertTrue(all("banned construct" in g for g in added))
        self.assertTrue(hasattr(compare, "GATES"))


# ------------------------------------------------------------------------------------------------- live VC++ 7.1
def _toolchain():
    sys.path.insert(0, str(REPO / "tools" / "local_check"))
    try:
        import verify_toolchain
        config = json.loads(verify_toolchain.config_path().read_text(encoding="utf-8"))
        root = Path(config["roots"]["vc71"])
    except (OSError, ValueError, KeyError, ImportError):
        return None
    finally:
        sys.path.remove(str(REPO / "tools" / "local_check"))
    return root if (root / "Vc7" / "bin" / "cl.exe").is_file() else None


VC71 = _toolchain()
REQUIRE = os.environ.get("BFME_REQUIRE_VC71") == "1"
BASE_FLAGS = ["-nologo", "-c", "-O2", "-GR-", "-EHsc-", "-O1", "-arch:SSE", "-G7", "-DNDEBUG", "-MD", "-EHsc", "-Gy"]


def _windows(path):
    return str(path) if os.name == "nt" else "Z:" + str(Path(path).resolve()).replace("/", "\\")


def compile_cpp(text):
    if VC71 is None:
        raise unittest.SkipTest("no VC++ 7.1 toolchain (run tools/local_check/setup_toolchain.py)")
    env = dict(os.environ)
    cmd = [str(VC71 / "Vc7" / "bin" / "cl.exe")]
    dirs = [VC71 / "Vc7" / "bin", VC71 / "Common7" / "IDE", VC71.parents[1]]
    if os.name == "nt":
        env["PATH"] = os.pathsep.join([str(d) for d in dirs] + [env.get("PATH", "")])
    else:
        wine = shutil.which("wine")
        if wine is None:
            raise unittest.SkipTest("no wine for the VC++ 7.1 toolchain")
        cmd = [wine] + cmd
        env["WINEDEBUG"] = "-all"
        env["WINEPATH"] = ";".join(_windows(d) for d in dirs)
    env["INCLUDE"] = _windows(VC71 / "Vc7" / "include")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "t.cpp"
        src.write_text(text, encoding="utf-8")
        obj = Path(tmp) / "t.obj"
        done = subprocess.run(cmd + BASE_FLAGS + ["-Fo" + _windows(obj), _windows(src)], cwd=tmp, env=env,
                              capture_output=True, text=True, timeout=300)
        if done.returncode or not obj.is_file():
            raise AssertionError("cl.exe failed:\n" + done.stdout + done.stderr)
        return obj.read_bytes()


def live(test):
    def run(self):
        if VC71 is None and REQUIRE:
            self.fail("BFME_REQUIRE_VC71=1 but no VC++ 7.1 toolchain was found")
        return test(self)
    run.__name__ = test.__name__
    run.__doc__ = test.__doc__
    return run


def row(rva, status, pct=None, symbol=None, proof=None, role="owned"):
    out = {"rva": "0x%08X" % rva, "status": status, "role": role}
    if pct is not None:
        out["pct"] = pct
    if symbol:
        out["symbol"] = symbol
    if proof:
        out["proof"] = proof
    return out


class LiveObjectPolicy(unittest.TestCase):
    @live
    def test_compiler_version(self):
        compile_cpp("int f() { return 1; }\n")
        exe = VC71 / "Vc7" / "bin" / "cl.exe"
        self.assertEqual(hashlib.sha256(exe.read_bytes()).hexdigest(),
                         "2ecf86a3edfd3deae498e08298e210e984537ce9e11759930561e43f40bd2515")

    @live
    def test_select_any_data_comdats(self):
        obj = compile_cpp(
            "struct W { int a; W(); ~W(); };\n"
            "inline W &g() { static W w; return w; }\n"
            "int f() { return g().a; }\n"
            "template <class T> struct S { static int x; };\n"
            "template <class T> int S<T>::x = 5;\n"
            "int h() { return S<int>::x; }\n"
            "inline double k(double d) { return d * 1.5; }\n"
            "double m(double d) { return k(d); }\n"
            "struct C { static const unsigned N = 3; };\nconst unsigned *pn() { return &C::N; }\n"
            "struct Oops { int code; };\nvoid thrower() { Oops o = {1}; throw o; }\n")
        coff = bm.parse_object(obj)
        names = [coff.symbols[i].name for i in coff.order]
        self.assertTrue(any(n.startswith("??_B") for n in names))
        self.assertIn("?x@?$S@H@@2HA", names)
        self.assertIn("?N@C@@2IB", names)
        self.assertTrue(any(n.startswith("__TI1") for n in names))
        self.assertEqual(ep.select_any_data_findings(coff), [])
        bad = compile_cpp("template <class T> struct W { int a; };\n__declspec(selectany) W<int> g_w = {1};\n"
                          "__declspec(selectany) int g_i = 2;\nint f() { return g_w.a + g_i; }\n")
        self.assertEqual(sorted(ep.select_any_data_findings(bm.parse_object(bad))), ["?g_i@@3HA", "?g_w@@3U?$W@H@@A"])
        self.assertFalse(ep.template_scoped("?g_w@@3U?$W@H@@A"))
        self.assertTrue(ep.template_scoped("?s@?$Foo@H@@2HA"))

    @live
    def test_drectve_audit(self):
        retail = bm.PE(REPO / "baseline" / "game.dat").exports
        self.assertEqual(len(retail), 1964)
        exported = compile_cpp("__declspec(dllexport) void exported_fn() {}\n")
        coff = bm.parse_object(exported)
        self.assertEqual(ep.drectve_findings(coff, retail), ["/EXPORT:?exported_fn@@YAXXZ"])
        self.assertEqual(ep.drectve_findings(coff, retail | {"?exported_fn@@YAXXZ"}), [])
        self.assertIsNone(ep.export_name("a=b"))
        self.assertEqual(ep.export_name('"?f@@YAXXZ",DATA'), "?f@@YAXXZ")
        templ = compile_cpp("struct W { W(); int a; };\ntemplate <class T> struct S { static W x; };\n"
                            "template <class T> W S<T>::x;\nint h() { return S<int>::x.a; }\n")
        self.assertEqual(ep.drectve_findings(bm.parse_object(templ), retail), [])
        self.assertTrue(any(t.lower().startswith("/include:") for t in bm.UnitModel(templ).drectve))
        forced = compile_cpp('#pragma comment(linker, "/include:_foo")\n#pragma comment(linker, "/merge:.x=.y")\nint f() { return 0; }\n')
        self.assertEqual(ep.drectve_findings(bm.parse_object(forced), retail), ["/include:_foo", "/merge:.x=.y"])
        findings = ep.object_findings(forced, retail)
        self.assertEqual(len(sc.gate_strings(findings)), 2)


class LiveDrift(unittest.TestCase):
    """The unit-anchored object-drift comparator on real VC++ 7.1 objects."""

    def drift(self, base, head, **kw):
        return bm.compare_object_drift(compile_cpp(base), compile_cpp(head), **kw)

    def assertPasses(self, result, modes=("ordinary", "strict")):
        for mode in modes:
            self.assertEqual(result["unexplained_drift_units_" + mode], [], (mode, result))

    def assertRefused(self, result, modes=("ordinary", "strict")):
        for mode in modes:
            self.assertNotEqual(result["unexplained_drift_units_" + mode], [], (mode, result))

    @live
    def test_identical_and_identity_port(self):
        text = "struct A { virtual ~A(); int a; A(); };\nA::A() : a(1) {}\nstatic int t[3] = {1, 2, 3};\nint f(int i) { return t[i]; }\n"
        obj = compile_cpp(text)
        result = bm.compare_object_drift(obj, obj)
        self.assertTrue(result["objects_identical"])
        self.assertPasses(result)
        sys.path.insert(0, str(REPO / "tools" / "local_check"))
        try:
            import coff_identity
        finally:
            sys.path.remove(str(REPO / "tools" / "local_check"))
        other = compile_cpp(text.replace("{1, 2, 3}", "{1, 2, 4}"))
        for a, b in ((obj, obj), (obj, other)):
            self.assertEqual(bm.compare_objects_identical(a, b)[0], coff_identity.compare_bytes(a, b).identical)

    @live
    def test_base_mid_derived_override(self):
        common = ("struct Base { virtual void m(int); virtual ~Base(); };\n"
                  "struct Derived : Mid { Derived(); int a; };\nDerived::Derived() : a(1) {}\n")
        base = common.replace("struct Derived", "struct Mid : Base { };\nstruct Derived")
        head = common.replace("struct Derived", "struct Mid : Base { virtual void m(int); };\nstruct Derived")
        ledger = [row(0x1000, "MISSING", symbol="?m@Mid@@UAEXH@Z")]
        headers = {"Derived": {"Mid"}, "Mid": {"Base"}}
        result = self.drift(base, head, ledger_rows=ledger, head_headers=headers)
        self.assertFalse(result["objects_identical"])
        self.assertPasses(result)
        self.assertPasses(self.drift(base, head, ledger_rows=ledger))
        wrong = {"Derived": {"Other"}, "Mid": {"Base"}}
        self.assertRefused(self.drift(base, head, ledger_rows=ledger, head_headers=wrong))
        self.assertRefused(self.drift(base, head), modes=("ordinary",))

    @live
    def test_gain_edit_before_eh_function_renumbers_labels(self):
        eh = ("struct G { G(); ~G(); int a; };\nvoid use(G &);\n"
              "int eh(int i) { G g; use(g); static G s; use(s); return i ? g.a : s.a; }\n")
        base = "int f(int i) { return i + 1; }\n" + eh
        head = ("struct H { H(); ~H(); };\nvoid sink(H &);\n"
                "int f(int i) { H h; sink(h); for (int k = 0; k < i; ++k) { H j; sink(j); } return i * 3 + 1; }\n") + eh
        rows_b = [row(0x100, "PARTIAL", 50.0, "?f@@YAHH@Z"), row(0x200, "MATCH", symbol="?eh@@YAHH@Z", proof="proven")]
        rows_h = [row(0x100, "PARTIAL", 60.0, "?f@@YAHH@Z"), row(0x200, "MATCH", symbol="?eh@@YAHH@Z", proof="proven")]
        result = self.drift(base, head, base_rows=rows_b, head_rows=rows_h, ledger_rows=rows_b)
        self.assertPasses(result)

    def partial(self, base_pct, head_pct, *, edited=True, changed=True):
        base = "int f(int i) { return i + 1; }\nint g(int i) { return i * 2; }\n"
        head = base.replace("i + 1", "i + 7") if changed else base
        rows_b = [row(0x100, "PARTIAL", base_pct, "?f@@YAHH@Z"), row(0x200, "MATCH", symbol="?g@@YAHH@Z", proof="proven")]
        rows_h = [row(0x100, "PARTIAL", head_pct, "?f@@YAHH@Z"), row(0x200, "MATCH", symbol="?g@@YAHH@Z", proof="proven")]
        return self.drift(base, head, base_rows=rows_b, head_rows=rows_h, ledger_rows=rows_b,
                          edited_scope={0x100} if edited else None)

    @live
    def test_partial_strict_versus_ordinary(self):
        down = self.partial(98.0, 97.9)
        self.assertPasses(down, ("ordinary",))
        self.assertRefused(down, ("strict",))
        row_ = next(r for r in down["partial_conditional_rows"] if r["rva"] == 0x100)
        self.assertEqual((row_["base_tenths"], row_["head_tenths"], row_["body_changed"]), (980, 979, True))
        self.assertTrue(row_["in_edited_scope"])
        self.assertEqual(row_["symbol_sha256"], hashlib.sha256(b"?f@@YAHH@Z").hexdigest())
        same = self.partial(98.0, 98.0)
        self.assertPasses(same, ("ordinary",))
        self.assertRefused(same, ("strict",))
        self.assertRefused(self.partial(98.0, 98.0, edited=False), ("ordinary", "strict"))
        self.assertPasses(self.partial(98.0, 98.1))
        base = "int g(int i) { return i * 2; }\n"
        head = "int f(int i) { return i + 7; }\n" + base
        result = self.drift(base, head, base_rows=[row(0x100, "MISSING")], head_rows=[row(0x100, "PARTIAL", 40.0, "?f@@YAHH@Z")],
                            ledger_rows=[row(0x100, "MISSING", symbol="?f@@YAHH@Z")])
        self.assertPasses(result)

    @live
    def test_ride_alongs_refused(self):
        base = ("static int table[3] = {1, 2, 3};\nint f(int i) { return table[i] + 1; }\n"
                "int g(int i) { return i * 2; }\n")
        rows_b = [row(0x100, "PARTIAL", 50.0, "?f@@YAHH@Z"), row(0x200, "PARTIAL", 40.0, "?g@@YAHH@Z")]
        rows_h = [row(0x100, "PARTIAL", 60.0, "?f@@YAHH@Z"), row(0x200, "PARTIAL", 40.0, "?g@@YAHH@Z")]
        kw = dict(base_rows=rows_b, head_rows=rows_h, ledger_rows=rows_b, edited_scope={0x100})
        gain = base.replace("table[i] + 1", "table[i] + 5")
        self.assertPasses(self.drift(base, gain, **kw))
        # S6: an unedited ledger body changed without a row change.
        self.assertRefused(self.drift(base, gain.replace("i * 2", "i * 3"), **kw))
        # S7: an unrelated helper reached only from a new unexplained function.
        s7 = gain + "static int helper(int i) { return i ^ 9; }\nint extra(int i) { return helper(i) + helper(i + 1); }\n"
        self.assertRefused(self.drift(base, s7, **kw))
        # S10: changed existing static data under an explained function.
        self.assertRefused(self.drift(base, gain.replace("{1, 2, 3}", "{1, 2, 4}"), **kw))
        # S12: an arbitrary /include: or an unverified export.
        self.assertRefused(self.drift(base, gain + '#pragma comment(linker, "/include:_g")\n', **kw))
        self.assertRefused(self.drift(base, gain + "__declspec(dllexport) int exported() { return 3; }\n", **kw))

    @live
    def test_vtable_retargets(self):
        base = ("struct X { X(); virtual void a(); virtual void b(); virtual void vfunc_0x08(); int v; };\n"
                "X::X() : v(1) {}\n")
        ledger = [row(0x100, "MATCH", symbol="?a@X@@UAEXXZ"), row(0x200, "MATCH", symbol="?b@X@@UAEXXZ"),
                  row(0x300, "MISSING", symbol="?vfunc_0x08@X@@UAEXXZ")]
        # S11: slots reordered.
        self.assertRefused(self.drift(base, base.replace("virtual void a(); virtual void b();",
                                                          "virtual void b(); virtual void a();"), ledger_rows=ledger))
        # Placeholder renamed to its own ledger name (same RVA): sigma explains it.
        named = ledger[:2] + [row(0x300, "MISSING", symbol="?update@X@@UAEXXZ")]
        named[2]["accepted_names"] = ["?vfunc_0x08@X@@UAEXXZ", "?update@X@@UAEXXZ"]
        result = self.drift(base, base.replace("vfunc_0x08", "update"), ledger_rows=named)
        self.assertPasses(result)
        self.assertEqual(result["sigma"]["names"], {"?vfunc_0x08@X@@UAEXXZ": "?update@X@@UAEXXZ"})
        # Wrong-RVA placeholder slot swap: the placeholder becomes a name the ledger places elsewhere.
        wrong = ledger + [row(0x400, "MISSING", symbol="?c@X@@UAEXXZ")]
        self.assertRefused(self.drift(base, base.replace("vfunc_0x08", "c"), ledger_rows=wrong))

    @live
    def test_callback_swaps(self):
        base = ("int a(int i) { return i + 1; }\nint b(int i) { return i + 2; }\n"
                "typedef int (*Fn)(int);\nFn table[2] = {a, a};\nint call(int i) { return table[i](i); }\n")
        rows_b = [row(0x100, "PARTIAL", 50.0, "?a@@YAHH@Z"), row(0x200, "PARTIAL", 50.0, "?b@@YAHH@Z")]
        rows_h = [row(0x100, "PARTIAL", 50.0, "?a@@YAHH@Z"), row(0x200, "PARTIAL", 70.0, "?b@@YAHH@Z")]
        kw = dict(base_rows=rows_b, head_rows=rows_h, ledger_rows=rows_b, edited_scope={0x200})
        head = base.replace("i + 2", "i + 9").replace("{a, a}", "{a, b}")
        # S13: swapped to another explained function while the old target stays defined.
        self.assertRefused(self.drift(base, head, **kw))
        # A placeholder callee renamed to its same-RVA ledger name, the old name gone from head: explained.
        ext = "int rva00401000(int);\nint keep(int i) { return i; }\ntypedef int (*Fn)(int);\nFn cb[2] = {rva00401000, keep};\n"
        ledger = [row(0x1000, "MISSING", symbol="?rva00401000@@YAHH@Z")]
        ledger[0]["accepted_names"] = ["?rva00401000@@YAHH@Z", "?Real@@YAHH@Z"]
        self.assertPasses(self.drift(ext, ext.replace("rva00401000", "Real"), ledger_rows=ledger))
        # External placeholder swapped to an unrelated name: refused.
        self.assertRefused(self.drift(ext, ext.replace("int rva00401000(int);", "int rva00401000(int);\nint Other(int);")
                                      .replace("{rva00401000, keep}", "{Other, keep}"), ledger_rows=ledger))
        # Non-placeholder external callback swapped even to a same-RVA ledger name: refused by (g)(ii).
        real_ext = "int First(int);\nint keep(int i) { return i; }\ntypedef int (*Fn)(int);\nFn cb[2] = {First, keep};\n"
        real_led = [row(0x1000, "MATCH", symbol="?First@@YAHH@Z")]
        real_led[0]["accepted_names"] = ["?First@@YAHH@Z", "?Second@@YAHH@Z"]
        self.assertRefused(self.drift(real_ext, real_ext.replace("First", "Second"), ledger_rows=real_led))
        # PARTIAL 99.96% -> MATCH satisfies strict clause (a) even though round(99.96*10) == 1000.
        pbase = "int fn(int i) { return i + 1; }\n"
        phead = "int fn(int i) { return i + 2; }\n"
        res_hi = self.drift(pbase, phead, base_rows=[row(0x100, "PARTIAL", 99.96, "?fn@@YAHH@Z")],
                            head_rows=[row(0x100, "MATCH", symbol="?fn@@YAHH@Z", proof="proven")],
                            ledger_rows=[row(0x100, "MATCH", symbol="?fn@@YAHH@Z")])
        self.assertEqual(res_hi["unexplained_drift_units_strict"], [])
        # Virtual destructor override in Base -> Mid -> Derived passes (g)(i) under -GR-.
        dtor_common = ("struct Base { virtual ~Base(); };\n"
                       "struct Derived : Mid { Derived(); int a; };\nDerived::Derived() : a(1) {}\n")
        dtor_base = dtor_common.replace("struct Derived", "struct Mid : Base { };\nstruct Derived")
        dtor_head = dtor_common.replace("struct Derived", "struct Mid : Base { virtual ~Mid(); };\nstruct Derived")
        dtor_led = [row(0x100, "MATCH", symbol="??0Derived@@QAE@XZ"),
                    row(0x200, "MATCH", symbol="??_GMid@@UAEPAXI@Z"),
                    row(0x200, "MATCH", symbol="??1Mid@@UAE@XZ")]
        self.assertPasses(self.drift(dtor_base, dtor_head, ledger_rows=dtor_led, head_headers=[dtor_head]))

    @live
    def test_order_only(self):
        a, b = "int a(int i) { return i + 1; }\n", "int b(int i) { return i + 2; }\n"
        result = self.drift(a + b, b + a)
        self.assertFalse(result["objects_identical"])
        self.assertTrue(result["order_only"])
        self.assertPasses(result)

    @live
    def test_unrelated_vtable_retarget_to_explained_function(self):
        base = ("struct X { X(); virtual void a(); virtual void c(); int v; };\nX::X() : v(1) {}\n"
                "void X::c() { v = 2; }\n")
        head = base.replace("v = 2", "v = 3").replace("virtual void a(); virtual void c();",
                                                      "virtual void c(); virtual void c2();").replace(
            "void X::c()", "void X::c2() {}\nvoid X::c()")
        rows_b = [row(0x100, "MATCH", symbol="??0X@@QAE@XZ"), row(0x200, "PARTIAL", 50.0, "?c@X@@UAEXXZ")]
        rows_h = [row(0x100, "MATCH", symbol="??0X@@QAE@XZ"), row(0x200, "PARTIAL", 60.0, "?c@X@@UAEXXZ")]
        # S11': ??_7X slots now name another (explained) method; S11'': a name the ledger does not place there.
        self.assertRefused(self.drift(base, head, base_rows=rows_b, head_rows=rows_h, ledger_rows=rows_b,
                                      edited_scope={0x200}))

    @live
    def test_gfp_cycle_and_weak_alias(self):
        base = ("void g1(); void g2();\nstruct X { X(); virtual ~X() { g1(); } virtual int k() { return 1; } int a; };\n"
                "X::X() : a(1) {}\nvoid kill(X *x) { x->~X(); }\n")
        # The ctor gains; the vtable (??_7), the scalar deleting destructor (??_G behind the ??_E weak alias) and the
        # inline destructor (??1) all change and refer to one another: explained as one greatest fixed point.
        head = base.replace("g1(); }", "g2(); }").replace("a(1)", "a(2)").replace(
            "return 1; }", "return 2; } virtual void n() {}")
        rows_b = [row(0x100, "PARTIAL", 50.0, "??0X@@QAE@XZ"), row(0x200, "PARTIAL", 50.0, "?kill@@YAXPAUX@@@Z")]
        rows_h = [row(0x100, "PARTIAL", 70.0, "??0X@@QAE@XZ"), row(0x200, "PARTIAL", 60.0, "?kill@@YAXPAUX@@@Z")]
        result = self.drift(base, head, base_rows=rows_b, head_rows=rows_h, ledger_rows=rows_b)
        self.assertPasses(result)
        model = bm.UnitModel(compile_cpp(head))
        self.assertTrue(any(n.startswith("??_EX") for n in model.weak_target))
        # A destructor change reached only through an unchanged vtable stays unexplained, even beside a gain.
        only_dtor = base.replace("g1(); }", "g2(); }").replace("a(1)", "a(2)")
        self.assertRefused(self.drift(base, only_dtor, base_rows=rows_b, head_rows=[rows_h[0], rows_b[1]],
                                      ledger_rows=rows_b))

    @live
    def test_sigma_draft_to_canonical(self):
        base = ("struct Draft_Foo { Draft_Foo(); virtual void vfunc_0x04(); int a; };\n"
                "Draft_Foo::Draft_Foo() : a(1) {}\nvoid thrower() { throw Draft_Foo(); }\n")
        head = base.replace("Draft_Foo", "Foo").replace("struct Foo", "class Foo { public:").replace(
            "int a; };", "int a; };").replace("vfunc_0x04", "Update")
        head = head.replace("class Foo { public: {", "class Foo { public:")
        result = self.drift(base, head)
        self.assertPasses(result)
        self.assertEqual(result["sigma"]["classes"], {"Draft_Foo": "Foo"})

    @live
    def test_added_initializer_defaultlib_and_data(self):
        base = "int f(int i) { return i + 1; }\n"
        head = ("struct Foo { Foo(); ~Foo(); int a; };\nstatic Foo g_x;\n#pragma comment(lib, \"winmm\")\n"
                "static const int tbl[4] = {3, 1, 4, 1};\nint f(int i) { return tbl[i & 3] + g_x.a; }\n")
        rows_b = [row(0x100, "PARTIAL", 50.0, "?f@@YAHH@Z")]
        rows_h = [row(0x100, "PARTIAL", 60.0, "?f@@YAHH@Z")]
        self.assertPasses(self.drift(base, head, base_rows=rows_b, head_rows=rows_h, ledger_rows=rows_b))
        # A newly verified unit whose unrelated existing data changes stays refused.
        data = "static int keep[2] = {5, 6};\nint k(int i) { return keep[i]; }\n"
        rows_v = rows_b + [row(0x200, "MATCH", symbol="?k@@YAHH@Z", proof="proven")]
        rows_w = [row(0x100, "MATCH", symbol="?f@@YAHH@Z", proof="proven"), rows_v[1]]
        self.assertRefused(self.drift(data + base, data.replace("{5, 6}", "{5, 7}") + base.replace("+ 1", "+ 2"),
                                      base_rows=rows_v, head_rows=rows_w, ledger_rows=rows_v))

    @live
    def test_bss_size_change_under_sigma_is_refused(self):
        # P0-2: non-empty sigma must NOT erase .bss section size f[1] via len(b"").
        base = "int g_secret_bss[32];\nstruct Foo { void rva_00401000(); };\nvoid Foo::rva_00401000() { g_secret_bss[0] = 1; }\n"
        head = "int g_secret_bss[1024];\nstruct Foo { void realMethod(); };\nvoid Foo::realMethod() { g_secret_bss[0] = 1; }\n"
        ledger = [row(0x401000, "MATCH", symbol="?realMethod@Foo@@QAEXXZ")]
        ledger[0]["accepted_names"] = ["?rva_00401000@Foo@@QAEXXZ", "?realMethod@Foo@@QAEXXZ"]
        res = self.drift(base, head, ledger_rows=ledger)
        self.assertRefused(res, ("ordinary", "strict"))

    @live
    def test_multi_rva_ledger_collision_prioritizes_tu_owned_rows(self):
        # P0-3: full map.json having another TU's RVA earlier for the same symbol name must NOT break ledger_text().
        base = "inline int dup_comdat(int x) { return x + 1; }\nint caller(int x) { return dup_comdat(x); }\n"
        head = "inline int dup_comdat(int x) { return x + 99; }\nint caller(int x) { return dup_comdat(x); }\n"
        other_tu_row = row(0x100000, "MATCH", symbol="?dup_comdat@@YAHH@Z")
        this_tu_b = [row(0x200000, "PARTIAL", 50.0, "?dup_comdat@@YAHH@Z"), row(0x200100, "PARTIAL", 50.0, "?caller@@YAHH@Z")]
        this_tu_h = [row(0x200000, "PARTIAL", 50.0, "?dup_comdat@@YAHH@Z"), row(0x200100, "PARTIAL", 60.0, "?caller@@YAHH@Z")]
        # Class-B strict PARTIAL rewrite on colliding sel==2 COMDAT must be REFUSED in strict mode.
        res_b = self.drift(base, head, base_rows=this_tu_b, head_rows=this_tu_h,
                           ledger_rows=[other_tu_row, *this_tu_b], edited_scope={0x200000, 0x200100})
        self.assertRefused(res_b, ("strict",))
        # Valid sel==1 owned GAIN on colliding multi-RVA name must PASS in both modes.
        gbase = "int dup_fn(int x) { return x + 1; }\n"
        ghead = "int dup_fn(int x) { return x + 2; }\n"
        other_g = row(0x100000, "MATCH", symbol="?dup_fn@@YAHH@Z")
        tu_gb = [row(0x200000, "PARTIAL", 50.0, "?dup_fn@@YAHH@Z")]
        tu_gh = [row(0x200000, "MATCH", symbol="?dup_fn@@YAHH@Z", proof="proven")]
        res_g = self.drift(gbase, ghead, base_rows=tu_gb, head_rows=tu_gh, ledger_rows=[other_g, *tu_gb])
        self.assertPasses(res_g)

    @live
    def test_bases_from_headers_masks_comments_splits_templates_and_empty_dict_fails_closed(self):
        # P1-4: comments must not poison bases, template commas must not invent bases, and {} != None.
        self.assertIsNone(bm._bases_from_headers(None))
        self.assertEqual(bm._bases_from_headers({}), {})
        hdr = "// class Derived : public Unrelated {\nclass Derived : public Base<A, B>, protected Mixin { int x; };\n"
        parsed = bm._bases_from_headers({"include/D.h": hdr})
        self.assertEqual(parsed, {"Derived": {"Base", "Mixin"}})
        # Live vtable hijack with comment-poisoned header must be refused (keep Base alive so sigma cannot rename Base->Unrelated).
        vbase = ("struct Base { Base(); virtual void v(); int b; };\nBase::Base() : b(1) {}\n"
                 "struct Unrelated { Unrelated(); virtual void v(); int u; };\nUnrelated::Unrelated() : u(2) {}\n"
                 "struct Derived : Base { Derived(); };\nDerived::Derived() {}\n")
        vhead = ("struct Base { Base(); virtual void v(); int b; };\nBase::Base() : b(1) {}\n"
                 "struct Unrelated { Unrelated(); virtual void v(); int u; };\nUnrelated::Unrelated() : u(2) {}\n"
                 "struct Derived : Unrelated { Derived(); };\nDerived::Derived() {}\n")
        vled = [row(0x100, "MATCH", symbol="??0Derived@@QAE@XZ"),
                row(0x200, "MATCH", symbol="?v@Base@@UAEXXZ"),
                row(0x300, "MATCH", symbol="?v@Unrelated@@UAEXXZ")]
        poison = {"include/D.h": "// class Derived : public Unrelated {\nstruct Derived : Base { Derived(); };\n"}
        poison_p3 = {"include/D.h": "/* */ #define FAKE class Derived : public Unrelated {\nstruct Derived : Base { Derived(); };\n"}
        poison_ml = {"include/D.h": "#define FAKE /*\n*/ class Derived : public Unrelated {\nstruct Derived : Base { Derived(); };\n"}
        self.assertEqual(bm._bases_from_headers(poison_p3), {"Derived": {"Base"}})
        self.assertEqual(bm._bases_from_headers(poison_ml), {"Derived": {"Base"}})
        self.assertRefused(self.drift(vbase, vhead, ledger_rows=vled, head_headers=poison))
        self.assertRefused(self.drift(vbase, vhead, ledger_rows=vled, head_headers=poison_p3))
        self.assertRefused(self.drift(vbase, vhead, ledger_rows=vled, head_headers=poison_ml))
        self.assertRefused(self.drift(vbase, vhead, ledger_rows=vled, head_headers={}))

    @live
    def test_same_tu_ambiguous_select_any_comdat_fails_closed(self):
        # Same-TU multi-RVA ambiguity on a sel==2 COMDAT must fail closed rather than entering K[key]='c'.
        base = "inline int dup_fn(int x) { return x + 1; }\nint caller(int x) { return dup_fn(x); }\n"
        head = "inline int dup_fn(int x) { return x + 99; }\nint caller(int x) { return dup_fn(x); }\n"
        tu_b = [row(0x401000, "PARTIAL", 50.0, "?caller@@YAHH@Z"),
                row(0x402000, "PARTIAL", 50.0, "?dup_fn@@YAHH@Z"),
                row(0x402100, "PARTIAL", 50.0, "?dup_fn@@YAHH@Z")]
        tu_h = [row(0x401000, "MATCH", symbol="?caller@@YAHH@Z", proof="proven"),
                row(0x402000, "PARTIAL", 50.0, "?dup_fn@@YAHH@Z"),
                row(0x402100, "PARTIAL", 50.0, "?dup_fn@@YAHH@Z")]
        res = self.drift(base, head, base_rows=tu_b, head_rows=tu_h, ledger_rows=tu_b)
        self.assertRefused(res)
        self.assertTrue(res["unexplained_drift_units_strict"])
        ambig_rows = [r for r in res["partial_conditional_rows"] if r["rva"] in (0x402000, 0x402100)]
        self.assertEqual(len(ambig_rows), 2)
        self.assertTrue(all(r["body_changed"] and not r["explained_strict"] for r in ambig_rows), ambig_rows)

    def test_grandfathered_declspec_survives_line_shifts_and_refuses_extra(self):
        # Shifting lines above grandfathered __declspec(noinline)/(thread) uses must yield 0 findings; adding one more refuses.
        repo = Path(__file__).resolve().parents[3]
        for rel, extra_decl in (
            ("src/Code/GameEngine/Source/GameLogic/SkirmishAI/SkirmishAI.cpp", "__declspec(noinline) void extra_f() {}\n"),
            ("src/gamespy-sdk/GameSpy/serverbrowsing/sb_server.c", "__declspec(thread) int extra_tls;\n"),
        ):
            base = (repo / rel).read_text(encoding="utf-8")
            shifted_down = "\n\n// inserted lines\n" + base
            shifted_up = "\n".join(base.splitlines()[1:]) + "\n"
            for variant in (base, shifted_down, shifted_up):
                self.assertEqual(sc.declspec_findings(variant, rel), [], rel)
            self.assertTrue(sc.declspec_findings(base + "\n" + extra_decl, rel), rel)

    def test_export_objects_copies_repo_relative_includes_json(self):
        import ast, shutil
        src = (Path(__file__).resolve().parents[3] / "tools/judge/bin/judge.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        fn_node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "export_objects")
        ns = {"Path": Path, "json": json, "shutil": shutil}
        exec(compile(ast.Module(body=[fn_node], type_ignores=[]), "judge.py", "exec"), ns)
        export_objects = ns["export_objects"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job, dest, cache = root / "job", root / "out", root / "cache"
            (job / "obj").mkdir(parents=True)
            (job / "include").mkdir()
            hdr = job / "include" / "Foo.h"
            hdr.write_text("struct Foo {};\n", encoding="utf-8")
            obj = job / "obj" / "src_A.cpp.obj"
            obj.write_bytes(b"OBJ1")
            obj.with_suffix(".obj.includes.json").write_text(
                json.dumps([str(hdr), "C:/SDK/windows.h"]), encoding="utf-8")
            cache.mkdir()
            (cache / "object.obj").write_bytes(b"OBJ2")
            (cache / "result.json").write_text(json.dumps({
                "compiler_headers": [{"kind": "repo", "path": "include/Bar.h"}, {"kind": "sdk", "path": "win.h"}]
            }), encoding="utf-8")
            export_objects(dest, job, [
                {"tu": "src/A.cpp", "cache_hit": False},
                {"tu": "src/B.cpp", "cache_hit": True, "cache_artifact": str(cache)},
            ])
            self.assertEqual(json.loads((dest / "src_A.cpp.obj.includes.json").read_text()), ["include/Foo.h"])
            self.assertEqual(json.loads((dest / "src_B.cpp.obj.includes.json").read_text()), ["include/Bar.h"])
            # All-cache-hit runs pass job=None (no compile scratch directory was created).
            dest_cached = root / "out_cached"
            export_objects(dest_cached, None, [
                {"tu": "src/B.cpp", "cache_hit": True, "cache_artifact": str(cache)},
            ])
            self.assertEqual((dest_cached / "src_B.cpp.obj").read_bytes(), b"OBJ2")
            self.assertEqual(json.loads((dest_cached / "src_B.cpp.obj.includes.json").read_text()), ["include/Bar.h"])


if __name__ == "__main__":
    unittest.main()
