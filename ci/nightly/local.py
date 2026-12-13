"""Run the nightly's link and game checks on your own machine, with the same code the nightly runs.

  python ci/nightly/local.py shards [--run RUN_ID] OUT          public compile shards of a nightly run (gh)
  python ci/nightly/local.py link SHARDS REF OUT                 Mode A: hybrid image, size check, receipt
  python ci/nightly/local.py play OUT --game-dir G --harness H --records R [--tests udun,control,...]
                                                                 Mode B: the five game tests (Windows only)

SHARDS is a directory of compile shards (each with shard.json, judge.jsonl and obj/), as the public nightly uploads.
REF is the link base: the original program's link inputs (index.pkl, reverse/, build/match/, build/exit_link/),
built from public Open-BFME-2 (see ci/nightly/LOCAL.md). The planner inputs come from REF/../inputs or --inputs,
then ci/nightly/inputs/ on top, exactly as on the nightly image. The linker is the verified VC++ 7.1 from
tools/local_check/setup_toolchain.py (native on Windows, Wine elsewhere).

`link` writes OUT/stage2.json (the nightly's own result fields) and OUT/image/{exit.exe,exit.map,image_receipt.json},
which the game test tool accepts as --real-image. `play` runs checks.TESTS against that image and the original's
records and writes OUT/play.json. Nothing here touches the game install: each test copies the small game files.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT))
import link_play  # noqa: E402
from checks import TESTS, crc_compare, judge_test, reload_compare  # noqa: E402

def vc71_root():
    if os.environ.get("VC71_ROOT"):
        return Path(os.environ["VC71_ROOT"])
    r = subprocess.run([sys.executable, str(REPO / "tools/local_check/setup_toolchain.py"), "--json"],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"expected the verified VC++ 7.1 toolchain; setup_toolchain.py said: {r.stderr[-400:]}")
    config = json.loads(Path(json.loads(r.stdout)["config"]).read_text())
    return Path(config["roots"]["vc71"])


def git_dir():
    return Path(subprocess.run(["git", "-C", str(REPO), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                               capture_output=True, text=True, check=True).stdout.strip())


def ensure_commit(sha):
    if subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", sha + "^{commit}"], capture_output=True).returncode:
        subprocess.run(["git", "-C", str(REPO), "fetch", "-q", "origin", sha], check=True)


def link_dir(dst, src):
    """dst -> src as a directory link that needs no privilege (a junction on Windows)."""
    if dst.exists() or dst.is_symlink():
        return
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(src)], check=True, capture_output=True)
    else:
        dst.symlink_to(src)


def native_link(hybrid, ref, tier):
    """On Windows the planner's `nice wine link.exe Z:\\path` becomes a native link.exe. VC++ 7.1's link.exe has no
    long-path support and the reference objects' names reach 250 characters, so, like Wine's Z:, it sees two short
    drive roots: one for the reference (its working directory) and one for this link's own files. The planner is
    unchanged. Returns the drives to release."""
    if os.name != "nt":
        return []
    used = {d for d in "DEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(d + ":\\")}
    free = [d for d in "WVUTSRQPONMLKJ" if d not in used][:2]
    if len(free) < 2:
        raise SystemExit("expected two free drive letters for the linker's short paths; found fewer")
    tier.mkdir(parents=True, exist_ok=True)
    for d, target in zip(free, (ref, tier)):
        subprocess.run(["subst", d + ":", str(target)], check=True, capture_output=True)
    rdrive, tdrive = free[0] + ":\\", free[1] + ":\\"

    def wpath(p):
        p = Path(p).resolve()
        try:
            return tdrive + str(p.relative_to(tier.resolve()))
        except ValueError:
            return str(p)
    hybrid.wpath = wpath
    real = subprocess.run

    def run(cmd, *a, **kw):
        if isinstance(cmd, list) and cmd[:4] == ["nice", "-n", "15", "wine"]:
            cmd, kw = cmd[4:], dict(kw, cwd=rdrive)
        return real(cmd, *a, **kw)
    hybrid.subprocess = type("subprocess", (), {**{k: getattr(subprocess, k) for k in dir(subprocess)
                                                   if not k.startswith("__")}, "run": staticmethod(run)})
    return free


def cmd_shards(a):
    run = a.run or subprocess.run(["gh", "run", "list", "-R", "Open-BFME/BFME2-Rebuild", "-w", "nightly.yml", "-s",
                                   "success", "-L", "1", "--json", "databaseId", "-q", ".[0].databaseId"],
                                  capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["gh", "run", "download", str(run), "-R", "Open-BFME/BFME2-Rebuild", "-p", "nightly-shard-[0-9]*",
                    "-D", str(a.out)], check=True)
    sha = {json.loads(p.read_text())["sha"] for p in Path(a.out).glob("*/shard.json")}
    print(f"shards of run {run}: {len(list(Path(a.out).glob('*/shard.json')))} for commit {', '.join(sha)}")
    return 0


def cmd_link(a):
    shards, ref, out = Path(a.shards).resolve(), Path(a.ref).resolve(), Path(a.out).resolve()
    sha = {json.loads(p.read_text())["sha"] for p in shards.glob("*/shard.json")}
    if len(sha) != 1:
        raise SystemExit(f"expected the shards of one commit; found {sorted(sha) or 'none'}")
    sha = sha.pop()
    ensure_commit(sha)
    vc = vc71_root()
    work = out / "work"
    (work / "base").mkdir(parents=True, exist_ok=True)
    link_dir(work / "base/ref", ref)
    shutil.rmtree(work / "inputs", ignore_errors=True)
    (work / "inputs").mkdir()
    for src in (Path(a.inputs) if a.inputs else ref.parent / "inputs", ROOT / "inputs"):   # the repo's copy wins
        if src.is_dir():
            shutil.copytree(src, work / "inputs", dirs_exist_ok=True)
    shutil.rmtree(work / "planner", ignore_errors=True)
    shutil.copytree(ROOT / "planner", work / "planner")
    if os.name != "nt" and a.wine_prefix and not (work / "wine").exists():
        shutil.copytree(a.wine_prefix, work / "wine", symlinks=True)
    os.environ.update(NIGHTLY_WORK=str(work), NIGHTLY_GIT_DIR=str(git_dir()),
                      NIGHTLY_BASELINE=str(REPO / "baseline/game.dat"), NIGHTLY_VC_ROOT=str(vc), VC71_ROOT=str(vc),
                      NIGHTLY_BUILD_TOOLS=str(REPO / "tools/judge/runner-tools"), NIGHTLY_REMOTE_LINK="0")
    sys.path.insert(0, str(work / "planner"))
    import hybrid
    drives = native_link(hybrid, ref, work / "run/matching")
    result = {"stage": "link", "sha": sha, "timings": {}, "stopped": None}
    try:
        tier, rb = link_play.stage_link(work, sha, shards, result)
        link_play.stage_static(work, sha, tier, rb, result)
        img = out / "image"
        img.mkdir(exist_ok=True)
        for f in ("exit.exe", "exit.map", "image_receipt.json"):
            shutil.copyfile(tier / f, img / f)
    except link_play.Stop as e:
        result["stopped"] = str(e)
    finally:
        for d in drives:
            subprocess.run(["subst", d + ":", "/D"], capture_output=True)
    (out / "stage2.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    lk, pl = result.get("link") or {}, result.get("plan") or {}
    print(f"link {sha[:10]}: {pl.get('files')} of {pl.get('candidate_files')} matching files substituted "
          f"({pl.get('functions')} functions), image={lk.get('image')} unresolved={lk.get('unresolved')} "
          f"duplicates={lk.get('duplicates')} size_check_blocking={(result.get('size_check') or {}).get('blocking')}"
          + (f"; stopped: {result['stopped']}" if result["stopped"] else ""))
    return 1 if result["stopped"] else 0


def cmd_play(a):
    """Windows: the game test tool runs natively against the copied game. Linux uses play.sh (the nightly image)."""
    if os.name != "nt":
        raise SystemExit("expected Windows for local play; on Linux run ci/nightly/play.sh as the nightly does")
    out, game, harness, records = (Path(x).resolve() for x in (a.out, a.game_dir, a.harness, a.records))
    image = out / "image/exit.exe"
    want = [t for t in TESTS if not a.tests or t["name"] in a.tests.split(",")]
    report = {"image_sha256": hashlib.sha256(image.read_bytes()).hexdigest(), "tests": {}}
    records.mkdir(parents=True, exist_ok=True)
    for test in want:
        if not (records / test["control"]).is_file():   # the original's record: the same test on retail game.dat
            args = [x for i, x in enumerate(test["args"]) if x != "--perturb-frame"
                    and (i == 0 or test["args"][i - 1] != "--perturb-frame")]
            rec = run_test(dict(test, args=args), out / "games" / ("retail-" + test["name"]), game, harness, None)
            if not rec:
                raise SystemExit(f"expected a retail record for {test['name']}; found none (see its tool.log)")
            shutil.copyfile(rec, records / test["control"])
    for test in want:
        job = out / "games" / test["name"]
        built = run_test(test, job, game, harness, image)
        found = {}
        if built:
            control = json.loads((records / test["control"]).read_text())
            run = json.loads(built.read_text())
            found = crc_compare(control, run, test["until"]) if test["kind"] == "record" else reload_compare(control, run)
        rc = json.loads((job / "done.json").read_text())["rc"]
        v = judge_test(test, found, rc, {"rc": rc})
        report["tests"][test["name"]] = v
        print(f"{test['name']}: {v['status']} - {v['detail']}", flush=True)
        if test["name"] == "udun" and v["status"] != "pass":
            break
    (out / "play.json").write_text(json.dumps(report, indent=1) + "\n")
    return 0 if all(v["status"] == "pass" for v in report["tests"].values()) else 1


def run_test(test, job, game, harness, image):
    """One test in a private copy of the game (big archives hard-linked); image None = retail. Its record, or None."""
    slot = job / "game"
    shutil.rmtree(slot, ignore_errors=True)
    slot.mkdir(parents=True)
    for f in game.rglob("*"):
        d = slot / f.relative_to(game)
        if f.is_dir():
            d.mkdir(exist_ok=True)
        elif f.stat().st_size > 20 << 20:
            try:
                os.link(f, d)
            except OSError:
                shutil.copyfile(f, d)
        else:
            shutil.copy2(f, d)
    if image:
        shutil.copyfile(image, slot / "game.dat")
    t0 = time.time()
    cmd = [sys.executable, str(harness / "tools" / test["tool"]), *test["args"], "--game-dir", str(slot),
           "--appdata", str(job / "appdata")] + (["--real-image", str(image)] if image else ["--retail"])
    try:
        r = subprocess.run(cmd, cwd=harness, capture_output=True, text=True, timeout=test["timeout"] + 900)
        rc, log = r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        rc, log = -9, "the test did not end in time"
    (job / "tool.log").write_text(log)
    (job / "done.json").write_text(json.dumps({"rc": rc, "seconds": round(time.time() - t0)}))
    built = [p for p in (harness / "build/game").glob("record*.json" if test["kind"] == "record" else "reload*.json")
             if p.stat().st_mtime >= t0]
    return max(built, key=lambda p: p.stat().st_mtime) if built else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("shards")
    s.add_argument("out")
    s.add_argument("--run")
    s = sub.add_parser("link")
    s.add_argument("shards")
    s.add_argument("ref")
    s.add_argument("out")
    s.add_argument("--inputs", help="planner inputs (default REF/../inputs)")
    s.add_argument("--wine-prefix", help="a Wine prefix for link.exe (Linux)")
    s = sub.add_parser("play")
    s.add_argument("out")
    s.add_argument("--game-dir", required=True)
    s.add_argument("--harness", required=True, help="an Open-BFME-2 checkout (tools/game_smoke.py)")
    s.add_argument("--records", required=True, help="the original's records: udun-1000.json, ...")
    s.add_argument("--tests")
    a = ap.parse_args()
    return {"shards": cmd_shards, "link": cmd_link, "play": cmd_play}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
