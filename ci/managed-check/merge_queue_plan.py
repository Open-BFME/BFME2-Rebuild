"""Plan sharded Boat comparisons for a GitHub Native Merge Queue group.

Credential-free (merge-queue-boat.yml runs it under `env -i` with no token). The constituent attestation from
merge_queue_attest.py names candidate pull requests; a first-parent commit belongs to one only by exact 3-way tree
reproduction against its anonymously fetched head. The three drift-policy unit sets every shard plan and the
manifest bind come from those attributions.
"""
from collections import Counter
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
from fork_admission import TRUSTED_ROLES
from gitrepo import Git, GitFailure, Refusal, safe_path
from intake import (MAX_AFFECTED, SessionIncludes, affected_revisions, blob, expected_path, missing_inputs,
                    missing_paths, tu)
from merge_queue_attest import ATTESTATION_ENV, MAX_GROUP_COMMITS, MAX_NOTES, check_attestation, load_attestation
from pool_protocol import compiler_source_problem, encode

QUEUE_REF = re.compile(r"^refs/heads/gh-readonly-queue/main/[A-Za-z0-9._-]+$")
MAX_CHANGED = 60
MAX_FILE_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 8 * 1024 * 1024
MAX_AFFECTED_TUS = MAX_AFFECTED
SHARD_SIZE = 8
MAX_PARALLEL = 16  # merge-queue-boat.yml
FETCH_DEPTH = 128
DEEPEN_STEPS = (256, 256, 512)
URL_REMOTES = ("http://", "https://", "file://")
GROUP_POLICY = {"drift_policy": "merge-group", "cleanup_class": "merge-group"}
POLICY_UNIT_KEYS = ("identity_strict_tus", "trusted_attested_tus", "class_b_tus")
SPECIAL_CLASSES = ("class-A", "class-B", "class-C", "attested-drift")
IDENTITY_POLICIES = ("class-A", "class-C")


class GroupRefusal(Exception):
    """The merge group cannot be attested under the current object-drift rollout."""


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
    # One LF-terminated line on every platform (Git reads a CR as part of the path).
    (git.path / "objects/info/alternates").write_text(objects_dir.as_posix() + "\n", encoding="utf-8",
                                                      newline="\n")
    shallow = git_dir / "shallow"
    if shallow.is_file():
        shutil.copyfile(shallow, git.path / "shallow")
    git.run("update-ref", "refs/ci/base", base_sha)
    if remote is not None:
        fetch_args = ["fetch", "-q", "--no-tags", "--no-write-fetch-head"]
        if str(remote).startswith(URL_REMOTES):
            fetch_args.append(f"--depth={FETCH_DEPTH}")
        fetch_args.extend(["--", str(remote), f"+{head_ref}:refs/ci/mq-head"])
        git.run(*fetch_args, timeout=120)
        fetched = git.rev("refs/ci/mq-head")
        if fetched != head_sha:
            raise GitFailure(f"Fetched {head_ref} resolved to {fetched}, expected {head_sha}.")
    return git


# ------------------------------------------------------------------------------------ constituent attribution
def group_attestation(env, attestation, *, base, head, rollout):
    """The validated constituent attestation: the ATTESTATION argument, else the BFME_MQ_ATTESTATION file. A missing,
    empty, unreadable or malformed attestation is refused, never read as an empty group."""
    if attestation is not None:
        return check_attestation(attestation, base=base, head=head, rollout=rollout)
    path = env.get(ATTESTATION_ENV, "")
    if not path:
        raise ValueError("The merge queue plan has no constituent attestation (BFME_MQ_ATTESTATION).")
    return load_attestation(path, base=base, head=head, rollout=rollout)


MERGE_TREE_GIT = (2, 40)


def require_merge_tree(git):
    """3-way attribution needs `git merge-tree --write-tree --merge-base` (Git 2.40 or later)."""
    found = re.match(r"git version (\d+)\.(\d+)", git.value("version"))
    if not found or (int(found.group(1)), int(found.group(2))) < MERGE_TREE_GIT:
        raise GroupRefusal("Merge-group attribution requires Git 2.40 or later (git merge-tree --merge-base).")


def first_parents(git, base, head):
    commits = git.value("rev-list", "--reverse", "--first-parent", f"{base}..{head}").split()
    if not commits or len(commits) > MAX_GROUP_COMMITS:
        raise GroupRefusal(f"The merge group has {len(commits)} first-parent commits (1 to {MAX_GROUP_COMMITS}).")
    return commits


