"""Run the nightly's link and game checks on your own machine, with the same code the nightly runs.

  python ci/nightly/local.py shards [--run RUN_ID] OUT          public compile shards of a nightly run (gh)
  python ci/nightly/local.py build-index REF                     REF/index.json + REF/MANIFEST.sha256 (no pickle)
  python ci/nightly/local.py link SHARDS REF OUT                 Mode A: hybrid image, size check, receipt
  python ci/nightly/local.py play OUT --game-dir G --harness H --records R [--tests udun,control,...] [--audio]
                                                                 Mode B: the five game tests (Windows only), muted

SHARDS is a directory of compile shards (each with shard.json, judge.jsonl and obj/), as the public nightly uploads.
REF is the link base: the original program's link inputs (index.json, reverse/, build/match/, build/exit_link/),
built from public Open-BFME-2 (see ci/nightly/LOCAL.md). The planner inputs come from REF/../inputs or --inputs,
then ci/nightly/inputs/ on top, exactly as on the nightly image. The linker is the verified VC++ 7.1 from
tools/local_check/setup_toolchain.py (native on Windows, Wine elsewhere).

`link` writes OUT/stage2.json (the nightly's own result fields) and, only when the link, the size check and the
receipt all succeed, OUT/image/{exit.exe,exit.map,image_receipt.json}, which the game test tool accepts as
--real-image. `play` runs the requested checks.TESTS against that image and the original's records and writes
OUT/play.json; it passes only when every requested test ran and passed. Nothing here touches the game install or
the harness checkout: each test runs in private copies of the small game files and of the harness's tools, and the
game's user data goes to a sandbox profile under OUT, whose Options.ini sets every volume to 0 unless --audio.
"""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT))
import link_play  # noqa: E402
import select_shards  # noqa: E402
from checks import (TESTS, completeness_problems, crc_compare, expected_scenario, identity_problems, judge_test,  # noqa: E402
                    load_record, record_name, reload_compare)

GH_REPO = "Open-BFME/BFME2-Rebuild"
SHARD_PREFIX = "nightly-shard-"
# The Open-BFME-2 revision whose game_smoke.py these tests were written against: its real_image check accepts the
# hybrid image and places all 28 of its addresses. --any-harness runs another revision (recorded in play.json).
HARNESS_REV = "ef528328c2b65ce9ac02568b73a98c3f5f2dd30c"
# game_smoke.py --retail runs this file of the harness checkout (tools/build.py EXE), not the install's game.dat.
HARNESS_RETAIL = "baselines/bfme2/workshop-vanilla-1.06/files/game.dat"
BASELINE = REPO / "baseline/game.dat"
IS_WINDOWS = os.name == "nt"
# The game's user-data folder under the (sandboxed) application data folder, and the Options.ini game_smoke.py
# seeds there when the folder has none (HARNESS_REV's tools/boot_smoke.py SANDBOX_OPTIONS, copied exactly). play
# writes that file itself first, with the five volume settings of the original's Options.ini at 0.
PROFILE_LEAF = "My Battle for Middle-earth II Files"
HARNESS_OPTIONS = {"AudioLOD": "Low", "FixedStaticGameLOD": "Low", "FlashTutorial": "0", "HasGotOnline": "yes",
                   "HasSeenLogoMovies": "yes", "IdealStaticGameLOD": "Low", "IsThreadedLoad": "yes",
                   "Resolution": "1024 768", "StaticGameLOD": "Low", "TimesInGame": "1"}
VOLUME_KEYS = ("AmbientVolume", "MovieVolume", "MusicVolume", "SFXVolume", "VoiceVolume")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_atomic(path, text):
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def planner_path():
    if str(ROOT / "planner") not in sys.path:
        sys.path.insert(1, str(ROOT / "planner"))


# --------------------------------------------------------------------------- toolchain and git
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


# --------------------------------------------------------------------------- directory links
def _same_path(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def ensure_link(dst, src):
    """dst -> src as a directory link that needs no privilege (a junction on Windows). An existing dst is reused only
    when it is a link whose target is exactly src; anything else is refused, never silently used."""
    dst, src = Path(dst), Path(src)
    if os.path.lexists(dst):
        try:
            os.readlink(dst)
        except (OSError, ValueError):
            raise SystemExit(f"expected {dst} to be a link to {src}; found a real directory or file there "
                             "(use a fresh OUT)")
        if not _same_path(dst, src):
            raise SystemExit(f"expected {dst} to point to {src}; found it pointing to {os.path.realpath(dst)} "
                             "(use a fresh OUT, or remove that link)")
        return
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(src)], check=True, capture_output=True)
    else:
        dst.symlink_to(src, target_is_directory=True)
    if not _same_path(dst, src):
        raise SystemExit(f"expected the new link {dst} to point to {src}; found {os.path.realpath(dst)}")


