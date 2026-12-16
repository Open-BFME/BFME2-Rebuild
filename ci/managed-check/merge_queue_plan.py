"""Plan sharded Boat comparisons for a GitHub Native Merge Queue group."""
import json
import os
from pathlib import Path
import re
import shutil
from subprocess import TimeoutExpired
import sys
import tempfile

from common import HEX40, PIN, REPO, REPO_ID, digest, drift_rollout, encoded, policy, read, write
from compact_extras import run_binding, write_witnesses
from gitrepo import Git, GitFailure, Refusal, safe_path
from intake import MAX_AFFECTED, affected_revisions, blob, expected_path, missing_inputs, missing_paths, tu
from pool_protocol import compiler_source_problem, encode

QUEUE_REF = re.compile(r"^refs/heads/gh-readonly-queue/main/[A-Za-z0-9._-]+$")
MAX_CHANGED = 60
MAX_FILE_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 8 * 1024 * 1024
MAX_AFFECTED_TUS = MAX_AFFECTED
SHARD_SIZE = 8
MAX_PARALLEL = 16  # merge-queue-boat.yml


def _allowed_path(path):
    if not safe_path(path):
        return False
    if path.casefold().startswith("src/code/tools/"):
        return False
    return path.startswith("src/") or path.startswith("include/")


def shard_chunks(git, base, paths, raw_target):
    """Keep the configured shard counts and sizes, spreading heavy TUs when useful."""
    raw = (raw_target or "").strip()
    target = int(raw) if raw.isdecimal() else 0
    if not 1 <= target <= SHARD_SIZE:
        return [paths[i:i + SHARD_SIZE] for i in range(0, len(paths), SHARD_SIZE)]

    n = len(paths)
    desired = (n + target - 1) // target
    required = (n + SHARD_SIZE - 1) // SHARD_SIZE
    count = min(desired, max(MAX_PARALLEL, required))
    if count <= 1 or count == n:
        return [paths] if count == 1 else [[path] for path in paths]
    size, extra = divmod(n, count)
    chunks = []
    start = 0
    for idx in range(count):
        end = start + size + (idx < extra)
        chunks.append(paths[start:end])
        start = end

    # One metadata query on protected main. Missing hints keep the previous
    # split. The admission checks for both revisions have already run.
    from base_cache import blob_info
    try:
        info = blob_info(git, base, paths)
    except (GitFailure, OSError, TimeoutExpired):
        return chunks
    if len(info) != n:
        return chunks
    weights = {path: max(1, info[path][1]) for path in paths}
    peak = max(sum(weights[path] for path in chunk) for chunk in chunks)
    loads = [0] * count
    balanced = [[] for _ in chunks]
    for path in sorted(paths, key=lambda p: (-weights[p], p)):
        available = (i for i in range(count) if len(balanced[i]) < len(chunks[i]))
        index = min(available, key=lambda i: (loads[i], len(chunks[i]), i))
        balanced[index].append(path)
        loads[index] += weights[path]
    if max(loads) >= peak:
        return chunks
    print(f"Merge group: {n} pairs on {count} shards, peak base source bytes {peak} -> {max(loads)}.")
    return [sorted(chunk) for chunk in balanced]


def _write_outputs(env, shards, has_shards):
    out_path = env.get("GITHUB_OUTPUT")
    if not out_path:
        return
    with Path(out_path).open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(f"shards={json.dumps(shards, separators=(',', ':'))}\n")
        stream.write(f"has_shards={'yes' if has_shards else 'no'}\n")


def _refuse(out_dir, env, base, head, tree, reason, *, total_tus=0, stamp=None):
    manifest = {
        "status": "refused",
        "reason": reason,
        "shards": [],
        "base": base,
        "head": head,
        "tree": tree,
        "total_tus": total_tus,
    } | (stamp or {})
    write(out_dir / "manifest.json", manifest)
    _write_outputs(env, [], False)
    return manifest


def parse_event(env):
    if env.get("GITHUB_EVENT_NAME") != "merge_group":
        raise ValueError("Expected GITHUB_EVENT_NAME=merge_group.")
    payload = read(env["GITHUB_EVENT_PATH"], 2 * 1024**2)
    group = payload.get("merge_group")
    if not isinstance(group, dict):
        raise ValueError("Missing merge_group object in event payload.")
    base_sha = group.get("base_sha", "")
    head_sha = group.get("head_sha", "")
    head_ref = group.get("head_ref", "")
    if not HEX40.fullmatch(base_sha) or not HEX40.fullmatch(head_sha):
        raise ValueError("Expected 40-hex base_sha and head_sha.")
    if (not isinstance(head_ref, str) or not QUEUE_REF.fullmatch(head_ref)
            or ".." in head_ref or head_ref.endswith((".", ".lock"))):
        raise ValueError("Unexpected merge_group head_ref.")
    base_ref = group.get("base_ref")
    if base_ref is not None and base_ref != "refs/heads/main":
        raise ValueError("Unexpected merge_group base_ref.")
    main_sha = env.get("BFME_MQ_MAIN_SHA", "")
    if main_sha:
        if not HEX40.fullmatch(main_sha):
            raise ValueError("Expected 40-hex BFME_MQ_MAIN_SHA.")
        base_sha = main_sha
    return base_sha, head_sha, head_ref