class Deepener:
    """Deepen a shallow job repository step by step (git fetch --deepen, finally --unshallow) so a merge base beyond
    the --depth=128 boundary connects. Each call spends at most one step; False once nothing is left. Any expected ref
    whose tip moved during deepening raises GroupRefusal."""

    def __init__(self, git, remote, refspecs, expected_refs=None):
        self.git, self.remote, self.refspecs = git, remote, list(refspecs)
        self.expected_refs = dict(expected_refs or {})
        self.steps = [f"--deepen={step}" for step in DEEPEN_STEPS] + ["--unshallow"]

    def __call__(self):
        if self.remote is None or self.git.value("rev-parse", "--is-shallow-repository") != "true":
            return False
        while self.steps:
            step = self.steps.pop(0)
            done = self.git.run("fetch", "-q", "--no-tags", "--no-write-fetch-head", step, "--", str(self.remote),
                                *self.refspecs, check=False, timeout=600)
            if done.returncode == 0:
                for ref, expected in self.expected_refs.items():
                    actual = self.git.rev(ref)
                    if actual != expected:
                        raise GroupRefusal(f"Ref {ref} moved while deepening shallow history ({actual[:12]}, expected "
                                           f"{expected[:12]}).")
                return True
        return False


def merge_bases(git, left, right, deepen=None):
    """Every merge base of LEFT and RIGHT, deepening a shallow history when none connects."""
    while True:
        done = git.run("merge-base", "--all", left, right, check=False)
        if done.returncode == 0:
            return done.stdout.decode("ascii").split()
        if done.returncode != 1:
            raise GitFailure("git merge-base failed")
        if deepen is None or not deepen():
            return []


def reproduces(git, parent, pr_head, tree, deepen=None):
    """True when the 3-way merge of PR_HEAD into PARENT over their one unique merge base writes exactly TREE."""
    try:
        bases = merge_bases(git, parent, pr_head, deepen)
    except GitFailure:
        return False
    if len(bases) != 1:
        return False
    merged = git.run("merge-tree", "--write-tree", "--no-messages", "--merge-base", bases[0], parent, pr_head,
                     check=False)
    if merged.returncode != 0:
        return False
    lines = merged.stdout.decode("ascii").splitlines()
    return bool(lines) and lines[0] == tree


def fetch_heads(git, remote, constituents):
    """{number: head} of each constituent fetched anonymously as refs/pull/<n>/head; a fetched head that differs from
    its attested head refuses the group. A constituent whose head cannot be fetched is left out."""
    heads, depth = {}, [f"--depth={FETCH_DEPTH}"] if str(remote).startswith(URL_REMOTES) else []
    for item in constituents:
        number, ref = item["pr"], f"refs/ci/pr/{item['pr']}"
        done = git.run("fetch", "-q", "--no-tags", "--no-write-fetch-head", *depth, "--", str(remote),
                       f"+refs/pull/{number}/head:{ref}", check=False, timeout=120)
        if done.returncode:
            print(f"Pull request #{number}: its head could not be fetched; it is not attributed.")
            continue
        fetched = git.rev(ref)
        if fetched != item["head"]:
            raise GroupRefusal(f"Pull request #{number} head moved after attestation ({fetched[:12]}, attested "
                               f"{item['head'][:12]}).")
        heads[number] = fetched
    return heads


def attribute(git, commits, heads, deepen=None):
    """{commit: number}: commit c is pull request n's only when the 3-way merge of n's head into c's first parent
    reproduces c's tree exactly, and only one-to-one (no other head reproduces c, and n reproduces no other commit)."""
    matches = {}
    for commit in commits:
        parent = git.value("rev-parse", "--verify", f"{commit}^1")
        tree = git.value("rev-parse", f"{commit}^{{tree}}")
        matches[commit] = [number for number, pr_head in sorted(heads.items())
                           if reproduces(git, parent, pr_head, tree, deepen)]
    uses = Counter(number for found in matches.values() for number in found)
    return {commit: found[0] for commit, found in matches.items() if len(found) == 1 and uses[found[0]] == 1}


def commit_units(git, base, head, commit, session):
    """The translation units one first-parent commit's own paths affect on the protected base or the composed head."""
    parent = git.value("rev-parse", "--verify", f"{commit}^1")
    raw = git.run("diff", "--name-only", "-z", "--no-renames", parent, commit, "--").stdout
    paths = [name.decode("utf-8", "surrogateescape") for name in raw.split(b"\0") if name]
    return set(affected_revisions(git, base, head, paths, include_cache=session))