# --------------------------------------------------------------------------- subst drives (Windows)
SUBST_LETTERS = "WVUTSRQPONMLKJ"


def subst_table(run):
    """{letter: target} of the current subst mappings."""
    r = run(["subst"], capture_output=True, text=True)
    out = {}
    for line in (r.stdout or "").splitlines():
        m = re.match(r"\s*([A-Za-z]):\\:?\s*=>\s*(.+?)\s*$", line)
        if m:
            out[m.group(1).upper()] = m.group(2)
    return out


def _norm(p):
    return os.path.normcase(os.path.normpath(str(p)))


def _remove_subst_exact(letter, target):
    """Atomically remove a Windows subst drive only if its kernel target still matches `target`."""
    import ctypes
    DDD_RAW_TARGET_PATH = 0x00000001
    DDD_REMOVE_DEFINITION = 0x00000002
    DDD_EXACT_MATCH_ON_REMOVE = 0x00000004
    raw_target = "\\??\\" + os.path.abspath(str(target))
    ok = ctypes.windll.kernel32.DefineDosDeviceW(
        DDD_RAW_TARGET_PATH | DDD_REMOVE_DEFINITION | DDD_EXACT_MATCH_ON_REMOVE,
        f"{letter}:",
        raw_target,
    )
    return bool(ok)


@contextlib.contextmanager
def subst_drives(targets, run=None, exists=None, letters=SUBST_LETTERS, remove_exact=None):
    """Map each target to a free drive letter, yield the letters, and always unmap every one this call made.

    A letter is recorded the moment subst reports it mapped to our target; one interrupted mid-call is still
    released if its target still matches ours. A letter another process takes first (subst fails, or the table
    names another target) is skipped and the next one tried. Removal uses target-specific exact matching
    (Win32 DefineDosDeviceW with DDD_EXACT_MATCH_ON_REMOVE) so a concurrent takeover cannot have its foreign
    mapping removed."""
    use_native_remove = remove_exact is None and run is None and IS_WINDOWS
    run = run or subprocess.run
    exists = exists or os.path.exists
    if use_native_remove:
        remove_exact = _remove_subst_exact
    held, pending, tried = [], None, set()
    failed = False
    try:
        for target in targets:
            target = str(target)
            while True:
                free = [d for d in letters if d not in tried and not exists(d + ":\\")]
                if not free:
                    raise SystemExit(f"expected a free drive letter for {target}; found none of {letters} free")
                d = free[0]
                tried.add(d)
                pending = (d, target)
                r = run(["subst", d + ":", target], capture_output=True, text=True)
                mapped = subst_table(run).get(d)
                if r.returncode == 0 and mapped is not None and _norm(mapped) == _norm(target):
                    held.append(pending)
                    pending = None
                    break
                pending = None          # taken by someone else between the check and subst: try the next letter
        yield [d for d, _ in held]
    except BaseException:
        failed = True
        raise
    finally:
        leftovers, foreign = [], []
        try:
            mine = list(held)
            if pending:
                mine.append(pending)
            released = []
            for d, target in reversed(mine):
                if remove_exact is not None:
                    if remove_exact(d, target):
                        released.append((d, target))
                    else:
                        now = subst_table(run).get(d)
                        if now is not None and _norm(now) != _norm(target):
                            foreign.append(f"{d}: (now {now})")
                        elif now is not None:
                            leftovers.append(d)
                else:
                    now = subst_table(run).get(d)
                    if now is None or _norm(now) != _norm(target):
                        if now is not None:
                            foreign.append(f"{d}: (now {now})")
                        continue
                    run(["subst", d + ":", "/D"], capture_output=True, text=True)
                    released.append((d, target))
            table = subst_table(run)
            for d, target in released:
                if _norm(table.get(d, "")) == _norm(target) and d not in leftovers:
                    leftovers.append(d)
        except Exception as e:  # noqa: BLE001  (reported below; the original error, if any, wins)
            leftovers = [f"? ({type(e).__name__}: {e})"]
        if foreign:
            print("local.py: warning: expected to release " + ", ".join(foreign) + " as ours; found another target "
                  "mapped there, so it was left alone", file=sys.stderr)
        if leftovers:
            msg = f"expected every subst drive released; found {', '.join(leftovers)} still mapped (run subst X: /D)"
            if failed:
                print("local.py: " + msg, file=sys.stderr)
            else:
                raise SystemExit(msg)