def _prepare_git(work_dir, repo_dir, base_sha, head_sha, head_ref, remote):
    git = Git(work_dir / "mq.git", initialize=True)
    repo_path = Path(repo_dir)
    git_dir = repo_path / ".git" if (repo_path / ".git").is_dir() else repo_path
    objects_dir = (git_dir / "objects").resolve(strict=True)
    (git.path / "objects/info/alternates").write_text(objects_dir.as_posix() + "\n", encoding="utf-8")
    shallow = git_dir / "shallow"
    if shallow.is_file():
        shutil.copyfile(shallow, git.path / "shallow")
    git.run("update-ref", "refs/ci/base", base_sha)
    if remote is not None:
        fetch_args = ["fetch", "-q", "--no-tags", "--no-write-fetch-head"]
        if str(remote).startswith(("http://", "https://")):
            fetch_args.append("--depth=128")
        fetch_args.extend(["--", str(remote), f"+{head_ref}:refs/ci/mq-head"])
        git.run(*fetch_args, timeout=120)
        fetched = git.rev("refs/ci/mq-head")
        if fetched != head_sha:
            raise GitFailure(f"Fetched {head_ref} resolved to {fetched}, expected {head_sha}.")
    return git


def plan_merge_group(out_dir, *, env=None, repo_dir=None, remote=None):
    env = os.environ if env is None else env
    out_dir = Path(out_dir)
    out_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Every manifest names this exact run attempt and the repository rollout; a missing value is a hard error.
    rollout = drift_rollout(env)
    stamp = {"run": run_binding(env)} | rollout

    def refuse(base, head, tree, reason, *, total_tus=0):
        return _refuse(out_dir, env, base, head, tree, reason, total_tus=total_tus, stamp=stamp)

    base_sha, head_sha, head_ref = parse_event(env)
    repo_root = Path.cwd() if repo_dir is None else Path(repo_dir)
    fetch_remote = f"https://github.com/{REPO}.git" if remote is None else remote

    with tempfile.TemporaryDirectory(prefix="bfme-mq-plan-") as tmp:
        git = _prepare_git(Path(tmp), repo_root, base_sha, head_sha, head_ref, fetch_remote)
        ancestry = git.run("merge-base", "--is-ancestor", base_sha, head_sha, check=False)
        if ancestry.returncode != 0:
            return refuse(base_sha, head_sha, "", "base_sha is not an ancestor of head_sha")
        head_tree = git.value("rev-parse", f"{head_sha}^{{tree}}")

        try:
            changes = git.changes(base_sha, head_sha, validate=False)
        except Refusal as exc:
            return refuse(base_sha, head_sha, head_tree, str(exc))

        if not changes:
            return refuse(base_sha, head_sha, head_tree, "Merge group contains no changed files")
        if len(changes) > MAX_CHANGED:
            return refuse(base_sha, head_sha, head_tree,
                           f"Merge group exceeds {MAX_CHANGED} changed files ({len(changes)})")

        changes_payload = []
        total_bytes = 0
        missing = missing_paths(git, ((base_sha, expected_path(c.path)) for c in changes
                                      if _allowed_path(c.path) and tu(c.path)))
        for change in changes:
            path, mode, oid = change.path, change.mode, change.oid
            if not _allowed_path(path):
                return refuse(base_sha, head_sha, head_tree, f"Disallowed path: {path}")
            if mode not in {"000000", "100644"}:
                return refuse(base_sha, head_sha, head_tree, f"Unsupported file mode for {path}: {mode}")
            if tu(path):
                expected = expected_path(path)
                if (base_sha, expected) in missing:
                    return refuse(base_sha, head_sha, head_tree, f"Missing expected ledger {expected}")
                if mode == "000000":
                    return refuse(base_sha, head_sha, head_tree, f"Affected TU missing on head: {path}")
            data = None
            if mode != "000000":
                data = blob(git, head_sha, path)
                if len(data) > MAX_FILE_BYTES:
                    return refuse(base_sha, head_sha, head_tree, f"File exceeds 1 MiB: {path}")
                total_bytes += len(data)
                if total_bytes > MAX_TOTAL_BYTES:
                    return refuse(base_sha, head_sha, head_tree, "Combined changed source exceeds 8 MiB")
                if b"\0" in data:
                    return refuse(base_sha, head_sha, head_tree, f"Binary or NUL byte in {path}")
                try:
                    data.decode("utf-8")
                except UnicodeDecodeError:
                    return refuse(base_sha, head_sha, head_tree, f"Non-UTF-8 source file: {path}")
                issue = compiler_source_problem(data)
                if issue:
                    rule, line = issue
                    return refuse(base_sha, head_sha, head_tree,
                                   f"Compiler source policy refused {path}:{line} ({rule})")
            changes_payload.append({
                "path": path,
                "mode": mode,
                "oid": oid,
                "blob": encode(data) if data is not None else None,
            })

        try:
            git.case_check(head_tree, changes)
        except Refusal as exc:
            return refuse(base_sha, head_sha, head_tree, str(exc))

        if git.tree_with(base_sha, changes) != head_tree:
            return refuse(base_sha, head_sha, head_tree,
                           "Reconstructed source tree does not match merge group tree")

        changed_paths = sorted(row["path"] for row in changes_payload)
        present = set()
        affected_tus = sorted(affected_revisions(git, base_sha, head_sha, changed_paths, present=present))

        if not affected_tus:
            manifest = {
                "status": "noop",
                "shards": [],
                "base": base_sha,
                "head": head_sha,
                "tree": head_tree,
                "total_tus": 0,
                "changed_count": len(changed_paths),
            } | stamp
            write(out_dir / "manifest.json", manifest)
            _write_outputs(env, [], False)
            return manifest

        if len(affected_tus) > MAX_AFFECTED_TUS:
            return refuse(
                base_sha, head_sha, head_tree,
                f"Too many affected translation units in one merge group (>{MAX_AFFECTED_TUS})",
                total_tus=len(affected_tus),
            )

        missing = missing_inputs(git, base_sha, head_sha, affected_tus, present=present)
        for path in affected_tus:
            expected = expected_path(path)
            for rev, name, label in (
                (base_sha, expected, f"Missing expected ledger {expected}"),
                (base_sha, path, f"Affected TU missing on base: {path}"),
                (head_sha, path, f"Affected TU missing on head: {path}"),
            ):
                if (rev, name) in missing:
                    return refuse(base_sha, head_sha, head_tree, label, total_tus=len(affected_tus))

        from provider_state import for_plan, pre_resolve_witnesses
        providers = for_plan(git, base_sha, affected_tus, changed_paths)
        # Saved providers, expanded once against the pinned ledger, go to one artifact beside the manifest (an
        # empty set is written too). Every shard plan and the manifest bind it before their hashes.
        witnesses = write_witnesses(out_dir, base_sha,
                                    pre_resolve_witnesses(git, base_sha, providers.get("select_any")))
        cur_policy = policy()
        chunks = shard_chunks(git, base_sha, affected_tus, env.get("BFME_MQ_SHARD_SIZE"))
        shard_ids = list(range(len(chunks)))
        shard_plans = {}
        for idx, shard_tus in enumerate(chunks):
            shard_dir = out_dir / f"shard-{idx}"
            shard_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            plan = {
                "version": 1,
                "repo": REPO_ID,
                "number": 1,
                "base": base_sha,
                "head": head_sha,
                "tree": head_tree,
                **PIN,
                "policy": cur_policy,
                "changed_paths": changed_paths,
                "request_paths": shard_tus,
                "select_any_witnesses": witnesses,
                # A shard is never the complete group: compare.py skips chunk-local resolution and the report
                # resolves select-any extras over every shard's receipt.
                "sharded": True,
                **rollout,
                "changes": changes_payload,
            }
            # Hash the canonical bytes without rereading the full source delta
            # for every shard. The comparator verifies the downloaded bytes.
            payload = encoded(plan)
            (shard_dir / "plan.json").write_bytes(payload)
            plan_hash = digest(payload)
            shard_plans[str(idx)] = plan_hash
            decision = {
                "version": 1,
                "repo": REPO_ID,
                "number": 1,
                "base": base_sha,
                "head": head_sha,
                "tree": head_tree,
                "kind": "compile",
                "plan": plan_hash,
                **rollout,
            }
            write(shard_dir / "decision.json", decision)

        manifest = {
            "status": "planned",
            "shards": shard_ids,
            "base": base_sha,
            "head": head_sha,
            "tree": head_tree,
            "total_tus": len(affected_tus),
            "changed_count": len(changed_paths),
            "shard_plans": shard_plans,
            "select_any_witnesses": witnesses,
        } | stamp
        write(out_dir / "manifest.json", manifest)
        _write_outputs(env, shard_ids, True)
        return manifest


def main(out_dir):
    os.umask(0o077)
    plan_merge_group(out_dir)


if __name__ == "__main__":
    main(sys.argv[1])