# ------------------------------------------------------------------------------------- constituent policy facts
def special(item):
    """A constituent that claims a cleanup class, live or in its receipt."""
    receipt = item["receipt"] or {}
    return (item["cleanup_class"] in SPECIAL_CLASSES
            or receipt.get("drift_policy") in (*IDENTITY_POLICIES, "attested")
            or receipt.get("cleanup_class") in SPECIAL_CLASSES)


def receipt_verified(item, rollout):
    """Its newest protected Boat status succeeded on this exact head under the current generation (and enforce mode
    when the merge queue enforces), for the live `Cleanup:` class."""
    receipt, status = item["receipt"], item["status"]
    mode_ok = rollout["object_drift_mode"] != "enforce" or (receipt and receipt["object_drift_mode"] == "enforce")
    return (status is not None and status["state"] == "success" and receipt is not None
            and receipt["pr"] == item["pr"] and receipt["head"] == item["head"]
            and receipt["object_drift_generation"] == rollout["object_drift_generation"]
            and mode_ok and receipt["cleanup_class"] == item["cleanup_class"])


def identity_receipt(item, rollout):
    """A verified enforce-mode Class A or Class C receipt that proves whole-object identity for the exact head."""
    receipt = item["receipt"]
    return (receipt_verified(item, rollout) and receipt["object_drift_mode"] == "enforce"
            and receipt["drift_policy"] in IDENTITY_POLICIES and receipt["all_objects_identical"] is True)


def attested(item, rollout):
    """An owner-approved attested-drift trusted batch, verified live and by its receipt."""
    receipt = item["receipt"]
    return (item["cleanup_class"] == "attested-drift" and item["trusted_batch"]
            and item["author_association"] in TRUSTED_ROLES and item["boat_ok_label"]
            and receipt_verified(item, rollout) and receipt["drift_policy"] == "attested")


def identity_claim(item):
    return item["cleanup_class"] in IDENTITY_POLICIES or (item["receipt"] or {}).get("drift_policy") in IDENTITY_POLICIES


def class_b_claim(item):
    return item["cleanup_class"] == "class-B" or (item["receipt"] or {}).get("cleanup_class") == "class-B"


def proof_row(item, commit):
    receipt, status = item["receipt"], item["status"] or {}
    return {"pr": item["pr"], "head": item["head"], "commit": commit, "status_id": status.get("id"),
            "status_state": status.get("state"), "receipt_sha256": item["receipt_sha256"],
            "cleanup_class": item["cleanup_class"], "drift_policy": receipt["drift_policy"] if receipt else None,
            "all_objects_identical": receipt["all_objects_identical"] if receipt else None,
            "trusted_batch": item["trusted_batch"], "boat_ok_label": item["boat_ok_label"],
            "author_association": item["author_association"]}