@contextlib.contextmanager
def native_link(hybrid, ref, tier):
    """On Windows the planner's `nice wine link.exe Z:\\path` becomes a native link.exe. VC++ 7.1's link.exe has no
    long-path support and the reference objects' names reach 250 characters, so, like Wine's Z:, it sees two short
    drive roots: one for the reference (its working directory) and one for this link's own files. The planner is
    unchanged; the drives are released on every exit."""
    if not IS_WINDOWS:
        yield []
        return
    tier.mkdir(parents=True, exist_ok=True)
    with subst_drives((ref, tier)) as drives:
        rdrive, tdrive = drives[0] + ":\\", drives[1] + ":\\"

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
        yield drives


# --------------------------------------------------------------------------- shards
def gh(*args):
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout


def nightly_shard_count():
    m = re.search(r"SHARDS: '(\d+)'", (REPO / ".github/workflows/nightly.yml").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("expected SHARDS: '<n>' in .github/workflows/nightly.yml; found none")
    return int(m.group(1))


def cmd_shards(a):
    """Download only each shard's latest attempt (the nightly's own select_shards rule), never every retry."""
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"expected an empty or new directory for the shards; found {out} with files in it")
    run = a.run or gh("run", "list", "-R", GH_REPO, "-w", "nightly.yml", "-s", "success", "-L", "1",
                      "--json", "databaseId", "-q", ".[0].databaseId").strip()
    attempt = int(gh("run", "view", str(run), "-R", GH_REPO, "--json", "attempt", "-q", ".attempt").strip() or 1)
    expected = a.expected or nightly_shard_count()
    names = gh("api", "--paginate", f"repos/{GH_REPO}/actions/runs/{run}/artifacts",
               "-q", ".artifacts[] | select(.expired | not) | .name").split()
    winners = select_shards.pick(names, SHARD_PREFIX, attempt, expected)
    missing = sorted(set(range(expected)) - set(winners))
    if missing:
        raise SystemExit(f"expected {expected} compile shards in run {run}; found none for shard(s) {missing}")
    out.mkdir(parents=True, exist_ok=True)
    for shard, (att, name) in sorted(winners.items()):
        gh("run", "download", str(run), "-R", GH_REPO, "-n", name, "-D", str(out / name))
        if not (out / name / "shard.json").is_file():
            raise SystemExit(f"expected {out / name / 'shard.json'} in artifact {name}; found none")
    sha = {json.loads(p.read_text())["sha"] for p in out.glob("*/shard.json")}
    reused = sum(att < attempt for att, _ in winners.values())
    print(f"shards of run {run} (attempt {attempt}): {len(winners)} of {expected}, {reused} from earlier attempts, "
          f"for commit {', '.join(sorted(sha))}")
    return 0 if len(sha) == 1 else 1


# --------------------------------------------------------------------------- the link base index
def cmd_build_index(a):
    """REF/index.json from REF's own objects (or, explicitly, from a legacy index.pkl you built yourself), then
    REF/MANIFEST.sha256 over every file of REF except index.pkl. Deterministic and verified after writing."""
    planner_path()
    import coffsym
    import refindex
    ref = Path(a.ref).resolve()
    if a.from_legacy_pkl:
        print(f"warning: unpickling {ref / 'index.pkl'}: do this only for a base you built yourself", file=sys.stderr)
        import pickle
        idx = pickle.loads((ref / "index.pkl").read_bytes())
    else:
        idx = refindex.build(ref, coffsym)
    text = refindex.to_json(idx)
    back = refindex.from_json(json.loads(text))
    if back != {"order": list(idx["order"]), "objects": {r: idx["objects"][r] for r in idx["order"]}}:
        raise SystemExit("expected index.json to read back as the index it was written from; found a difference")
    write_atomic(ref / "index.json", text)
    digest = sha256_file(ref / "index.json")
    n = 0
    if not a.no_manifest:
        write_atomic(ref / refindex.MANIFEST, "\n".join(refindex.manifest_lines(ref)) + "\n")
        n = refindex.verify_manifest(ref)
    defs = sum(len(o["defs"]) for o in idx["objects"].values())
    print(f"index.json: {len(idx['order'])} inputs, {defs} defined names, sha256 {digest}"
          + (f"; {refindex.MANIFEST}: {n} files verified" if n else ""))
    return 0


