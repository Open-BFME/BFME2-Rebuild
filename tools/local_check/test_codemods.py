#!/usr/bin/env python3
"""Acceptance tests for the PR-0b Class A codemods (tools/local_check/codemods/).

Synthetic trees cover every refusal; real-repository tests read this checkout's HEAD through the shared
tools/gates/debt_inventory.py inventory. Live tests compile with the verified VC++ 7.1 toolchain (cl.exe
13.10.3077) and run precheck.py --cleanup end to end; without a toolchain they are skipped, and with
BFME_REQUIRE_VC71=1 a missing compiler fails instead (a skipped compiler test is never compiler proof).

  py -3.12 -B tools/local_check/test_codemods.py
  py -3.13 -B tools/local_check/test_codemods.py
"""

import ast
import builtins
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.dont_write_bytecode = True
for _path in (str(HERE), str(REPO / "tools/gates")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import codemods  # noqa: E402
from codemods import enum_literals, fieldparse_offsetof  # noqa: E402
import coff_identity  # noqa: E402
import debt_inventory  # noqa: E402
import test_precheck_cleanup as pr0  # noqa: E402

REQUIRE_VC71 = os.environ.get("BFME_REQUIRE_VC71") == "1"
PILOT_TU, PILOT_LINE = fieldparse_offsetof.PILOT
PILOT_WRONG = "offsetof(TransportContainModuleData, m_exitPitchRate)"
ENUM_PILOT_TU = "src/Code/GameEngine/Source/GameLogic/Object/Update/LifetimeUpdate.cpp"
SUBOBJECT_TU = "src/unk/O004CEAB7.cpp"
CHAT_TU = "src/Code/GameEngine/Source/GameNetwork/GameSpy/Chat.cpp"
MODULES = [HERE / "codemods/__init__.py", HERE / "codemods/fieldparse_offsetof.py",
           HERE / "codemods/enum_literals.py", Path(__file__).resolve()]
LOCAL_MODULES = {"codemods", "debt_inventory", "cpp", "ratchets", "coff_identity", "precheck", "backends",
                 "setup_toolchain", "verify_toolchain", "test_precheck_cleanup", "enum_literals",
                 "fieldparse_offsetof"}


def inventory(files):
    return debt_inventory.inventory(files)


def fp_plan(files):
    return fieldparse_offsetof.build_plan(files, inventory(files))


def en_plan(files):
    return enum_literals.build_plan(files, inventory(files))


def reasons(plan):
    return set(plan.skipped)


# ---------------------------------------------------------------------------------------------------------------
# Synthetic FieldParse trees

HEADER = """#pragma once
#include <stddef.h>
struct FieldParse { const char *token; void *parse; const void *data; int offset; };
class MultiIniFieldParse { public: void add(const FieldParse *f, unsigned int extra = 0); };
class WidgetModuleData
{
public:
	static void buildFieldParse(MultiIniFieldParse &parse);
	static const FieldParse s_qualified[];
	int m_first;
	int m_second;
private:
	int m_hidden;
protected:
	int m_guarded;
};
typedef char WidgetFirst[(offsetof(WidgetModuleData, m_first) == 0x4) ? 1 : -1];
typedef char WidgetSecond[offsetof(WidgetModuleData,m_second)==0x8?1:-1];
typedef char WidgetHidden[(offsetof(WidgetModuleData, m_hidden) == 0xC) ? 1 : -1];
typedef char WidgetGuarded[(offsetof(WidgetModuleData, m_guarded) == 0x10) ? 1 : -1];
"""

SOURCE = """#include "Widget.h"
static const FieldParse s_widgetFields[] =
{
	{ "First", 0, 0, 0x4 },
	{ "Second", 0, 0, 0x8 },	// 0x8 stays in this comment
	{ "Hidden", 0, 0, 0xC },
	{ "Guarded", 0, 0, 0x10 },
	{ "Zero", 0, 0, 0 },
	{ "Sum", 0, 0, 0x4 + 4 },
	{ 0, 0, 0, 0 }
};
void WidgetModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	parse.add(s_widgetFields,0);
}
"""


def widget_tree(source=SOURCE, header=HEADER):
    return {"include/Widget.h": header, "src/Widget.cpp": source}


class FieldParseSyntheticTests(unittest.TestCase):
    def test_unspaced_add_owner_and_exact_token_rewrite(self):
        files = widget_tree()
        plan = fp_plan(files)
        self.assertEqual([(s.line, s.old, s.new) for s in plan.sites],
                         [(4, "0x4", "offsetof(WidgetModuleData, m_first)"),
                          (5, "0x8", "offsetof(WidgetModuleData, m_second)")])
        out = codemods.rewrite(files, plan.sites)["src/Widget.cpp"]
        self.assertEqual(out.count("\n"), SOURCE.count("\n"))
        self.assertIn('{ "Second", 0, 0, offsetof(WidgetModuleData, m_second) },\t// 0x8 stays in this comment', out)
        self.assertIn('{ "Zero", 0, 0, 0 },', out)
        self.assertIn('{ "Sum", 0, 0, 0x4 + 4 },', out)

    def test_private_protected_zero_and_arithmetic_skips(self):
        plan = fp_plan(widget_tree())
        self.assertIn("member is private (C2248)", reasons(plan))
        self.assertIn("member is protected (C2248)", reasons(plan))
        self.assertIn("not a bare literal", reasons(plan))
        self.assertFalse(any(s.old in ("0xC", "0x10", "0") for s in plan.sites))

    def test_arrow_add_and_qualified_table(self):
        source = """#include "Widget.h"
const FieldParse WidgetModuleData::s_qualified[] = {
	{ "First", 0, 0, 0x4 },
	{ 0, 0, 0, 0 }
};
void WidgetModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	MultiIniFieldParse *p = &parse;
	p->add( WidgetModuleData::s_qualified , 0 );
}
"""
        plan = fp_plan(widget_tree(source))
        self.assertEqual([(s.line, s.new) for s in plan.sites], [(3, "offsetof(WidgetModuleData, m_first)")])

    def test_shared_table_and_double_add_skips(self):
        shared = SOURCE + """class OtherModuleData { public: static void buildFieldParse(MultiIniFieldParse &parse); };
void OtherModuleData::buildFieldParse(MultiIniFieldParse &parse) { parse.add(s_widgetFields, 0); }
"""
        plan = fp_plan(widget_tree(shared))
        self.assertEqual(plan.sites, [])
        self.assertIn("shared table", reasons(plan))
        twice = SOURCE.replace("parse.add(s_widgetFields,0);", "parse.add(s_widgetFields,0);\n\tparse.add(s_widgetFields, 0);")
        plan = fp_plan(widget_tree(twice))
        self.assertEqual(plan.sites, [])
        self.assertIn("shared table", reasons(plan))
        elsewhere = SOURCE + "void reuse(MultiIniFieldParse &p) { p.add(s_widgetFields, 0); }\n"
        plan = fp_plan(widget_tree(elsewhere))
        self.assertEqual(plan.sites, [])
        self.assertIn("table is added more than once", reasons(plan))

    def test_non_zero_sub_object_add_skip(self):
        sub = SOURCE.replace("parse.add(s_widgetFields,0);", "parse.add(s_widgetFields, offsetof(WidgetModuleData, m_second));")
        plan = fp_plan(widget_tree(sub))
        self.assertEqual(plan.sites, [])
        self.assertIn("sub-object table (non-zero add offset)", reasons(plan))

    def test_stride_skip(self):
        stride = SOURCE.replace('{ "Zero", 0, 0, 0 },', '{ "S0", 0, 0, 0 * sizeof(int) },\n\t{ "S1", 0, 0, sizeof( int ) * 1 },')
        plan = fp_plan(widget_tree(stride))
        self.assertEqual(plan.skipped["proven array-element stride (not debt)"], 2)

    def test_line_frozen_skip(self):
        frozen = SOURCE + "int g_line = __LINE__;\n"
        plan = fp_plan(widget_tree(frozen))
        self.assertEqual(plan.sites, [])
        self.assertIn("line-frozen file", reasons(plan))

    def test_ambiguous_asserts_at_one_offset(self):
        header = HEADER + "typedef char WidgetAlias[(offsetof(WidgetModuleData, m_second) == 0x4) ? 1 : -1];\n"
        plan = fp_plan(widget_tree(header=header))
        self.assertNotIn(4, [s.line for s in plan.sites])
        # A dotted designator at the same offset is invisible to the inventory regex but still ambiguous here.
        header = HEADER.replace("\tint m_first;", "\tstruct Inner { int x; } m_inner;\n\tint m_first;") + \
            "typedef char WidgetInner[(offsetof(WidgetModuleData, m_inner.x) == 0x4) ? 1 : -1];\n"
        plan = fp_plan(widget_tree(header=header))
        self.assertNotIn(4, [s.line for s in plan.sites])
        self.assertIn("offset assertions name 2 members of the owner at this offset", reasons(plan))

    def test_assertion_must_be_visible_before_the_table(self):
        files = widget_tree(SOURCE.replace('#include "Widget.h"\n', '#include "Fields.h"\n'))
        files["include/Fields.h"] = HEADER.split("typedef char WidgetFirst")[0]
        files["include/Widget.h"] = '#include "Fields.h"\n' + HEADER[HEADER.index("typedef char WidgetFirst"):]
        plan = fp_plan(files)
        self.assertEqual(plan.sites, [])
        self.assertIn("no offset assertion for the member is visible to the TU before the table", reasons(plan))

    def test_crlf_offsets_and_line_count(self):
        files = {p: t.replace("\n", "\r\n") for p, t in widget_tree().items()}
        plan = fp_plan(files)
        self.assertEqual(len(plan.sites), 2)
        out = codemods.rewrite(files, plan.sites)["src/Widget.cpp"]
        self.assertEqual(out.count("\n"), files["src/Widget.cpp"].count("\n"))
        self.assertEqual(out.count("\r\n"), files["src/Widget.cpp"].count("\r\n"))
        self.assertIn('{ "First", 0, 0, offsetof(WidgetModuleData, m_first) },\r\n', out)

    def test_assertion_spellings(self):
        text = """
typedef char A[(offsetof(C, m_a) == 0x10) ? 1 : -1];
typedef char B[offsetof(C,m_b)==0x14?1:-1];
typedef char D[offsetof( ::N::C , m_d ) == 24 ? 1 : -1];
typedef char E[(0x1C == offsetof(C, m_e)) ? 1 : -1];
typedef char F[(offsetof(C, m_f) == 0x20 &&
                offsetof(C, m_g.x) == 0x24 && offsetof(C, m_h[2]) == 0x28) ? 1 : -1];
typedef char T[(offsetof(Tpl<int, 2>, m_t) == 4) ? 1 : -1];
// typedef char Z[(offsetof(C, m_comment) == 0x30) ? 1 : -1];
"""
        rows = {(short, d): v for _, short, d, v, _ in fieldparse_offsetof.assertions("x.h", codemods.lex(text))}
        self.assertEqual(rows, {("C", "m_a"): 0x10, ("C", "m_b"): 0x14, ("C", "m_d"): 24, ("C", "m_e"): 0x1C,
                                ("C", "m_f"): 0x20, ("C", "m_g.x"): 0x24, ("C", "m_h[2]"): 0x28, ("Tpl", "m_t"): 4})

    def test_apply_refuses_overlap_stale_and_line_changes(self):
        site = codemods.Site("a.cpp", 1, 0, 3, "abc", "x\ny")
        with self.assertRaises(ValueError):
            codemods.apply_sites("abc\n", [site])
        with self.assertRaises(ValueError):
            codemods.apply_sites("abd\n", [codemods.Site("a.cpp", 1, 0, 3, "abc", "x")])
        with self.assertRaises(ValueError):
            codemods.apply_sites("abcd\n", [codemods.Site("a.cpp", 1, 0, 3, "abc", "x"),
                                            codemods.Site("a.cpp", 1, 2, 4, "cd", "y")])


# ---------------------------------------------------------------------------------------------------------------
# Synthetic enum trees

ENUM_HEADER = """#pragma once
enum Colour
{
	COLOUR_RED,
	COLOUR_GREEN = 4,
	COLOUR_NEG = -2,
	COLOUR_BIT = 1 << 4,
};
enum Twice { TWICE_A = 0, TWICE_B = 0, TWICE_C = 1 };
enum Holder { HOLDER_REAL = 1, HOLDER_0x10 = 16 };
enum Chained { CHAINED_A = 1, CHAINED_B = CHAINED_A + 1 };
class Box { public: enum Inner { INNER_A = 1 }; Box(Colour c); Colour m_c; };
#define MACRO_NAME 3
enum Clash { MACRO_NAME_X = 7 };
"""

ENUM_SOURCE = """#include "Enums.h"
Box::Box(Colour c) : m_c((Colour)4)
{
	Colour a = (Colour)0;
	Colour b = (Colour)-2;
	Colour c2 = Colour(4);
	Colour d = (Colour) 16;
	Colour e = (Colour)/* why */4;
	Twice t = (Twice)0;
	Twice u = (Twice)1;
	Holder h = (Holder)16;
	Chained k = (Chained)1;
	Box::Inner i = (Box::Inner)1;
	Colour f = (Colour)
		4;
}
#define LATER ((Colour)4)
"""


def enum_tree(source=ENUM_SOURCE, header=ENUM_HEADER):
    return {"include/Enums.h": header, "src/Enums.cpp": source}


class EnumSyntheticTests(unittest.TestCase):
    def test_unique_literal_casts_rewrite_exact_spans(self):
        files = enum_tree()
        plan = en_plan(files)
        got = sorted((s.line, s.old, s.new) for s in plan.sites)
        self.assertEqual(got, [(2, "(Colour)4", "COLOUR_GREEN"), (4, "(Colour)0", "COLOUR_RED"),
                               (5, "(Colour)-2", "COLOUR_NEG"), (7, "(Colour) 16", "COLOUR_BIT"),
                               (10, "(Twice)1", "TWICE_C")])
        out = codemods.rewrite(files, plan.sites)["src/Enums.cpp"]
        self.assertEqual(out.count("\n"), ENUM_SOURCE.count("\n"))
        self.assertIn("Box::Box(Colour c) : m_c(COLOUR_GREEN)", out)
        self.assertIn("Colour c2 = Colour(4);", out)  # functional casts are not rows

    def test_refusals(self):
        plan = en_plan(enum_tree())
        r = reasons(plan)
        self.assertIn("several enumerators have the value (duplicate or double zero)", r)
        self.assertIn("only a placeholder enumerator has this value", r)
        self.assertIn("an enumerator initializer is not a literal (names another enumerator or macro)", r)
        self.assertIn("cast text holds something other than its tokens and spaces", r)
        self.assertIn("cast spans lines", r)
        self.assertIn("cast is inside a preprocessor directive", r)

    def test_class_scope_enum_skip(self):
        source = '#include "Enums.h"\nint f() { return (Inner)1; }\n'
        plan = en_plan(enum_tree(source))
        self.assertEqual(plan.sites, [])
        self.assertIn("enum is defined inside a class scope (enumerators need qualification)", reasons(plan))

    def test_header_must_be_included_above_the_cast(self):
        plan = en_plan(enum_tree('int f() { return (Colour)4; }\n#include "Enums.h"\n'))
        self.assertEqual(plan.sites, [])
        self.assertIn("the enum's header is not included above the cast (enumerator not in scope)", reasons(plan))
        files = enum_tree('#include "Other.h"\nint f() { return (Colour)4; }\n')
        files["include/Other.h"] = "enum Colour;\n"
        plan = en_plan(files)
        self.assertEqual(plan.sites, [])

    def test_name_clash_macro_and_line_frozen(self):
        header = ENUM_HEADER + "enum Again { COLOUR_GREEN_X = 1 };\n"
        clash = header.replace("enum Again { COLOUR_GREEN_X = 1 };", "struct S { enum { COLOUR_GREEN } m; };")
        plan = en_plan(enum_tree('#include "Enums.h"\nColour g = (Colour)4;\n', clash))
        self.assertIn("another enum in the tree spells the same enumerator name", reasons(plan))
        macro = ENUM_HEADER + "#define COLOUR_GREEN 4\n"
        plan = en_plan(enum_tree('#include "Enums.h"\nColour g = (Colour)4;\n', macro))
        self.assertIn("a macro in the tree has the enumerator's name", reasons(plan))
        plan = en_plan(enum_tree('#include "Enums.h"\nColour g = (Colour)4;\nint l = __LINE__;\n'))
        self.assertEqual(plan.sites, [])
        self.assertIn("line-frozen file", reasons(plan))

    def test_sentinel_and_excluded_enums(self):
        header = ENUM_HEADER + ("enum ObjectID { INVALID_ID = 0, FORCE_OBJECTID_TO_LONG_SIZE = 0x7ffffff };\n"
                                "enum UpdateSleepTime { UPDATE_SLEEP_NONE = 1 };\n"
                                "enum ModelConditionFlagType { MODELCONDITION_A = 0, MODELCONDITION_B = 1 };\n")
        source = ('#include "Enums.h"\nObjectID o = (ObjectID)0;\nUpdateSleepTime s = (UpdateSleepTime)1;\n'
                  'ModelConditionFlagType m = (ModelConditionFlagType)1;\n')
        plan = en_plan(enum_tree(source, header))
        self.assertEqual(plan.sites, [])
        self.assertEqual(plan.skipped["sentinel or opaque enum"], 2)
        self.assertEqual(plan.skipped["excluded enum"], 1)


# ---------------------------------------------------------------------------------------------------------------
# Selection, reports and command line


class SelectionTests(unittest.TestCase):
    def plan(self, n):
        plan = codemods.Plan("x")
        plan.sites = [codemods.Site(f"src/f{i}.cpp", 1, 0, 1, "1", "ONE") for i in range(n)]
        return plan

    def test_empty_selection_is_refused(self):
        sites, refused = codemods.select(self.plan(0))
        self.assertEqual(sites, [])
        self.assertIn("0/0", refused)
        sites, refused = codemods.select(self.plan(3), ["src/missing.cpp"])
        self.assertIn("0/0", refused)

    def test_pilot_default_targets_and_batch_limit(self):
        sites, refused = codemods.select(self.plan(5))
        self.assertIsNone(refused)
        self.assertEqual([s.path for s in sites], ["src/f0.cpp"])
        sites, _ = codemods.select(self.plan(5), ["src/f3.cpp:1"])
        self.assertEqual([s.path for s in sites], ["src/f3.cpp"])
        sites, _ = codemods.select(self.plan(60), batch_size=50)
        self.assertEqual(len(sites), 50)
        self.assertIn("exceeds", codemods.select(self.plan(60), batch_size=51)[1])
        self.assertIn("at least 1", codemods.select(self.plan(2), batch_size=0)[1])

    def test_report_fields(self):
        plan = self.plan(2)
        plan.lexical_hits = 9
        plan.skip("why")
        files = {"src/f0.cpp": "1\n", "src/f1.cpp": "1\n", "src/g.cpp": '#include "f0.cpp"\n'}
        data = codemods.report(plan, plan.sites[:1], files)
        for key in ("lexical_hits", "eligible_sites", "applied_sites", "skipped_reasons", "affected_tus"):
            self.assertIn(key, data)
        self.assertEqual((data["lexical_hits"], data["eligible_sites"], data["applied_sites"]), (9, 2, 0))
        self.assertEqual(data["affected_tus"], ["src/f0.cpp", "src/g.cpp"])


class GitFixture(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix="bfme2-codemod-test-")
        self.repo = Path(self.scratch.name)
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        self.git = lambda *a: subprocess.run(["git", "-C", str(self.repo), *a], env=env, capture_output=True,
                                             text=True, check=True).stdout
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        for path, text in {**widget_tree(), **enum_tree()}.items():
            target = self.repo / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(text.encode("utf-8"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "fixture")
        self.cache = tempfile.TemporaryDirectory(prefix="bfme2-codemod-cache-")
        self.patch = mock.patch.object(debt_inventory, "cache_dir", return_value=Path(self.cache.name))
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.cache.cleanup()
        self.scratch.cleanup()

    def run_cli(self, module, *argv):
        lines = []
        code = codemods.main(module.NAME, module.build_plan, ["--repo", str(self.repo), *argv], out=lines.append)
        return code, "\n".join(lines)

    def digest(self):
        return {p: hashlib.sha256((self.repo / p).read_bytes()).hexdigest() for p in ("src/Widget.cpp", "src/Enums.cpp")}


class CommandLineTests(GitFixture):
    def test_dry_run_never_mutates(self):
        before = self.digest()
        for module, flag in ((fieldparse_offsetof, "--dry-run"), (fieldparse_offsetof, None), (enum_literals, "--dry-run")):
            code, out = self.run_cli(module, *([flag] if flag else []))
            self.assertEqual(code, 0, out)
            self.assertIn("applied 0 (dry-run)", out)
        self.assertEqual(self.digest(), before)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_apply_rewrites_in_place_preserving_lines(self):
        code, out = self.run_cli(fieldparse_offsetof, "--apply", "--files", "src/Widget.cpp")
        self.assertEqual(code, 0, out)
        text = (self.repo / "src/Widget.cpp").read_text(encoding="utf-8")
        self.assertIn("offsetof(WidgetModuleData, m_first)", text)
        self.assertEqual(text.count("\n"), SOURCE.count("\n"))
        self.assertIn("applied 2 (apply)", out)

    def test_failed_verification_applies_nothing(self):
        before = self.digest()
        failed = {"head": "x", "exit": 1, "certified": False, "rules": ["object-drift"], "affected": [],
                  "identity": {"identical": 0, "total": 1, "units": {}}, "partial_regressions": [], "output": ""}
        with mock.patch.object(codemods, "verify", return_value=failed):
            code, out = self.run_cli(fieldparse_offsetof, "--apply", "--verify")
        self.assertEqual(code, 1)
        self.assertIn("nothing was applied", out)
        self.assertEqual(self.digest(), before)

    def test_apply_refuses_a_dirty_file(self):
        (self.repo / "src/Enums.cpp").write_text(ENUM_SOURCE + "// local edit\n", encoding="utf-8")
        code, out = self.run_cli(enum_literals, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("working tree differs", out)

    def test_zero_affected_tus_is_refused(self):
        code, out = self.run_cli(enum_literals, "--files", "src/Missing.cpp")
        self.assertEqual(code, 1)
        self.assertIn("0/0 is never a measured pass", out)
        self.assertIn("Affected TUs: none", out)

    def test_multi_file_batch_needs_a_landed_pilot(self):
        extra = self.repo / "src/Second.cpp"
        extra.write_text('#include "Enums.h"\nColour g = (Colour)4;\n', encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "second")
        code, out = self.run_cli(enum_literals, "--batch-size", "30")
        self.assertEqual(code, 1)
        self.assertIn("needs a landed single-TU pilot", out)
        code, out = self.run_cli(enum_literals, "--batch-size", "30", "--pilot-verified")
        self.assertEqual(code, 0, out)
        self.assertIn("selected 6 in 2 files", out)

    def test_verify_runs_precheck_cleanup_preview(self):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append(cmd)
            out = Path(cmd[cmd.index("--json") + 1])
            out.write_text('{"rules": [], "affected": ["src/Widget.cpp"], "cleanup": {"identity": {"status": '
                           '"identical", "identical": 1, "total": 1, "units": {"src/Widget.cpp": {"identical": true, '
                           '"sections": [3, 3], "symbols": [4, 4], "reasons": []}}}}}', encoding="utf-8")
            return subprocess.CompletedProcess(cmd, 0, "CLEANUP PASS", "")

        result = codemods.verify(self.repo, "HEAD", {"src/Widget.cpp": "int x;\n"}, "t", run=fake_run)
        self.assertTrue(result["certified"])
        cmd = calls[0]
        for flag in ("--cleanup", "--trusted-batch-preview", "--backend", "host", "-B"):
            self.assertIn(flag, cmd)
        self.assertEqual(self.git("show", f"{result['head']}:src/Widget.cpp"), "int x;\n")
        self.assertEqual(self.git("status", "--porcelain"), "")


# ---------------------------------------------------------------------------------------------------------------
# Real repository (this checkout's HEAD)


class Real:
    _data = None

    @classmethod
    def get(cls):
        if cls._data is None:
            files = codemods.tree_files(REPO, "HEAD")
            inv = codemods.tree_inventory(REPO, "HEAD")
            cls._data = (files, inv, fieldparse_offsetof.build_plan(files, inv),
                         enum_literals.build_plan(files, inv))
        return cls._data


class RealRepositoryTests(unittest.TestCase):
    def test_pilot_is_an_eligible_site(self):
        files, _, plan, _ = Real.get()
        pilot = [s for s in plan.sites if (s.path, s.line) == (PILOT_TU, PILOT_LINE)]
        self.assertEqual(len(pilot), 1)
        self.assertEqual((pilot[0].old, pilot[0].new), ("0x98", fieldparse_offsetof.PILOT_LANDED))
        self.assertGreaterEqual(plan.eligible_sites, 1)
        self.assertLessEqual(plan.eligible_sites, plan.lexical_hits)

    def test_sub_object_table_o004ceab7(self):
        files, _, plan, _ = Real.get()
        text = files[SUBOBJECT_TU]
        lines = text.split("\n")
        self.assertIn("parse.add(s_crushingScanFields, offsetof(", lines[32])  # line 33
        owners = debt_inventory.table_owners(codemods.lex(text))
        (owner, offset, count), = owners["s_crushingScanFields"]
        self.assertEqual((owner, count), ("NotifyTargetsOfImminentProbableCrushingUpdateModuleData", 1))
        self.assertNotEqual(list(offset), ["0"])
        self.assertFalse(any(s.path == SUBOBJECT_TU for s in plan.sites))
        # A bare literal in that table is refused as a sub-object table, never rewritten against the owner.
        bare = text.replace("offsetof(CrushingScanParameters, m_scanHeight)", "0x8", 1)
        rows = debt_inventory.fieldparse_rows(SUBOBJECT_TU, codemods.lex(bare))
        self.assertEqual([(r.eligible, r.reason) for r in rows], [(False, "sub-object table (non-zero add offset)")])
        sub = fieldparse_offsetof.build_plan({**files, SUBOBJECT_TU: bare},
                                             debt_inventory.Inventory(rows))
        self.assertEqual(sub.sites, [])
        self.assertEqual(sub.skipped["sub-object table (non-zero add offset)"], 1)

    def test_chat_strides_are_skipped(self):
        files, _, plan, _ = Real.get()
        self.assertFalse(any(s.path == CHAT_TU for s in plan.sites))
        rows = [r for r in plan.skipped_rows if r["path"] == CHAT_TU]
        self.assertTrue(rows)
        self.assertEqual({r["reason"] for r in rows}, {"proven array-element stride (not debt)"})

    def test_offset_assert_audit_misses_nothing(self):
        files, *_ = Real.get()
        audit = fieldparse_offsetof.audit(files)
        self.assertGreater(audit["assertions"], 2000)
        self.assertEqual(audit["missed_by_inventory"], [])

    def test_real_enum_skips(self):
        _, inv, _, plan = Real.get()
        names = {"ObjectStatusTypes", "AICommandType", "NameKeyType", "UpdateSleepTime", "ModelConditionFlagType"}
        by_enum = {}
        for row in plan.skipped_rows:
            name = re.match(r"^\((\w+)\)", row["detail"]).group(1)
            by_enum.setdefault(name, set()).add(row["reason"])
        for name in names:
            self.assertIn(name, by_enum, name)
        self.assertFalse(any(re.match(r"^\((\w+)\)", s.detail).group(1) in names for s in plan.sites))
        self.assertIn("an enumerator initializer is not a literal (names another enumerator or macro)",
                      by_enum["ObjectStatusTypes"])
        self.assertIn("several enumerators have the value (duplicate or double zero)", by_enum["ObjectStatusTypes"])
        self.assertTrue(by_enum["AICommandType"] <= {"no enumerator has the value",
                                                    "an enumerator initializer is not a literal (names another enumerator or macro)"})
        self.assertEqual(by_enum["NameKeyType"], {"sentinel or opaque enum"})
        self.assertEqual(by_enum["UpdateSleepTime"], {"sentinel or opaque enum"})
        self.assertEqual(by_enum["ModelConditionFlagType"], {"excluded enum"})
        self.assertEqual(by_enum["ObjectID"], {"sentinel or opaque enum"})

    def test_real_enum_scope_check(self):
        _, _, _, plan = Real.get()
        out = [r for r in plan.skipped_rows if r["path"].endswith("GameLogic/AI/AIStates.cpp")
               and r["detail"].startswith("(DisabledType)")]
        self.assertTrue(out)
        self.assertEqual({r["reason"] for r in out},
                         {"the enum's header is not included above the cast (enumerator not in scope)"})
        pilot = [s for s in plan.sites if s.path == ENUM_PILOT_TU]
        self.assertEqual([(s.old, s.new) for s in pilot], [("(DeathType)0", "DEATH_NORMAL")])

    def test_real_rewrites_preserve_line_counts(self):
        files, _, fp, en = Real.get()
        for plan in (fp, en):
            for path, text in codemods.rewrite(files, plan.sites).items():
                self.assertEqual(text.count("\n"), files[path].count("\n"), path)
                self.assertEqual(len(text.splitlines()), len(files[path].splitlines()), path)


# ---------------------------------------------------------------------------------------------------------------
# Hygiene


class HygieneTests(unittest.TestCase):
    def test_standard_library_only(self):
        allowed = set(sys.stdlib_module_names) | LOCAL_MODULES
        for path in MODULES:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [] if node.level else [node.module.split(".")[0]]
                else:
                    continue
                for name in names:
                    self.assertIn(name, allowed, f"{path.name} imports {name}")

    def test_codemods_never_name_the_retail_image(self):
        for path in MODULES[:3]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("game.dat", text.replace("never reads `baseline/game.dat`", ""), path.name)
            self.assertNotIn("retail_enrichment", text, path.name)

    def test_planning_reads_no_retail_image(self):
        opened = []
        real_open, real_read = builtins.open, Path.read_bytes

        def spy_open(file, *a, **k):
            opened.append(str(file))
            return real_open(file, *a, **k)

        def spy_read(self):
            opened.append(str(self))
            return real_read(self)

        files, inv, *_ = Real.get()
        with mock.patch("builtins.open", spy_open), mock.patch.object(Path, "read_bytes", spy_read), \
                mock.patch.object(io, "open", spy_open), \
                mock.patch.object(debt_inventory, "retail_enrichment", side_effect=AssertionError("retail read")), \
                mock.patch.object(debt_inventory, "retail_sections", side_effect=AssertionError("retail read")):
            fieldparse_offsetof.build_plan(files, inv)
            enum_literals.build_plan(files, inv)
            codemods.tree_inventory(REPO, "HEAD")
        self.assertFalse([p for p in opened if p.replace("\\", "/").endswith("game.dat")])


# ---------------------------------------------------------------------------------------------------------------
# Live VC++ 7.1


class LiveCodemodTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compiler = pr0.LiveCompiler.get()
        cls.scratch = None
        if cls.compiler.backend is None:
            return
        cls.scratch = tempfile.TemporaryDirectory(prefix="bfme2-codemod-live-")
        cls.tree = Path(cls.scratch.name).resolve() / "tree"
        pr0.export_tree(cls.tree)

    @classmethod
    def tearDownClass(cls):
        if cls.scratch is not None:
            cls.scratch.cleanup()

    def setUp(self):
        self.compiler.require(self)

    def compile(self, tu, text):
        return self.compiler.compile(self.tree, tu, text)

    def rewritten(self, plan, tu, line=None):
        files, *_ = Real.get()
        sites, refused = codemods.select(plan, [f"{tu}:{line}" if line else tu])
        self.assertIsNone(refused)
        return files[tu], codemods.rewrite(files, sites)[tu], sites

    def test_transport_contain_pilot_full_identity_and_wrong_member_refusal(self):
        _, _, plan, _ = Real.get()
        original, head_text, sites = self.rewritten(plan, PILOT_TU, PILOT_LINE)
        self.assertEqual(len(sites), 1)
        try:
            base = self.compile(PILOT_TU, original)
            head = self.compile(PILOT_TU, head_text)
            wrong = self.compile(PILOT_TU, head_text.replace(fieldparse_offsetof.PILOT_LANDED, PILOT_WRONG))
        finally:
            self.compile(PILOT_TU, original)
        result = coff_identity.compare_bytes(base, head)
        self.assertTrue(result.identical, result.reasons)
        self.assertEqual((result.sections, result.symbols), ((84, 84), (122, 122)))
        refused = coff_identity.compare_bytes(base, wrong)
        self.assertFalse(refused.identical)
        self.assertTrue(any(".rdata" in r and "content" in r for r in refused.reasons), refused.reasons)

    def test_enum_pilot_full_identity(self):
        _, _, _, plan = Real.get()
        original, head_text, sites = self.rewritten(plan, ENUM_PILOT_TU)
        self.assertEqual([(s.old, s.new) for s in sites], [("(DeathType)0", "DEATH_NORMAL")])
        try:
            base = self.compile(ENUM_PILOT_TU, original)
            head = self.compile(ENUM_PILOT_TU, head_text)
        finally:
            self.compile(ENUM_PILOT_TU, original)
        result = coff_identity.compare_bytes(base, head)
        self.assertTrue(result.identical, result.reasons)
        self.assertEqual(result.sections[0], result.sections[1])
        self.assertEqual(result.symbols[0], result.symbols[1])
        self.assertGreater(result.sections[1], 0)
        self.assertGreater(result.symbols[1], 0)


class LivePrecheckTests(unittest.TestCase):
    """codemods.verify(): precheck.py --cleanup --trusted-batch-preview --backend host, end to end."""

    def setUp(self):
        pr0.LiveCompiler.get().require(self)
        if not (REPO / "baseline/game.dat").is_file():
            if REQUIRE_VC71:
                self.fail("BFME_REQUIRE_VC71=1 but baseline/game.dat is not present for the judge")
            self.skipTest("baseline/game.dat is not present")

    def verify(self, plan, tu, line=None):
        files, *_ = Real.get()
        sites, refused = codemods.select(plan, [f"{tu}:{line}" if line else tu])
        self.assertIsNone(refused)
        return codemods.verify(REPO, "HEAD", codemods.rewrite(files, sites), "test")

    def test_fieldparse_pilot_certifies(self):
        result = self.verify(Real.get()[2], PILOT_TU, PILOT_LINE)
        self.assertTrue(result["certified"], result["output"])
        unit = result["identity"]["units"][PILOT_TU]
        self.assertEqual((unit["sections"], unit["symbols"]), ([84, 84], [122, 122]))
        self.assertIn("CLEANUP PASS: 1/1", result["output"])

    def test_enum_pilot_certifies(self):
        result = self.verify(Real.get()[3], ENUM_PILOT_TU)
        self.assertTrue(result["certified"], result["output"])
        unit = result["identity"]["units"][ENUM_PILOT_TU]
        self.assertTrue(unit["identical"])
        self.assertEqual(unit["sections"][0], unit["sections"][1])
        self.assertEqual(unit["symbols"][0], unit["symbols"][1])
        self.assertIn("CLEANUP PASS: 1/1", result["output"])


if __name__ == "__main__":
    unittest.main()