def group_policy(git, base, head, head_ref, document, remote, rollout):
    """The merge group's three drift-policy unit sets and the bounded attestation proof.

    Every first-parent commit not attributed to a verified constituent counts against the identity and attested sets.
    identity_strict_tus = union(A/C units) - union(non-A/C units); a shared A/C unit leaves the strict set only with a
    verified enforce-mode identity receipt, else the group is refused under enforce. trusted_attested_tus =
    union(verified attested units) - union(non-attested units) - identity_strict_tus. class_b_tus = union(Class B
    units), never reduced for a shared unit. A cleanup claim that is not reproduced, not current or not verified
    refuses the group under enforce; under report it is only noted. A group without any claim stays ordinary."""
    constituents = document["constituents"]
    commits = first_parents(git, base, head)
    claims = [item for item in constituents if special(item)]
    if constituents:
        require_merge_tree(git)
    heads = fetch_heads(git, remote, constituents)
    refspecs = [f"+{head_ref}:refs/ci/mq-head"] + [f"+refs/pull/{n}/head:refs/ci/pr/{n}" for n in sorted(heads)]
    expected_refs = {"refs/ci/mq-head": head} | {f"refs/ci/pr/{n}": sha for n, sha in heads.items()}
    # Deepener is lazy: it costs zero fetches when merge-base connects within --depth=128, and ensures older
    # constituents (ordinary or special) still attribute cleanly so report-time live rechecks cover them.
    by_commit = attribute(git, commits, heads, Deepener(git, remote, refspecs, expected_refs))
    items = {item["pr"]: item for item in constituents}
    by_number = {number: commit for commit, number in by_commit.items()}
    problems = list(document.get("metadata_errors") or ())
    for item in claims:
        claim = item["cleanup_class"] if item["cleanup_class"] != "none" else (item["receipt"] or {}).get(
            "cleanup_class", "none")
        if item["pr"] not in by_number:
            reason = "is not reproduced by exactly one merge-group commit"
        elif not receipt_verified(item, rollout):
            reason = "has no verified policy receipt for its exact head, class and current generation"
        elif item["cleanup_class"] == "attested-drift" and not attested(item, rollout):
            reason = "is not the owner's approved attested-drift trusted batch"
        else:
            continue
        problems.append(f"#{item['pr']} (Cleanup: {claim}) {reason}")
    scopes = {"identity_strict_tus": [], "trusted_attested_tus": [], "class_b_tus": []}
    if claims:
        session = SessionIncludes()
        units = {commit: commit_units(git, base, head, commit, session) for commit in commits}

        def union(selected):
            return set().union(*(units[commit] for commit in selected))

        identity_commits = {c for c, n in by_commit.items() if identity_claim(items[n])}
        attested_commits = {c for c, n in by_commit.items() if attested(items[n], rollout)}
        class_b_commits = {c for c, n in by_commit.items() if class_b_claim(items[n])}
        others = union(set(commits) - identity_commits)
        for commit in sorted(identity_commits, key=commits.index):
            if units[commit] & others and not identity_receipt(items[by_commit[commit]], rollout):
                problems.append(f"#{by_commit[commit]} (Class A/C) shares a translation unit with another merge-group "
                                f"change and has no current enforce-mode identity receipt")
        identity = union(identity_commits) - others
        trusted = union(attested_commits) - union(set(commits) - attested_commits) - identity
        scopes = {"identity_strict_tus": sorted(identity), "trusted_attested_tus": sorted(trusted),
                  "class_b_tus": sorted(union(class_b_commits))}
    if problems and rollout["object_drift_mode"] == "enforce":
        raise GroupRefusal("Merge group constituent " + problems[0])
    rows = sorted((proof_row(items[number], commit) for commit, number in by_commit.items()), key=lambda r: r["pr"])
    proof = {"constituents": rows, "unattributed_commits": len(commits) - len(by_commit),
             "notes": [note[:240] for note in problems[:MAX_NOTES]]}
    return scopes | {"attestation_proof": proof}


def plan_merge_group(out_dir, *, env=None, repo_dir=None, remote=None, attestation=None):
    env = os.environ if env is None else env
    out_dir = Path(out_dir)
    out_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Every manifest names this exact run attempt and the repository rollout; a missing value is a hard error.
    rollout = drift_rollout(env)
    stamp = {"run": run_binding(env)} | rollout

    def refuse(base, head, tree, reason, *, total_tus=0):
        return _refuse(out_dir, env, base, head, tree, reason, total_tus=total_tus, stamp=stamp)

    base_sha, head_sha, head_ref = parse_event(env)
    try:
        document = group_attestation(env, attestation, base=base_sha, head=head_sha, rollout=rollout)
    except (OSError, ValueError, TypeError) as error:
        return refuse(base_sha, head_sha, "", f"Constituent attestation refused: {error}")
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

        # Constituent attribution and the drift-policy unit sets come before any exit that can pass, so the report
        # rechecks the same proof live before both the noop and the normal success.
        try:
            group = GROUP_POLICY | group_policy(git, base_sha, head_sha, head_ref, document, fetch_remote, rollout)
        except GroupRefusal as refusal:
            return refuse(base_sha, head_sha, head_tree, str(refusal), total_tus=len(affected_tus))

        if not affected_tus:
            manifest = {
                "status": "noop",
                "shards": [],
                "base": base_sha,
                "head": head_sha,
                "tree": head_tree,
                "total_tus": 0,
                "changed_count": len(changed_paths),
            } | stamp | group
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
                # resolves select-any extras and object drift over every shard's receipt.
                "sharded": True,
                **rollout,
                # The group policy and its three unit sets (whole group, not this shard's units), before plan_hash.
                **GROUP_POLICY,
                **{key: group[key] for key in POLICY_UNIT_KEYS},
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
                **GROUP_POLICY,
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
        } | stamp | group
        write(out_dir / "manifest.json", manifest)
        _write_outputs(env, shard_ids, True)
        return manifest


def main(out_dir):
    os.umask(0o077)
    plan_merge_group(out_dir)


if __name__ == "__main__":
    main(sys.argv[1])