def check_ref(ref, allow_pkl, verify):
    """Refuse a link base without a usable index before any work: index.json (manifest-verified when REF has a
    MANIFEST.sha256), or index.pkl only with --allow-legacy-pkl."""
    planner_path()
    import refindex
    if (ref / "index.json").is_file():
        if (ref / refindex.MANIFEST).is_file() and verify:
            try:
                n = refindex.verify_manifest(ref)
            except refindex.RefIndexError as e:
                raise SystemExit(f"link base {ref}: {e}")
            print(f"link base: {n} files match {ref / refindex.MANIFEST}")
        return "index.json"
    if (ref / "index.pkl").is_file():
        if not allow_pkl:
            raise SystemExit(f"expected {ref / 'index.json'}; found only the legacy index.pkl. Convert it with "
                             f"`local.py build-index {ref}`, or pass --allow-legacy-pkl for a base you built yourself")
        print("warning: reading the legacy pickle index (--allow-legacy-pkl); never use a downloaded index.pkl",
              file=sys.stderr)
        os.environ["NIGHTLY_INDEX_PICKLE"] = "1"
        return "index.pkl"
    raise SystemExit(f"expected {ref / 'index.json'} in the link base; found no index")


# --------------------------------------------------------------------------- link
def retire_image(out):
    """Remove OUT/image before linking, so a failed link leaves no image at all for `play` to pick up."""
    img = out / "image"
    if os.path.lexists(img):
        old = out / f".image.old.{os.getpid()}"
        os.replace(img, old)
        shutil.rmtree(old)


def publish_image(tier, out, sha):
    """Stage exit.exe, exit.map and image_receipt.json, prove the receipt names those exact bytes and this commit,
    then move the staged directory into place as OUT/image in one rename."""
    stage = out / f".image.stage.{os.getpid()}"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir()
    try:
        for f in ("exit.exe", "exit.map", "image_receipt.json"):
            shutil.copyfile(tier / f, stage / f)
        rec = json.loads((stage / "image_receipt.json").read_text())
        for key, f in (("image_sha256", "exit.exe"), ("map_sha256", "exit.map")):
            if rec.get(key) != sha256_file(stage / f):
                raise link_play.Stop(f"expected image_receipt.json's {key} to be the SHA-256 of {f}; found "
                                     f"{rec.get(key)} for a file whose SHA-256 is {sha256_file(stage / f)}")
        if rec.get("commit") != sha:
            raise link_play.Stop(f"expected image_receipt.json for commit {sha}; found {rec.get('commit')}")
        retire_image(out)
        os.replace(stage, out / "image")
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return rec


def shard_commit(shards):
    """The one commit every shard.json under SHARDS names; refuses none, an unreadable one, or several commits."""
    shas = set()
    for p in sorted(shards.glob("*/shard.json")):
        try:
            info = json.loads(p.read_text())
            shas.add(info["sha"])
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise SystemExit(f"expected {p} to be a shard record with a commit; found {type(e).__name__}: {e}")
    if len(shas) != 1:
        raise SystemExit(f"expected the shards of one commit; found {sorted(shas) or 'none'}")
    return shas.pop()


