"""Time two fixed, previously merged changes. No live PR, admission or status APIs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time


BASE = "844f2873bbb6909936f7949f1bff55e0388ebc0d"
INPUT = "41d7b19c2d256d323a37f9ab5031769c035e128d"
# The new blobs are taken from INPUT. Every old blob must also match BASE.
FIXTURES = {
    "narrow": {
        "src/unk/O002621B8.cpp":
            ("af65c13146565139e4f2151245e2b599dd5de3d1", "6bb2ccfab44cd4097260276c14caafb303e741c2"),
    },
    "wide": {
        "include/Common/GameEngine.h":
            ("c5a30d5b81f921bf7fc83cff0f6e4d9966d5f2d3", "6185766667fac54f9d8dd61ac6bbb259ffa1fe3e"),
        "src/Code/GameEngineDevice/Source/W3DDevice/GameClient/W3DStatusCircle.cpp":
            ("53e79bec645443344fbfd47322c821faadb798a3", "7bcd375eff17642acaee9871158fd103e17b187a"),
    },
}
ORDER = ("candidate", "stock", "stock", "candidate", "stock", "candidate", "candidate", "stock", "candidate", "stock")
SCRATCH = Path(os.environ["TMPDIR"]).resolve()
TOOLS = SCRATCH / "timing-tools" / "ci"
CHECK = TOOLS / "managed-check"
PLAN = SCRATCH / "timing-plan"
RESULT = SCRATCH / "timing-result"
VERDICT = SCRATCH / "timing-verdict"
BASE_SHA = os.environ["GITHUB_SHA"]
DURATIONS = {}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def command(args, *, cwd=None):
    return subprocess.check_output(args, cwd=cwd, text=True, timeout=120).strip()


def run(label, script, *args):
    start = time.monotonic()
    subprocess.run([sys.executable, "-B", CHECK / script, *args], check=True, timeout=600)
    DURATIONS[label] = round(time.monotonic() - start, 4)


def stage(which):
    require(command(["git", "rev-parse", "HEAD"]) == BASE_SHA, "unexpected checkout")
    series = command(["git", "rev-list", "--count", BASE + ".." + BASE_SHA])
    require(series == Path("ci/timing/trial").read_text().strip(), "unexpected trial sequence")
    ref = BASE_SHA if which == "candidate" else BASE
    TOOLS.parent.mkdir(mode=0o700)
    archive = SCRATCH / "timing.tar"
    subprocess.run(["git", "archive", "--output", archive, ref, "ci"], check=True)
    subprocess.run(["tar", "-xf", archive, "-C", TOOLS.parent], check=True)
    for name in ("managed-check", "header-witness", "managed-nt2"):
        command(["sha256sum", "--strict", "--quiet", "-c", "bundle.sha256"], cwd=TOOLS / name)
    command(["sha256sum", "--strict", "--quiet", "-c", "engine.sha256"], cwd=TOOLS / "managed-nt2")


def fixture(lane):
    from gitrepo import Change, Git
    from common import write
    work = SCRATCH / "timing-source"
    git = Git(work / "source.git", initialize=True)
    (git.path / "objects/info/alternates").write_text(str(Path(".git/objects").resolve(strict=True)) + "\n")
    git.run("update-ref", "refs/heads/main", BASE_SHA)
    for root in ("src", "include", "expected", "config", "baseline"):
        require(git.value("rev-parse", BASE_SHA + ":" + root) == git.value("rev-parse", BASE + ":" + root),
                "source baseline changed")
    changes = []
    for path, (old, new) in FIXTURES[lane].items():
        require(git.value("rev-parse", BASE_SHA + ":" + path) == old, "unexpected old source")
        data = (Path("timing-input") / path).read_bytes()
        require(git.value("hash-object", "-w", "--stdin", data=data) == new, "unexpected new source")
        changes.append(Change(path, "100644", new))
    tree = git.tree_with(BASE_SHA, changes)
    head = git.commit(tree, BASE_SHA, "Local measurement fixture\n", "bfme-benchmark", 1)
    # Synthetic event confined to this job. No gate or reservation is published.
    event = dict(base=BASE_SHA, head=head, number=900000001 if lane == "narrow" else 900000002,
                 login="bfme-benchmark", uid=1, approved=True)
    write(work / "event.json", event)
    run("intake", "intake.py", work, PLAN)


def check_plan(lane, which):
    from common import read, validate_binding
    plan = validate_binding(read(PLAN / "plan.json"))
    decision = read(PLAN / "decision.json", 4096)
    require(plan["base"] == BASE_SHA and plan["changed_paths"] == sorted(FIXTURES[lane]), "wrong input")
    require([(r["path"], r["oid"]) for r in plan["changes"]] ==
            sorted((k, v[1]) for k, v in FIXTURES[lane].items()), "wrong delta")
    require(decision["kind"] == ("compile" if lane == "narrow" else "wide"), "unexpected route")
    n = len(plan["request_paths"])
    require(n == 1 if lane == "narrow" else 9 <= n <= 24, "unexpected fixture size")
    if lane == "wide" and which == "candidate":
        from wide import direct_route_hint
        require(direct_route_hint(PLAN)[0], "ineligible for one-runner comparison")
    return plan


def checkpointed(count):
    # Keep the primary groups in separate processes. Checkpoints and the
    # complete-primary lease stay on this runner. No recovery workers start.
    matrix = SCRATCH / "timing-matrix"
    groups = SCRATCH / "timing-groups"
    selected = SCRATCH / "timing-selected"
    lease = SCRATCH / "timing-lease.json"
    groups.mkdir(mode=0o700)
    run("matrix", "wide.py", "plan", PLAN, matrix)
    from wide_plan import identity
    doc = json.loads((matrix / "matrix.json").read_bytes())
    sha = identity(doc)
    require(len(doc["partition"]["shards"]) == 1, "unexpected second shard")
    for index in range((count + 7) // 8):
        run("group_" + str(index), "wide_recovery.py", "compile", PLAN, matrix, sha,
            "0", str(index), groups / ("primary-0-" + str(index)))
    run("freeze", "wide_recovery.py", "freeze", matrix, sha, groups, lease, str(int(time.time()) + 60))
    record = json.loads(lease.read_bytes())
    require(not record["reserve"], "incomplete primary group")
    digest = identity(record)
    run("reconstruct", "wide_recovery.py", "join", matrix, sha, lease, digest, groups, selected)
    run("join", "wide.py", "join-selected", PLAN, matrix, sha, selected, VERDICT, lease, digest)


def compare(lane, which, n):
    if lane == "narrow":
        run("narrow", "compare.py", PLAN, VERDICT)
    elif which == "candidate":
        run("direct", "wide.py", "direct", PLAN, VERDICT)
    else:
        checkpointed(n)


def main(phase, lane):
    os.umask(0o077)
    trial = int(Path("ci/timing/trial").read_text().strip())
    require(lane in FIXTURES and 1 <= trial <= len(ORDER), "unknown timing case")
    require(os.environ["GITHUB_RUN_ATTEMPT"] == "1", "no retries")
    which = ORDER[trial - 1]
    if phase == "stage":
        stage(which)
        print("Trial", trial, lane, which)
        return
    sys.path.insert(0, str(CHECK))
    from common import PIN, digest, encoded, policy, write
    start = time.monotonic()
    if phase == "plan":
        fixture(lane)
    else:
        require(phase == "compare", "unsupported operation")
    plan = check_plan(lane, which)
    n = len(plan["request_paths"])
    result = dict(trial=trial, variant=which, lane=lane, stage=phase, run=os.environ["GITHUB_RUN_ID"],
                  source_base=BASE, input_revision=INPUT, benchmark=BASE_SHA, units=n,
                  pins=PIN, policy=policy(), units_sha256=digest(encoded(plan["request_paths"])),
                  plan_sha256=digest((PLAN / "plan.json").read_bytes()))
    if phase == "compare":
        compare(lane, which, n)
        verdict = json.loads((VERDICT / "verdict.json").read_bytes())
        require(verdict["plan"] == result["plan_sha256"], "unexpected verdict")
        require(all(plan[k] == verdict[k] for k in ("number", "base", "head", "tree")), "wrong identity")
        if lane == "wide":
            require(verdict["matrix"]["paired_results"] == n * 2, "incomplete pairs")
        result.update(counts=verdict["counts"], functions_sha256=digest(encoded(verdict["functions"])),
                      edited=len(verdict["functions"]))
    result.update(elapsed=round(time.monotonic() - start, 4), seconds=DURATIONS)
    RESULT.mkdir(mode=0o700, exist_ok=True)
    write(RESULT / (phase + ".json"), result)
    print("TIMING " + encoded(result).decode("ascii").strip(), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
