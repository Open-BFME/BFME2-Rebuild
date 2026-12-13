"""Affected-TU coverage for VC7.1 preprocessor edge cases."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_merge_queue import Git, commit_queue, intake, make_repo, mq_env, mq_plan
from pool_protocol import ProtocolError, compiler_source_problem, encode


class IntakeDependencyTests(unittest.TestCase):
    def test_scanner_matches_tokenizer_for_ordinary_and_ambiguous_lines(self):
        for text in (
            ' // #include "no.h"\n\t# include "Dir\\a.h" // comment\n#include <foo> text\n',
            '#include MACRO\n#include_next <no.h>\n#include\n#include "a//b.h"\n',
            '#include <a//b.h>\n#define S "#include"\n\x0b#\tinclude<yes.h>\n',
            '/* A\n */ # /**/include /**/ "foo.h"\n%:include "bar.h"\n',
            '// Include documentation\n#includeé "no.h"\n#include "café.h"\n',
        ):
            with self.subTest(text=text):
                self.assertEqual(intake.literal_includes(encode(text.encode())), intake._token_includes(text))
        self.assertEqual(intake.literal_includes(encode(
            b'\xef\xbb\xbf??=inc??/\r\nlude "A.h"\r// splice\\\r#include "no.h"\r\n'
            b'// spaces\\ \n#inc\\\nlude <B.h>\n')), ("a.h", "b.h"))

    def test_batched_scope_follows_both_trees_and_cpp_readers(self):
        files = {
            "include/Old.h": "int old;\n",
            "include/Alias.h": "#include SELECTED\n",
            "src/U.CPP": '#include "old.h"\n',
            "src/U2.cpp": '#include "New.h"\n',
            "src/Reader.c": '#include "../src/u.CpP"\n',
            "src/Other.cpp": '#include "Alias.h"\n',
            "src/Unrelated.cpp": "int unrelated;\n",
        }
        with tempfile.TemporaryDirectory() as td:
            work, remote, base = make_repo(Path(td), files)
            head = commit_queue(work, remote, {"include/New.h": "int added;\n"}, deletes=["include/Old.h"])
            git = Git(remote)
            changed = ["include/Old.h", "include/New.h"]
            with patch.object(git, "run", wraps=git.run) as run:
                result = intake.affected_revisions(git, base, head, changed)
            self.assertEqual(result, {"src/U.CPP", "src/U2.cpp", "src/Reader.c", "src/Other.cpp"})
            commands = [c.args[:2] for c in run.call_args_list]
            self.assertEqual(commands.count(("cat-file", "--batch")), 1)
            self.assertFalse(any(cmd[0] == "archive" for cmd in commands))
            self.assertEqual(intake.affected_revisions(git, base, head, ["src/U.CPP"]),
                             {"src/U.CPP", "src/Reader.c", "src/Other.cpp"})
            with patch.object(git, "run", wraps=git.run) as run:
                missing = intake.missing_inputs(git, base, head, sorted(result))
            self.assertEqual(missing, {(base, intake.expected_path(path)) for path in result})
            self.assertEqual(run.call_count, 1)

    def test_unchanged_membership_still_checks_changed_readers_outside_seeds(self):
        files = {"include/X.h": "int x;\n", "src/a.cpp": '#include "x.h"\n', "src/b.cpp": "int b;\n"}
        with tempfile.TemporaryDirectory() as td:
            work, remote, base = make_repo(Path(td), files)
            head = commit_queue(work, remote, {"src/a.cpp": "int a;\n", "src/b.cpp": '#include "X.h"\n'})
            self.assertEqual(intake.affected_revisions(Git(remote), base, head, ["include/X.h"]),
                             {"src/a.cpp", "src/b.cpp"})

    def test_scope_respects_archive_attributes_and_artifact_collisions(self):
        files = {"include/X.h": "int x;\n", "src/a.cpp": '#include "X.h"\n',
                 "src/hidden.cpp": '#include "X.h"\n'}
        with tempfile.TemporaryDirectory() as td:
            work, remote, base = make_repo(Path(td), files)
            head = commit_queue(work, remote, {"include/X.h": "int x();\n"})
            (remote / "info").mkdir(exist_ok=True)
            (remote / "info/attributes").write_text("src/hidden.cpp export-ignore\n", encoding="ascii")
            self.assertEqual(intake.affected_revisions(Git(remote), base, head, ["include/X.h"]), {"src/a.cpp"})
        with tempfile.TemporaryDirectory() as td:
            work, remote, base = make_repo(Path(td), files)
            head = commit_queue(work, remote, {"src/Foo/bar.CPP": "int bar;\n", "src/foo_bar.cpp": "int b;\n"})
            with self.assertRaisesRegex(ProtocolError, "artifact name"):
                intake.affected_revisions(Git(remote), base, head, ["include/X.h"])
            git = Git(remote)
            oid = git.value("rev-parse", f"{base}:include/X.h")
            tree = git.tree_with(base, [intake.Change("include/x.H", "100644", oid)])
            with self.assertRaisesRegex(ProtocolError, "unsupported entry"):
                intake.affected_revisions(git, base, tree, ["src/a.cpp"])

    def test_wide_candidate_and_merge_queue_include_indirect_reader(self):
        # VC7.1 /showIncludes reports Foo.h here. A backslash before spaces
        # does not extend the line comment over the next directive.
        wrapper = b'// source directory C:\\  \r\n#include "Foo.h"\r\n'
        self.assertIsNone(compiler_source_problem(wrapper))
        files = {"include/Foo.h": "#define VALUE 1\n", "include/Wrap.h": wrapper}
        for i in range(10):
            header = "Wrap.h" if i == 9 else "Foo.h"
            files[f"src/U{i}.cpp"] = f'#include "{header}"\nint f{i}() {{ return VALUE; }}\n'
            files[f"expected/U{i}.cpp.json"] = "{}\n"
        files["src/Unrelated.cpp"] = "int unrelated;\n"
        files["expected/Unrelated.cpp.json"] = "{}\n"
        expected = [f"src/U{i}.cpp" for i in range(10)]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, remote, base = make_repo(root, files)
            head = commit_queue(work, remote, {"include/Foo.h": "#define VALUE 2\n"})
            event = dict(base=base, head=head, number=42, login="test", uid=1)
            plan = intake.candidate(Git(remote), event)
            self.assertEqual(plan["request_paths"], expected)
            out = root / "plans"
            # Both commits are already in the bare fixture. Skip the runner's
            # checkout alternates and fetch, and exercise the planner directly.
            with patch.object(mq_plan, "_prepare_git", return_value=Git(remote)):
                manifest = mq_plan.plan_merge_group(out, env=mq_env(root, base, head),
                                                    repo_dir=remote, remote=str(remote))
            self.assertEqual(manifest["status"], "planned")
            planned = [path for i in manifest["shards"]
                       for path in intake.read(out / f"shard-{i}/plan.json")["request_paths"]]
            self.assertEqual(sorted(planned), expected)

    def test_literal_prefix_and_true_splices(self):
        files = {
            "include/Foo.h": encode(b"int foo;\n"),
            "include/Bar.h": encode(b"int bar;\n"),
            "src/a.cpp": encode(b'#include "Foo.h" /* note\n */ int ignored;\n'),
            "src/b.cpp": encode(b'// continued\\\n#include "Foo.h"\n'),
            "src/c.cpp": encode(b'#inc\\\nlude <Foo.h>\n'),
            "src/d.cpp": encode(b'// trailing backslash\\\t\n#include "Foo.h"\n'),
        }
        self.assertEqual(intake.affected(files, ["include/Foo.h"]), {"src/a.cpp", "src/c.cpp", "src/d.cpp"})
        self.assertEqual(intake.affected(files, ["include/Bar.h"]), set())

    def test_computed_include_in_unchanged_header_keeps_its_includers(self):
        files = {
            "include/Foo.h": encode(b"int foo;\n"),
            "include/Wrap.h": encode(b"#include HEADER\n"),
            "src/a.cpp": encode(b'#define HEADER "Foo.h"\n#include "Wrap.h"\n'),
            "src/b.cpp": encode(b'/* #include HEADER */\nint b;\n'),
        }
        self.assertEqual(intake.affected(files, ["include/Foo.h"]), {"src/a.cpp"})
        self.assertEqual(intake.affected(files, []), set())
        self.assertEqual(compiler_source_problem(b"#include HEADER\n"), ("source-include", 1))

    def test_identifier_followed_by_quote_and_nonstandard_ascii_spaces(self):
        self.assertEqual(intake._includes(b"abc1'0/*\n#include \"a.h\"\n"), ("a.h",))
        for space in range(0x1c, 0x20):
            data = bytes([space]).join((b"", b"#", b"include", b'"a.h"'))
            self.assertEqual(intake._includes(data), ("a.h",))

    def test_fast_scanner_preserves_trigraph_comment_and_unicode_edges(self):
        for text, expected in (
            ('// ??_7Class@@6B@ ???\n#include "ok.h"\n', ("ok.h",)),
            ('#include /*\n*/ "span.h"\n', ("span.h",)),
            ("int n = 1'000; /* note */\n#include \"sep.h\"\n", ("sep.h",)),
            ('int x; #include "not_directive.h"\n#include "yes.h"\n', ("yes.h",)),
            ('/* top */\n#include "A\\B.h"\n// include mentioned later\n', ("a/b.h",)),
            ('#includeé "no.h"\n#include "café.h"\n', ("café.h",)),
        ):
            with self.subTest(text=text):
                self.assertEqual(intake._includes(text.encode()), expected)
                self.assertEqual(intake._includes(text.encode()), intake._token_includes(text))
        self.assertEqual(intake._includes(b'\xef\xbb\xbf#include "bom.h"\r#include "cr.h"\r'), ("bom.h", "cr.h"))
        self.assertEqual(intake._includes(b'??=include "tri.h"\n'), ("tri.h",))
        self.assertEqual(intake._includes(b'#inc\\\rlude "cr_splice.h"\r'), ("cr_splice.h",))

    def test_incremental_closure_pair_matches_full_rewalk(self):
        old_files = {
            "include/A.h": "a1",
            "include/B.h": "b1",
            "src/keep.cpp": "keep",
            "src/drop.cpp": "drop",
            "src/edit_reader.cpp": "er_old",
            "src/computed_old.cpp": "comp_old",
            "src/computed_new.cpp": "comp_new_old",
        }
        new_files = {
            "include/A.h": "a2",
            "include/New.h": "n1",
            "src/keep.cpp": "keep",
            "src/add.cpp": "add",
            "src/edit_reader.cpp": "er_new",
            "src/computed_old.cpp": "comp_old_clean",
            "src/computed_new.cpp": "comp_new",
        }
        edges = {
            "a1": (), "a2": (), "b1": (), "n1": (),
            "keep": ("dir//./a.h",),
            "drop": ("../include/b.h",),
            "add": ("new.h",),
            "er_old": (),
            "er_new": ("a.h",),
            "comp_old": (None,),
            "comp_old_clean": (),
            "comp_new_old": (),
            "comp_new": (None,),
        }
        for changed in ({"include/A.h"}, {"include/B.h"}, {"include/New.h"}, {"include/A.h", "include/New.h"}, set()):
            with self.subTest(changed=changed):
                expected = (intake._closure(old_files, changed, edges.__getitem__)
                            | intake._closure(new_files, changed, edges.__getitem__))
                actual = intake._closure_pair(old_files, new_files, changed, edges.__getitem__)
                self.assertEqual(actual, expected)

    def test_plain_pair_populates_present_and_preserves_missing_inputs(self):
        files = {
            "include/X.h": "int x;\n",
            "src/a.cpp": '#include "X.h"\n',
            "src/b.cpp": '#include "X.h"\n',
            "expected/a.cpp.json": "{}\n",
        }
        with tempfile.TemporaryDirectory() as td:
            work, remote, base = make_repo(Path(td), files)
            head = commit_queue(work, remote, {"include/X.h": "int x();\n"})
            git = Git(remote)
            present = set()
            result = intake.affected_revisions(git, base, head, ["include/X.h"], present=present)
            self.assertEqual(result, {"src/a.cpp", "src/b.cpp"})
            self.assertEqual(present, {(rev, path) for rev in (base, head) for path in result})
            full_missing = intake.missing_inputs(git, base, head, sorted(result))
            with patch.object(git, "run", wraps=git.run) as run:
                fast_missing = intake.missing_inputs(git, base, head, sorted(result), present=present)
            self.assertEqual(fast_missing, full_missing)
            self.assertEqual(fast_missing, {(base, "expected/b.cpp.json")})
            self.assertEqual(run.call_count, 1)
            queried = run.call_args.kwargs["data"].decode("ascii").splitlines()
            self.assertEqual(queried, [f"{base}:expected/a.cpp.json", f"{base}:expected/b.cpp.json"])
            # External attributes force projection fallback and leave present empty.
            attrs = remote / "info/attributes"
            attrs.parent.mkdir(exist_ok=True)
            attrs.write_text("src/b.cpp export-ignore\n", encoding="ascii")
            fallback_present = set()
            self.assertEqual(intake.affected_revisions(git, base, head, ["include/X.h"], present=fallback_present),
                             {"src/a.cpp"})
            self.assertEqual(fallback_present, set())


if __name__ == "__main__":
    unittest.main()