def cmd_link(a):
    shards, ref, out = Path(a.shards).resolve(), Path(a.ref).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    retire_image(out)               # first of all: no failure below may leave an earlier image for `play`
    if os.path.lexists(out / "stage2.json"):
        (out / "stage2.json").unlink()
    sha = shard_commit(shards)
    index = check_ref(ref, a.allow_legacy_pkl, not a.no_verify_ref)
    ensure_commit(sha)
    vc = vc71_root()
    work = out / "work"
    (work / "base").mkdir(parents=True, exist_ok=True)
    ensure_link(work / "base/ref", ref)
    for d in ("inputs", "planner", "run"):          # never a previous run's inputs, planner or link outputs
        shutil.rmtree(work / d, ignore_errors=True)
    (work / "inputs").mkdir()
    for src in (Path(a.inputs) if a.inputs else ref.parent / "inputs", ROOT / "inputs"):   # the repo's copy wins
        if src.is_dir():
            shutil.copytree(src, work / "inputs", dirs_exist_ok=True)
    shutil.copytree(ROOT / "planner", work / "planner")
    if not IS_WINDOWS and a.wine_prefix and not (work / "wine").exists():
        shutil.copytree(a.wine_prefix, work / "wine", symlinks=True)
    os.environ.update(NIGHTLY_WORK=str(work), NIGHTLY_GIT_DIR=str(git_dir()),
                      NIGHTLY_BASELINE=str(BASELINE), NIGHTLY_VC_ROOT=str(vc), VC71_ROOT=str(vc),
                      NIGHTLY_BUILD_TOOLS=str(REPO / "tools/judge/runner-tools"), NIGHTLY_REMOTE_LINK="0")
    sys.path.insert(0, str(work / "planner"))
    import hybrid
    result = {"stage": "link", "sha": sha, "timings": {}, "stopped": None, "index": index}
    try:
        with native_link(hybrid, ref, work / "run/matching"):
            tier, rb = link_play.stage_link(work, sha, shards, result)
            link_play.stage_static(work, sha, tier, rb, result)
        publish_image(tier, out, sha)
    except link_play.Stop as e:
        result["stopped"] = str(e)
    write_atomic(out / "stage2.json", json.dumps(result, indent=1, sort_keys=True) + "\n")
    lk, pl = result.get("link") or {}, result.get("plan") or {}
    print(f"link {sha[:10]}: {pl.get('files')} of {pl.get('candidate_files')} matching files substituted "
          f"({pl.get('functions')} functions), image={lk.get('image')} unresolved={lk.get('unresolved')} "
          f"duplicates={lk.get('duplicates')} size_check_blocking={(result.get('size_check') or {}).get('blocking')}"
          + (f"; stopped: {result['stopped']}" if result["stopped"] else ""))
    return 1 if result["stopped"] else 0


# --------------------------------------------------------------------------- play
def parse_tests(spec):
    """The requested tests, in checks.TESTS order. None = all five. Refuses an empty selection, an empty entry and
    any name checks.TESTS does not define."""
    names = [t["name"] for t in TESTS]
    if spec is None:
        return list(TESTS)
    asked = [x.strip() for x in spec.split(",")]
    if not any(asked):
        raise SystemExit(f"expected at least one test name in --tests; found none (choose from {', '.join(names)})")
    if "" in asked:
        raise SystemExit(f"expected comma-separated test names in --tests; found an empty entry in {spec!r}")
    unknown = [x for x in asked if x not in names]
    if unknown:
        raise SystemExit(f"expected test names from {', '.join(names)}; found unknown {', '.join(unknown)}")
    return [t for t in TESTS if t["name"] in asked]


def without_perturb(test):
    args, out = test["args"], []
    i = 0
    while i < len(args):
        if args[i] == "--perturb-frame":
            i += 2
            continue
        out.append(args[i])
        i += 1
    return {k: v for k, v in test.items() if k != "perturb"} | {"args": out}


def record_problems(test, rec, image_sha, image_kind, perturbed):
    """(identity, completeness): what makes a game record not this test's evidence for this image (the image kind
    and SHA-256 in its receipt, every scenario field, its frame numbers, the deliberate change), and what makes it
    incomplete (an outcome other than pass, any frame the test takes missing). Evidence needs both empty."""
    receipt = rec.get("receipt") if isinstance(rec.get("receipt"), dict) else {}
    ident = []
    if receipt.get("image_kind") != image_kind:
        ident.append(f"image_kind {image_kind!r}, found {receipt.get('image_kind')!r}")
    if receipt.get("image_sha256") != image_sha:
        ident.append(f"image SHA-256 {image_sha}, found {receipt.get('image_sha256')}")
    return ident + identity_problems(test, rec, perturbed), completeness_problems(test, rec)


def _is_link_or_junction(path):
    p = Path(path)
    if p.is_symlink():
        return True
    isj = getattr(os.path, "isjunction", None)
    if isj and isj(p):
        return True
    try:
        os.readlink(p)
        return True
    except (OSError, ValueError):
        return False


