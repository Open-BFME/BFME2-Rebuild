"""Tests for trusted dependency-verified base COFF caching in wide.py."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

MC = Path(__file__).resolve().parents[1]
NT2 = Path(__file__).resolve().parents[2] / "managed-nt2"
sys.path.insert(0, str(MC))
sys.path.insert(1, str(NT2))

import base_cache  # noqa: E402
import compare  # noqa: E402
import managed_matrix  # noqa: E402
import recovery_broker  # noqa: E402
import wide  # noqa: E402
from compact_matrix import join_compact  # noqa: E402
from gitrepo import Git  # noqa: E402
from pool_protocol import encode  # noqa: E402
from wide_plan import identity  # noqa: E402


GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_AUTHOR_DATE": "1700000000 +0000",
    "GIT_COMMITTER_DATE": "1700000000 +0000",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
}


def make_coff(tag=b"\xc3"):
    raw_at = 20 + 40
    raw = bytes(tag)
    sym_at = raw_at + len(raw)
    hdr = struct.pack("<HHLLLHH", 0x014C, 1, 0, sym_at, 1, 0, 0)
    sec = struct.pack("<8sLLLLLLHHL", b".text\x00\x00\x00", 0, 0, len(raw), raw_at, 0, 0, 0, 0, 0x60000020)
    sym = struct.pack("<8sLhhBB", b"_f\x00\x00\x00\x00\x00\x00", 0, 1, 0x20, 2, 0)
    strs = struct.pack("<L", 4)
    return hdr + sec + raw + sym + strs


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        env=os.environ | GIT_ENV,
    ).stdout.strip()


class FakeWideJudge:
    ANNOT = __import__("re").compile(r"^// FUNCTION:\s*(0x[0-9a-fA-F]+)")

    def __init__(self):
        self.compile_tu = None

    def effective_source(self, _name, raw):
        return raw

    def ledger(self, _job):
        return {"ok": True}

    def judge_tu(self, job, tu, _ledger):
        obj = job / "obj" / (tu.replace("/", "_") + ".obj")
        tag = sha256(obj.read_bytes()).hexdigest()[:2]
        rva = "0x00401000" if tu.endswith("a.cpp") else "0x00402000"
        return {
            "rows": [{"rva": rva, "status": "MATCH", "credited": True, "proof": "proven", "pct": 100.0}],
            "expected": [],
            "rejected_extras": [],
            "owned_order_errors": [],
            "placeholder_virtuals": [],
            "verification_blockers": [],
            "gates": [],
            "object_verified": True,
            "tag": tag,
        }


class WideBaseCacheTests(unittest.TestCase):
    def _build_repo_and_plan(self, root, *, base_hdr=b"int foo() { return 1; }\n",
                             head_hdr=b"int foo() { return 2; }\n", image_sha="a" * 64):
        repo_dir = root / "repo"
        repo_dir.mkdir(parents=True, exist_ok=True)
        if not (repo_dir / ".git").exists():
            _git(repo_dir, "init", "-q", "-b", "main")
        tools_dir = root / "tools" / "vc"
        tools_dir.mkdir(parents=True, exist_ok=True)
        sealed_hdr = tools_dir / "stddef.h"
        sealed_hdr.write_bytes(b"typedef unsigned int size_t;\n")

        map_doc = {
            "objects": [
                {"object_id": "o1", "tu": "src/a.cpp"},
                {"object_id": "o2", "tu": "src/b.cpp"},
            ],
            "rows": [
                {"rva": "0x00401000", "role": "owned", "object": "o1", "name": "?a@@YAHXZ", "size": 8},
                {"rva": "0x00402000", "role": "owned", "object": "o2", "name": "?b@@YAHXZ", "size": 8},
            ],
        }
        files = {
            "config/map.json": json.dumps(map_doc).encode("utf-8"),
            "config/symbols.json": b"{}\n",
            "config/header_manifest.json": b"{}\n",
            "expected/a.cpp.json": b'{"rows":[{"rva":"0x00401000"}]}\n',
            "expected/b.cpp.json": b'{"rows":[{"rva":"0x00402000"}]}\n',
            "include/Foo.h": base_hdr,
            "include/OnlyA.h": b"int a();\n",
            "src/a.cpp": b'// FUNCTION: 0x00401000\n#include "Foo.h"\n#include "OnlyA.h"\nint a() { return foo(); }\n',
            "src/b.cpp": b'// FUNCTION: 0x00402000\n#include "Foo.h"\nint b() { return foo(); }\n',
        }
        for rel, data in files.items():
            target = repo_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        _git(repo_dir, "add", "-A")
        _git(repo_dir, "commit", "-q", "-m", "base")
        base_sha = _git(repo_dir, "rev-parse", "HEAD")

        (repo_dir / "include/Foo.h").write_bytes(head_hdr)
        (repo_dir / "src/a.cpp").write_bytes(
            b'// FUNCTION: 0x00401000\n#include "Foo.h"\n#include "OnlyA.h"\nint a() { return foo() + 1; }\n'
        )
        _git(repo_dir, "add", "-A")
        _git(repo_dir, "commit", "-q", "-m", "head")
        head_sha = _git(repo_dir, "rev-parse", "HEAD")
        head_tree = _git(repo_dir, "rev-parse", f"{head_sha}^{{tree}}")

        git = Git(repo_dir / ".git")
        tools = {"vc": str(tools_dir)}

        def make_cmds(rev):
            cmds = []
            for tu in ("src/a.cpp", "src/b.cpp"):
                src_bytes = git.run("cat-file", "blob", f"{rev}:{tu}").stdout
                cmds.append({
                    "tu": tu,
                    "source": sha256(src_bytes).hexdigest(),
                    "flags": ["/O2"],
                    "env": {},
                    "contract": "c" * 64,
                })
            return cmds

        commands = {"base": make_cmds(base_sha), "head": make_cmds(head_sha)}
        plan = {
            "version": 1,
            "repo": 1464323350,
            "number": 99,
            "base": base_sha,
            "head": head_sha,
            "tree": head_tree,
            "image_sha256": image_sha,
            "profile_sha256": "b" * 64,
            "checker": "1" * 64,
            "baseline_sha256": "2" * 64,
            "policy": "3" * 64,
            "changed_paths": ["include/Foo.h", "src/a.cpp"],
            "request_paths": ["src/a.cpp", "src/b.cpp"],
        }
        doc = managed_matrix.make(plan, commands, limit=1, max_tus_per_shard=32)
        self.assertEqual(doc["partition"]["compile_rows"], 2 * len(plan["request_paths"]))
        return git, head_sha, plan, doc, tools, sealed_hdr

    def _run_shard(self, root, git, tip, plan, doc, tools, sealed_hdr, out_dir, *, cache_dir):
        compiled = []
        judge = FakeWideJudge()

        def fake_native_commands(_git, _judge, rev, paths, _tools):
            side = "parent" if rev == plan["base"] else "candidate"
            return [doc["instructions"][side][p] for p in paths]

        def fake_measure_fast(mgit, mjudge, side, mplan, mtools, job, timing=None):
            rev = mplan["historical_base"] if side == "base" else mplan["historical_head"]
            (job / "obj").mkdir(parents=True, exist_ok=True)
            hdr_bytes = mgit.run("cat-file", "blob", f"{rev}:include/Foo.h").stdout
            hdr_path = job / "include/Foo.h"
            hdr_path.parent.mkdir(parents=True, exist_ok=True)
            hdr_path.write_bytes(hdr_bytes)
            sealed_sha = sha256(sealed_hdr.read_bytes()).hexdigest()
            results = {}
            for row in mplan["compile"][side]:
                tu = row["tu"]
                compiled.append((side, tu))
                src_bytes = mgit.run("cat-file", "blob", f"{rev}:{tu}").stdout
                tu_path = job / tu
                tu_path.parent.mkdir(parents=True, exist_ok=True)
                tu_path.write_bytes(src_bytes)
                obj_bytes = make_coff(sha256(src_bytes + hdr_bytes).digest()[:8])
                obj = job / "obj" / (tu.replace("/", "_") + ".obj")
                obj.write_bytes(obj_bytes)
                headers = {str(hdr_path): sha256(hdr_bytes).hexdigest(), str(sealed_hdr): sealed_sha}
                if tu == "src/a.cpp":
                    private = job / "include/OnlyA.h"
                    private.write_bytes(mgit.run("cat-file", "blob", f"{rev}:include/OnlyA.h").stdout)
                    headers[str(private)] = sha256(private.read_bytes()).hexdigest()
                obj.with_suffix(".obj.includes.json").write_text(json.dumps(sorted(headers)))
                obj.with_suffix(".obj.compile.json").write_text(json.dumps({
                    "source_sha256": row["source"],
                    "object_sha256": sha256(obj_bytes).hexdigest(),
                    "headers": headers,
                    "compiler_contract": row["contract"],
                }))
                results[tu] = mjudge.judge_tu(job, tu, {})
            if timing is not None:
                timing["compile"] = 0.01
                timing["compare"] = 0.01
            return results

        @contextmanager
        def fake_inputs(_plan):
            with tempfile.TemporaryDirectory(dir=root) as w:
                yield Path(w), git, tip, judge, tools

        env_patch = {"GITHUB_RUN_ID": "12345", "GITHUB_RUN_ATTEMPT": "1"}
        with mock.patch.dict(os.environ, env_patch, clear=False), \
             mock.patch.object(wide, "comparison_inputs", fake_inputs), \
             mock.patch.object(wide, "native_commands", fake_native_commands), \
             mock.patch.object(wide, "record_pairs", lambda *_a, **_k: None), \
             mock.patch.object(compare, "_measure_fast", fake_measure_fast), \
             mock.patch.object(compare.canary_measure, "compile_workers", return_value=1), \
             mock.patch.object(base_cache, "CONFIG", ("map.json", "symbols.json", "header_manifest.json")):
            wide.compile_assigned(plan, doc, identity(doc), 0, out_dir, label="0", cache_dir=cache_dir)
        return compiled, (out_dir / "shard.json").read_bytes()

    def test_weights_batch_positive_base_sizes_and_only_retry_missing_or_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            git, tip, plan, *_ = self._build_repo_and_plan(Path(tmp))
            paths = plan["request_paths"]
            repo = git.path.parent
            sizes = {tu: (repo / tu).stat().st_size for tu in paths}
            with mock.patch.object(git, "run", wraps=git.run) as run:
                self.assertEqual(wide.tu_weights(git, tip, plan["base"], paths), sizes)
                self.assertEqual(run.call_count, 1)

            (repo / "src/a.cpp").write_bytes(b"")
            (repo / "src/b.cpp").write_bytes(b"base")
            _git(repo, "add", "-A")
            tree = _git(repo, "write-tree")
            with mock.patch.object(git, "run", wraps=git.run) as run:
                self.assertEqual(wide.tu_weights(git, tree, tip, paths + ["src/missing.cpp"]),
                                 {"src/a.cpp": sizes["src/a.cpp"], "src/b.cpp": 4, "src/missing.cpp": 1})
                self.assertEqual(run.call_count, 2)
                self.assertEqual(run.call_args.kwargs["data"].decode().splitlines(),
                                 [f"{tip}:src/a.cpp", f"{tip}:src/missing.cpp"])

    def test_wide_cache_hit_skips_base_always_compiles_head_and_matches_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git, tip, plan, doc, tools, sealed_hdr = self._build_repo_and_plan(root)
            cache = root / "base-cache"

            # 1. Uncached reference run compiles both base and head.
            uncached_compiled, uncached_bytes = self._run_shard(
                root, git, tip, plan, doc, tools, sealed_hdr, root / "out-uncached", cache_dir=""
            )
            self.assertEqual(
                uncached_compiled,
                [("base", "src/a.cpp"), ("base", "src/b.cpp"), ("head", "src/a.cpp"), ("head", "src/b.cpp")],
            )

            # 2. Cold cache run compiles both sides and stores verified base entries.
            cold_compiled, cold_bytes = self._run_shard(
                root, git, tip, plan, doc, tools, sealed_hdr, root / "out-cold", cache_dir=cache
            )
            self.assertEqual(cold_compiled, uncached_compiled)
            self.assertEqual(cold_bytes, uncached_bytes)
            self.assertTrue((cache / ".updated").is_file())

            # 3. Warm cache run skips ALL base compiles, ALWAYS compiles head, and emits byte-identical receipt.
            with mock.patch.object(git, "run", wraps=git.run) as run, \
                 mock.patch.object(wide, "edited", side_effect=AssertionError("no partial listings")):
                warm_compiled, warm_bytes = self._run_shard(
                    root, git, tip, plan, doc, tools, sealed_hdr, root / "out-warm", cache_dir=cache
                )
            self.assertEqual([c.args for c in run.call_args_list if c.args[0] == "rev-parse"
                              or c.args[:2] == ("cat-file", "--batch-check")], [("cat-file", "--batch-check")])
            self.assertEqual(warm_compiled, [("head", "src/a.cpp"), ("head", "src/b.cpp")])
            self.assertEqual(warm_bytes, uncached_bytes)

            # 4. Complete logical receipt covers both sides (2 * paths) and validates through join_compact.
            receipt = json.loads(warm_bytes.decode("utf-8"))
            self.assertEqual(len(receipt["records"]), 4)
            self.assertEqual(sorted(r["side"] for r in receipt["records"]),
                             ["candidate", "candidate", "parent", "parent"])
            self.assertEqual(len({r["dependencies_sha256"] for r in receipt["records"]}), 4)
            tables, _details, _inline = join_compact(
                doc, [receipt], expected=identity(doc), run="12345", attempt="1"
            )
            self.assertEqual(sorted(tables["base"]), ["src/a.cpp", "src/b.cpp"])
            self.assertEqual(sorted(tables["head"]), ["src/a.cpp", "src/b.cpp"])

    def test_warm_cache_preserves_partial_listing_and_all_loss_counts(self):
        original = FakeWideJudge.judge_tu

        def regress(judge, job, tu, ledger):
            result = original(judge, job, tu, ledger)
            if job.name.startswith("head-"):
                result["object_verified"] = False
                if tu == "src/a.cpp":
                    result["rows"][0].update(status="PARTIAL", credited=False, proof="unproven", pct=75)
                    result["gates"] = ["annotation changed"]
                else:
                    (job / "obj/src_b.cpp.obj").unlink()
                    result.update(rows=[], error="compiler failed")
            return result

        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(FakeWideJudge, "judge_tu", regress), \
             mock.patch.object(wide, "edited", return_value=[{"owner": "src/a.cpp", "address": 0x401000}]) as edited, \
             mock.patch.object(wide, "difference", return_value={"first": 2}) as diff:
            root = Path(tmp)
            args = self._build_repo_and_plan(root)
            doc = args[3]
            _, reference = self._run_shard(root, *args, root / "uncached", cache_dir="")
            for name in ("cold", "warm"):
                compiled, receipt = self._run_shard(root, *args, root / name, cache_dir=root / "cache")
                self.assertEqual(receipt, reference)
            self.assertEqual(compiled, [("head", "src/a.cpp"), ("head", "src/b.cpp")])
            self.assertEqual(edited.call_count, 3)
            self.assertEqual([c.args[-1] for c in diff.call_args_list], [True] * 3)
            tables, details, _ = join_compact(doc, [json.loads(receipt)], expected=identity(doc),
                                              run="12345", attempt="1")
            self.assertEqual(details["src/a.cpp@0x00401000"]["first"], 2)
            counts, rules, _ = compare.reduction(compare.index(tables["base"]), compare.index(tables["head"]))
            self.assertEqual(counts, dict(gained=0, lost_credit=2, lost_proof=2, lost_verified=2,
                                          new_compiler_errors=1, new_source_gates=1))
            self.assertEqual(rules, {"regression", "reference-proof", "verified", "compile", "annotation"})

    def test_wide_cache_header_edit_stale_toolchain_and_corruption_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git, tip, plan, doc, tools, sealed_hdr = self._build_repo_and_plan(root)
            cache = root / "base-cache"

            # Warm the cache on base v1.
            self._run_shard(root, git, tip, plan, doc, tools, sealed_hdr, root / "out-1", cache_dir=cache)

            # 1. Corrupting a cached .json.gz entry fails closed and forces base recompile for that TU.
            entries = sorted(cache.rglob("*.json.gz"))
            self.assertEqual(len(entries), 2)
            entries[0].write_bytes(b"corrupt-entry")
            recompiled, _ = self._run_shard(
                root, git, tip, plan, doc, tools, sealed_hdr, root / "out-corrupt", cache_dir=cache
            )
            self.assertEqual(len([s for s, _ in recompiled if s == "base"]), 1)
            self.assertEqual(len([s for s, _ in recompiled if s == "head"]), 2)

            # 2. Stale toolchain / image SHA invalidates all base entries and recompiles base normally.
            git2, tip2, plan2, doc2, tools2, sealed2 = self._build_repo_and_plan(
                root / "stale", image_sha="9" * 64
            )
            stale_compiled, _ = self._run_shard(
                root / "stale", git2, tip2, plan2, doc2, tools2, sealed2,
                root / "out-stale", cache_dir=cache,
            )
            self.assertEqual(len([s for s, _ in stale_compiled if s == "base"]), 2)
            self.assertEqual(len([s for s, _ in stale_compiled if s == "head"]), 2)

            # 3. Editing a base header (with unchanged TU sources) forces base recompile for all includers.
            git3, tip3, plan3, doc3, tools3, sealed3 = self._build_repo_and_plan(
                root / "hdr-change", base_hdr=b"int foo() { return 42; }\n"
            )
            hdr_compiled, _ = self._run_shard(
                root / "hdr-change", git3, tip3, plan3, doc3, tools3, sealed3,
                root / "out-hdr", cache_dir=cache,
            )
            self.assertEqual(
                hdr_compiled,
                [("base", "src/a.cpp"), ("base", "src/b.cpp"), ("head", "src/a.cpp"), ("head", "src/b.cpp")],
            )

    def test_wide_unusable_cache_dir_fails_closed_to_normal_base_compile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git, tip, plan, doc, tools, sealed_hdr = self._build_repo_and_plan(root)
            blocker = root / "not-a-dir"
            blocker.write_text("file", encoding="utf-8")

            uncached_compiled, uncached_bytes = self._run_shard(
                root, git, tip, plan, doc, tools, sealed_hdr, root / "out-ref", cache_dir=""
            )
            fallback_compiled, fallback_bytes = self._run_shard(
                root, git, tip, plan, doc, tools, sealed_hdr, root / "out-badcache", cache_dir=blocker
            )
            self.assertEqual(fallback_compiled, uncached_compiled)
            self.assertEqual(fallback_bytes, uncached_bytes)

    def test_finish_base_cache_restores_judge_compile_tu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools_dir = root / "tools" / "vc"
            tools_dir.mkdir(parents=True)
            job = root / "job"
            (job / "src").mkdir(parents=True)
            (job / "obj").mkdir(parents=True)
            tu_bytes = b"int f() { return 1; }\n"
            tu_sha = sha256(tu_bytes).hexdigest()
            (job / "src/a.cpp").write_bytes(tu_bytes)
            obj_bytes = make_coff(b"body")
            obj = job / "obj/src_a.cpp.obj"
            obj.write_bytes(obj_bytes)
            obj.with_suffix(".obj.compile.json").write_text(json.dumps({
                "source_sha256": tu_sha,
                "object_sha256": sha256(obj_bytes).hexdigest(),
                "headers": {},
                "compiler_contract": "c" * 64,
            }))
            row = {"tu": "src/a.cpp", "source": tu_sha, "contract": "c" * 64}
            plan = {"profile_sha256": "p" * 64, "image_sha256": "i" * 64, "historical_base": "b" * 40,
                    "request_paths": ["src/a.cpp"], "compile": {"base": [row]}}
            sources = {"src/a.cpp": encode(tu_bytes)}
            hashes = {"src/a.cpp": tu_sha}
            tools = {"vc": str(tools_dir)}
            cache = root / "cache"
            self.assertTrue(base_cache.store(cache, row, plan, job, tools, hashes))
            hit = base_cache.verify_hit(cache, row, plan, sources, hashes, tools)
            self.assertIsNotNone(hit)

            sentinel = object()
            class SentinelJudge:
                compile_tu = sentinel
                def effective_source(self, _n, raw): return raw
                def ledger(self, _j): return {}
                def judge_tu(self, _j, _tu, _l): return {"rows": [], "gates": [], "object_verified": True}

            judge = SentinelJudge()
            with mock.patch.object(base_cache, "CONFIG", ()), \
                 mock.patch.object(base_cache, "data_entry"):
                base_cache.finish_base_cache(
                    None, judge, plan, tools, root / "job2", cache, sources, hashes,
                    {"src/a.cpp": hit}, [], {},
                )
            self.assertIs(judge.compile_tu, sentinel)

    def test_recovery_broker_forwards_base_cache_without_tokens(self):
        captured = {}

        class FakeProc:
            def __enter__(self): return self
            def __exit__(self, *_a): return False
            def wait(self, timeout=None): return 0
            def poll(self): return 0

        def fake_popen(argv, env=None, **_kw):
            captured["argv"] = argv
            captured["env"] = dict(env or {})
            return FakeProc()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lease_path = root / "lease.json"
            lease = {"primary_cutoff": 1000, "reserve_cutoff": 2000, "reserve": {"0-0": 0}}
            lease_path.write_text(json.dumps(lease), encoding="utf-8")
            out_dir = root / "out"
            out_dir.mkdir()
            fake_api = mock.Mock()
            fake_api.reserve_should_stop.return_value = False
            env = {
                "PATH": "/usr/bin:/bin",
                "HOME": str(root),
                "LANG": "C",
                "LC_ALL": "C",
                "TMPDIR": str(root),
                "GITHUB_SHA": "a" * 40,
                "GITHUB_RUN_ID": "10",
                "GITHUB_RUN_ATTEMPT": "1",
                "BFME_BASE_CACHE": str(root / "cache"),
                "BFME_PR_RUNNER": "self-hosted",
                "BFME_RECOVERY_READ_TOKEN": "secret-token",
                "GITHUB_TOKEN": "secret-gh-token",
            }
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch.object(recovery_broker, "recovery_inputs", return_value=({}, fake_api, 900, 1000)), \
                 mock.patch.object(recovery_broker, "checked_lease", return_value=({}, {})), \
                 mock.patch.object(recovery_broker, "time", return_value=1100.0), \
                 mock.patch.object(recovery_broker.subprocess, "Popen", side_effect=fake_popen):
                recovery_broker.supervised_reserve(
                    str(root / "dec"), str(root / "src"), str(root / "mat"), "1" * 64,
                    str(lease_path), "2" * 64, "0", str(out_dir), "900", "1000",
                )
            self.assertEqual(captured["env"]["BFME_BASE_CACHE"], str(root / "cache"))
            self.assertEqual(captured["env"]["BFME_PR_RUNNER"], "self-hosted")
            self.assertNotIn("BFME_RECOVERY_READ_TOKEN", captured["env"])
            self.assertNotIn("GITHUB_TOKEN", captured["env"])


if __name__ == "__main__":
    unittest.main()