def remove_shadow(dst):
    """Delete a private harness: refuse linked roots, unlink top-level links first, never descend external targets."""
    dst = Path(dst)
    if _is_link_or_junction(dst):
        raise SystemExit(f"expected a private non-linked harness directory; found link {dst}")
    if dst.is_dir():
        for e in dst.iterdir():
            if not _is_link_or_junction(e):
                continue
            if os.name == "nt":
                os.rmdir(e)          # removes the junction itself, not its target
            else:
                os.unlink(e)
    shutil.rmtree(dst, ignore_errors=True)


def shadow_harness(harness, dst):
    """A private harness for one run: tools/ copied (game_smoke.py finds its root, and so its build/game output,
    from its own resolved path), every other top-level entry linked read-only, and an empty build/."""
    remove_shadow(dst)
    dst.mkdir(parents=True)
    shutil.copytree(harness / "tools", dst / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    for e in sorted(harness.iterdir()):
        if e.name in ("tools", "build", ".git"):
            continue
        if e.is_dir():
            ensure_link(dst / e.name, e)
        else:
            shutil.copy2(e, dst / e.name)
    (dst / "build/game").mkdir(parents=True)
    return dst


def sandbox_options(muted):
    """The sandbox profile's Options.ini: the harness's own options, and with `muted` every volume at 0 (the game
    writes volumes as floats and keeps the keys sorted)."""
    opts = dict(HARNESS_OPTIONS, **({k: "0.000000" for k in VOLUME_KEYS} if muted else {}))
    return "".join(f"{k} = {opts[k]}\n" for k in sorted(opts))


def _check_sandbox_path(path, *, allow_existing=True):
    """Fail closed before any deletion or write if `path` is a symlink/junction or overlaps real %APPDATA%."""
    p = Path(path)
    if _is_link_or_junction(p) or (not allow_existing and p.exists()):
        raise SystemExit(f"expected a fresh non-symlink sandbox directory; found {p}")
    for candidate in (p, *p.parents):
        if _is_link_or_junction(candidate):
            raise SystemExit(f"expected sandbox path with no symlink/junction components; found {candidate}")
    resolved = p.resolve()
    real = os.environ.get("APPDATA")
    if real:
        real_resolved = Path(real).resolve()
        if resolved == real_resolved or real_resolved in resolved.parents or resolved in real_resolved.parents:
            raise SystemExit(f"expected a sandbox path outside {real}; found {resolved}")
    return resolved


def seed_profile(appdata, muted):
    """Write the muted Options.ini into a run's own fresh sandbox profile, never the owner's. Returns its path, or
    None when `muted` is off (game_smoke.py then seeds its own, with the game's default volumes)."""
    appdata_p = _check_sandbox_path(appdata, allow_existing=False)
    if not muted:
        return None
    prof = appdata_p / PROFILE_LEAF
    prof.mkdir(parents=True, exist_ok=False)
    ini = prof / "Options.ini"
    with ini.open("x", encoding="utf-8") as fh:
        fh.write(sandbox_options(True))
    return ini


def run_test(test, job, game, harness, image, perturbed, muted=True):
    """One test in a private copy of the game (big archives hard-linked) and a private harness; image None =
    retail. Returns (exit code, path of the record this run wrote or None). Only this run's own output directory
    is read, by the exact name game_smoke.py gives the record. `muted` seeds the run's sandbox profile with every
    volume at 0 before the game starts."""
    job = Path(job)
    _check_sandbox_path(job, allow_existing=True)
    for sub in ("appdata", "harness", "game"):
        child = job / sub
        if child.exists() or _is_link_or_junction(child):
            _check_sandbox_path(child, allow_existing=True)
    remove_shadow(job / "harness")
    shutil.rmtree(job, ignore_errors=True)
    if job.exists():
        raise SystemExit(f"expected clean removal of sandbox job directory {job}; directory still exists")
    slot = job / "game"
    slot.mkdir(parents=True)
    seed_profile(job / "appdata", muted)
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
    h = shadow_harness(harness, job / "harness")
    t0 = time.time()
    cmd = [sys.executable, str(h / "tools" / test["tool"]), *test["args"], "--game-dir", str(slot),
           "--appdata", str(job / "appdata")] + (["--real-image", str(image)] if image else ["--retail"])
    try:
        r = subprocess.run(cmd, cwd=h, capture_output=True, text=True, timeout=test["timeout"] + 900)
        rc, log = r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        rc, log = -9, "the test did not end in time"
    (job / "tool.log").write_text(log)
    (job / "done.json").write_text(json.dumps({"rc": rc, "seconds": round(time.time() - t0)}))
    rec = h / "build/game" / record_name(test, image is None, perturbed)
    return rc, (rec if rec.is_file() else None)


def harness_identity(harness, any_harness):
    """The harness revision and its retail game.dat, which must be this repository's baseline/game.dat."""
    want = sha256_file(BASELINE)
    retail = harness / HARNESS_RETAIL
    if not retail.is_file():
        raise SystemExit(f"expected the harness's retail image {retail} (game_smoke.py --retail runs it); found none")
    got = sha256_file(retail)
    if got != want:
        raise SystemExit(f"expected {retail} to be baseline/game.dat (SHA-256 {want}); found SHA-256 {got}")
    r = subprocess.run(["git", "-C", str(harness), "rev-parse", "HEAD"], capture_output=True, text=True)
    rev = r.stdout.strip() if r.returncode == 0 else None
    clean = None                    # None: not verified (no checkout, or git status failed); never taken as clean
    if rev:
        st = subprocess.run(["git", "-C", str(harness), "status", "--porcelain", "--", "tools", "baselines"],
                            capture_output=True, text=True)
        clean = (st.stdout.strip() == "") if st.returncode == 0 else None
    if (rev != HARNESS_REV or clean is not True) and not any_harness:
        state = {True: "", False: " with local changes", None: " whose state git status could not report"}[clean]
        raise SystemExit(f"expected the harness at Open-BFME-2 {HARNESS_REV} with clean tools/ and baselines/; "
                         f"found {rev or 'no git checkout'}{state if rev else ''} "
                         "(--any-harness runs it anyway and records the revision)")
    return {"revision": rev, "dirty": clean is False, "clean_verified": clean is True, "retail_sha256": got,
            "any_harness": bool(any_harness)}


def ensure_control(test, records, out, game, harness, retail_sha, muted=True):
    """The original's record for this test: a cached file is validated like a fresh one; a missing one is made by
    the same test on retail and kept only when the run succeeded and its record is complete and identity-bound."""
    path = records / test["control"]
    base = without_perturb(test)
    if path.is_file():
        try:
            cached = load_record(path)
        except (OSError, ValueError) as e:
            raise SystemExit(f"expected {path} to be valid JSON without duplicate keys; found {type(e).__name__}: {e} "
                             f"(delete it to record it again)")
        p = sum(record_problems(base, cached, retail_sha, "retail", False), [])
        if p:
            raise SystemExit(f"expected {path} to be a complete retail record of {test['name']}'s scenario; found: "
                             + "; ".join(p) + " (delete it to record it again)")
        return path
    job = out / "games" / ("retail-" + test["control"].removesuffix(".json"))
    rc, rec = run_test(base, job, game, harness, None, False, muted)
    if rc != 0:
        raise SystemExit(f"expected the retail run for {test['control']} to exit 0; found {rc} (see {job / 'tool.log'})")
    if not rec:
        raise SystemExit(f"expected the retail run to write {record_name(base, True, False)}; found none "
                         f"(see {job / 'tool.log'})")
    try:
        fresh = load_record(rec)
    except (OSError, ValueError) as e:
        raise SystemExit(f"expected a valid retail record for {test['control']}; found {type(e).__name__}: {e}")
    p = sum(record_problems(base, fresh, retail_sha, "retail", False), [])
    if p:
        raise SystemExit(f"expected a complete retail record for {test['control']}; found: " + "; ".join(p))
    write_atomic(path, rec.read_text())
    return path


def cmd_play(a):
    """Windows: the game test tool runs natively against the copied game. Linux uses play.sh (the nightly image)."""
    want = parse_tests(a.tests)
    if not IS_WINDOWS:
        raise SystemExit("expected Windows for local play; on Linux run ci/nightly/play.sh as the nightly does")
    out, game, harness, records = (Path(x).resolve() for x in (a.out, a.game_dir, a.harness, a.records))
    image = out / "image/exit.exe"
    if not image.is_file():
        raise SystemExit(f"expected a linked image at {image}; found none (run `local.py link` first)")
    receipt = json.loads((out / "image/image_receipt.json").read_text())
    image_sha = sha256_file(image)
    if receipt.get("image_sha256") != image_sha:
        raise SystemExit(f"expected image_receipt.json to name {image} (SHA-256 {image_sha}); found "
                         f"{receipt.get('image_sha256')}")
    ident = harness_identity(harness, a.any_harness)
    muted = not a.audio
    report = {"image_sha256": image_sha, "commit": receipt.get("commit"), "harness": ident,
              "any_harness": bool(a.any_harness), "audio": "on" if a.audio else "muted",
              "requested": [t["name"] for t in want], "tests": {}}
    records.mkdir(parents=True, exist_ok=True)
    for test in want:
        ensure_control(test, records, out, game, harness, ident["retail_sha256"], muted)
    stop = False
    for test in want:
        if stop:
            report["tests"][test["name"]] = {"name": test["name"], "status": "not-run",
                                             "detail": "expected the test to run; found it skipped after udun failed"}
            continue
        perturbed = "perturb" in test
        job = out / "games" / test["name"]
        rc, built = run_test(test, job, game, harness, image, perturbed, muted)
        control = load_record(records / test["control"])
        found, v, missing = {}, None, []
        if built:
            try:
                run = load_record(built)
            except (OSError, ValueError) as e:
                v = {"name": test["name"], "status": "invalid", "game_exit": rc,
                     "detail": f"expected valid JSON without duplicate keys; found {type(e).__name__}: {e}"}
            else:
                ident, missing = record_problems(test, run, image_sha, receipt.get("kind"), perturbed)
                if ident:
                    v = {"name": test["name"], "status": "invalid", "game_exit": rc,
                         "detail": "expected the record of this image and scenario; found: " + "; ".join(ident)}
                else:
                    until = expected_scenario(test, False)["until_frame"]
                    found = crc_compare(control, run, test["until"]) if test["kind"] == "record" \
                        else reload_compare(control, run, until=until)
        v = v or judge_test(test, found, rc, {"rc": rc})
        if v["status"] == "pass" and missing:          # every frame and a clean outcome, or it proves nothing
            v = dict(v, status="crash", detail="expected a complete run; found: " + "; ".join(missing))
        report["tests"][test["name"]] = v
        print(f"{test['name']}: {v['status']} - {v['detail']}", flush=True)
        if test["name"] == "udun" and v["status"] != "pass":
            stop = True
    ok = [t["name"] for t in want if (report["tests"].get(t["name"]) or {}).get("status") == "pass"]
    report["passed"] = len(ok) == len(want) and set(report["tests"]) == set(report["requested"])
    write_atomic(out / "play.json", json.dumps(report, indent=1) + "\n")
    print(f"play: {len(ok)} of {len(want)} requested tests passed")
    return 0 if report["passed"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("shards")
    s.add_argument("out")
    s.add_argument("--run")
    s.add_argument("--expected", type=int, help="shard count (default: SHARDS in .github/workflows/nightly.yml)")
    s = sub.add_parser("build-index")
    s.add_argument("ref")
    s.add_argument("--from-legacy-pkl", action="store_true",
                   help="convert REF/index.pkl instead of reading the objects (only a pickle you built yourself)")
    s.add_argument("--no-manifest", action="store_true")
    s = sub.add_parser("link")
    s.add_argument("shards")
    s.add_argument("ref")
    s.add_argument("out")
    s.add_argument("--inputs", help="planner inputs (default REF/../inputs)")
    s.add_argument("--wine-prefix", help="a Wine prefix for link.exe (Linux)")
    s.add_argument("--allow-legacy-pkl", action="store_true", help="read REF/index.pkl of a base you built yourself")
    s.add_argument("--no-verify-ref", action="store_true", help="skip checking REF against its MANIFEST.sha256")
    s = sub.add_parser("play")
    s.add_argument("out")
    s.add_argument("--game-dir", required=True)
    s.add_argument("--harness", required=True, help=f"an Open-BFME-2 checkout at {HARNESS_REV[:10]}")
    s.add_argument("--records", required=True, help="the original's records: udun-1000.json, ...")
    s.add_argument("--tests", help="comma-separated names from checks.TESTS (default: all)")
    s.add_argument("--any-harness", action="store_true", help="run a harness at another revision")
    s.add_argument("--audio", action="store_true",
                   help="play with the game's sound (default: every volume 0 in the sandbox profile only)")
    a = ap.parse_args(argv)
    return {"shards": cmd_shards, "build-index": cmd_build_index, "link": cmd_link, "play": cmd_play}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
