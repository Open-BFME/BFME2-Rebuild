"""Nightly stage 1: compile every source file of the checked-out main commit with the sealed compiler.

  python3 -B ci/nightly/compile_main.py SHARD SHARDS OUT_DIR
  python3 -B ci/nightly/compile_main.py --self-check      (start-up only: imports, checkout, baseline; no compiler)

Runs on the compiler image. Reuses the pull request check's own sealed-compiler audit, native compile commands and
per-file judge (ci/managed-check, ci/managed-nt2) by import, so a nightly verdict is the same verdict a pull request
gets. This shard takes the files whose position in the size-balanced assignment equals SHARD.

The source projection (every file under src/ and include/, packed for the compiler) is the same for every batch of a
run, so it is built once per runner and reused, not rebuilt for each batch of 8 files. Each batch logs its compiler
and comparison seconds separately. The sealed compiler takes one request at a time on this image.
Each shard also reuses up to 160 MiB of configuration data read from its pinned commit: the three ledger files
under config/ are written once per shard process into a read-only folder and hard-linked into every batch, and the
judge parses and verifies them once per process, not once per batch (share_config below).

Writes OUT_DIR/judge.jsonl (one judge result per file: functions, matches, rows, errors), OUT_DIR/obj/ (the
compiled objects with their compile receipts) and OUT_DIR/shard.json. All come from public source only.
Each judge.jsonl row keeps the address and verdict of a function and, where the judge gave them, its percent and
proof fields; shard.json names the checker. The state parity check (ci/state/parity.py) reads both.

Each judge.jsonl line also records what the measured file was compiled from: `blob` (its Git blob id at the pinned
commit, all read with one batched `ls-tree -rz`), `header_deps_sha256` (SHA-256 of the sorted [path, checksum] pairs
of the headers the compiler read, each path relative to the batch folder, or sealed/<name> for a header of the
sealed toolchain, the same normalization as ci/managed-state/state_evidence.py) and `compile_profile` (SHA-256 of the
portable flags and environment the file was compiled with). A field the run could not measure is null, never
guessed. link_census.py digests these rows into the measured roster of emission-forcers.json.

Roster: the nightly compiles every src/**/*.c and *.cpp, whatever the case of the extension, so it measures one
file more than the state branch: uppercase TARGA.CPP is nightly-only (3,242 nightly files against 3,241 state
units; the state snapshot takes lowercase extensions only). Nothing here reconciles the two rosters.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from time import monotonic

ROOT = Path(__file__).resolve().parent
CHECK = ROOT.parent / "managed-check"
ENGINE = ROOT.parent / "managed-nt2"
# the same import path the managed check sets up (ci/managed-check/common.py): its own directory first, then the engine
sys.path.insert(0, str(CHECK))
sys.path.insert(1, str(ENGINE))

from common import shard_repository  # noqa: E402
from plan_shards import assign, source_files  # noqa: E402

BATCH = 8


def cpu_times():
    """(busy, steal, total) jiffies from /proc/stat, or None where it does not exist."""
    try:
        f = [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:]]
    except (OSError, ValueError, IndexError):
        return None
    steal = f[7] if len(f) > 7 else 0
    idle = f[3] + (f[4] if len(f) > 4 else 0)
    return sum(f) - idle - steal, steal, sum(f)


def host_facts(before, after):
    """CPU count, model and the share of CPU time the hypervisor took (steal) while this shard ran."""
    model = ""
    try:
        model = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                      if line.startswith("model name")), "")
    except OSError:
        pass
    out = {"cpus": os.cpu_count(), "cpu_model": model[:80]}
    if before and after and after[2] > before[2]:
        total = after[2] - before[2]
        out.update(busy_pct=round(100 * (after[0] - before[0]) / total, 1),
                   steal_pct=round(100 * (after[1] - before[1]) / total, 1))
    return out


def fail(expected, found):
    print(f"nightly compile: expected {expected}; found {found}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def memoize_projection(measure_mod, compare_mod):
    """Build the source projection and its packed form once per process (same commit for every batch)."""
    built, packed = {}, {}
    original_projection, original_pack = measure_mod.projection, measure_mod.pack_sources

    def projection(git, revision):
        key = (str(git.path), revision)
        if key not in built:
            built[key] = original_projection(git, revision)
        return built[key]

    def pack_sources(files):
        key = id(files)
        if key not in packed or packed[key][0] is not files:
            packed[key] = (files, original_pack(files))
        return packed[key][1]

    measure_mod.projection = projection
    measure_mod.pack_sources = pack_sources
    return built


def share_config(measure_mod, judge, store, names):
    """Write each ledger file under config/ once per process and hard-link it into every batch.

    Every batch of a shard judges against the same commit, so its config/<name> blobs are the same bytes. The check
    engine writes them into each batch folder (measure.data_entry), then reads and hashes them again to find its
    cached ledger and parsed documents. Here the first request writes the blob once, through the engine's own
    data_entry, into `store` (read-only); every batch gets a hard link to that one file. A batch file is trusted
    without re-reading only while it is that same file (device and inode) with the size and modification time
    recorded when it was written; any other file takes the engine's unchanged path. The first batch still goes
    through the engine's full check of the three files against the pinned commit (judge.ledger), and the ledger
    and documents it returns are the ones later batches receive, as the engine's own caches already did after
    hashing. Returns the counters the shard summary reports."""
    for name in ("_config_read", "ledger"):
        if not callable(getattr(judge, name, None)):
            fail(f"the judge's {name} to exist for the shared configuration", "none")
    wanted = {"config/" + name for name in names}
    shared, files, ledgers = {}, {}, {}
    stats = {"written": 0, "linked": 0, "copied": 0, "ledger_loads": 0, "ledger_reused": 0,
             "documents_read": 0, "documents_reused": 0}
    original_entry, original_read, original_ledger = measure_mod.data_entry, judge._config_read, judge.ledger

    def known(path):
        """The record of the shared file `path` is a hard link to, or None for any other file."""
        try:
            st = os.stat(path)
        except OSError:
            return None
        entry = files.get((st.st_dev, st.st_ino))
        if entry is None or entry["size"] != st.st_size or entry["mtime_ns"] != st.st_mtime_ns:
            return None
        return entry

    def data_entry(git, rev, name, root, **options):
        if name not in wanted or options:
            return original_entry(git, rev, name, root, **options)
        key = (rev, name)
        if key not in shared:
            home = store / str(len(shared))
            original_entry(git, rev, name, home)
            source = home / name
            os.chmod(source, 0o444)
            st = os.stat(source)
            files[(st.st_dev, st.st_ino)] = {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "document": None}
            shared[key] = source
            stats["written"] += 1
        target = Path(root) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            if os.path.lexists(target):
                target.unlink()
            os.link(shared[key], target)
            stats["linked"] += 1
        except OSError:
            original_entry(git, rev, name, root)
            stats["copied"] += 1

    def config_read(path, payload=None):
        entry = known(path)
        if entry is None:
            return original_read(path, payload=payload)
        if entry["document"] is None:
            entry["document"] = original_read(path, payload=payload)
            stats["documents_read"] += 1
        else:
            stats["documents_reused"] += 1
        return entry["document"]

    def ledger(job, verified_blobs=None):
        entries = [known(Path(job) / "config" / name) for name in names]
        key = tuple(id(entry) for entry in entries) if verified_blobs is None and all(entries) else None
        if key is not None and key in ledgers:
            stats["ledger_reused"] += 1
            return ledgers[key]
        loaded = original_ledger(job, verified_blobs=verified_blobs)
        stats["ledger_loads"] += 1
        if key is not None:
            ledgers[key] = loaded
        return loaded

    measure_mod.data_entry = data_entry
    judge._config_read = config_read
    judge.ledger = ledger
    return stats


def judge_row(row):
    """What judge.jsonl keeps of one function row: address, verdict and, when the judge gave them, the percent and
    the proof fields the state branch records (ci/managed-state/state_snapshot.compact reads the same four)."""
    keep = {"rva": row.get("rva"), "status": row.get("status")}
    for field in ("pct", "credited", "proof"):
        if field in row:
            keep[field] = row[field]
    return keep


def canonical_sha256(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def blob_ids(checkout, sha):
    """{path: blob id} of every file under src/ at `sha`, from one `ls-tree -rz`."""
    raw = checkout.run("ls-tree", "-rz", sha, "--", "src").stdout
    out = {}
    for entry in raw.rstrip(b"\0").split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            _, kind, oid = meta.split()
            if kind == b"blob":
                out[path.decode("utf-8")] = oid.decode("ascii")
    return out


def header_dependencies(receipt, job):
    """SHA-256 of the headers a compile receipt says the compiler read, as sorted [path, checksum] pairs with each
    path relative to the batch folder `job` (sealed/<name> outside it); None without a readable receipt."""
    try:
        headers = json.loads(Path(receipt).read_text()).get("headers")
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(headers, dict) or not all(isinstance(v, str) for v in headers.values()):
        return None
    job = Path(job)
    pairs = []
    for path, checksum in headers.items():
        p = Path(path)
        try:
            rel = p.relative_to(job).as_posix()
        except ValueError:
            rel = "sealed/" + p.name
        pairs.append([rel, checksum])
    return canonical_sha256(sorted(pairs))


def compile_profile(command):
    """SHA-256 of the portable flags and environment of one compile command; None when the command lacks them."""
    if not isinstance(command.get("flags"), list) or not isinstance(command.get("env"), dict):
        return None
    return canonical_sha256({"flags": command["flags"], "env": command["env"]})


def prepare():
    """Everything a shard does before it first calls the sealed compiler: imports, the projection hook, the checkout
    and baseline checks. Returns the modules and values the compile loop uses."""
    sha = os.environ.get("GITHUB_SHA", "")
    try:
        from common import PIN
        import compare as compare_mod
        from compare import native_commands, protected_judge
        from gitrepo import Git
        import measure as measure_mod
        from measure import audit, pin
        from wide import measure_batch
    except ImportError as e:
        fail("the managed check modules importable from ci/managed-check and ci/managed-nt2", repr(e))
    for name in ("projection", "pack_sources", "data_entry"):
        if not callable(getattr(measure_mod, name, None)):
            fail(f"measure.{name} to exist for the projection hook", "none")
    built = memoize_projection(measure_mod, compare_mod)
    checkout = Git(Path.cwd() / ".git")
    head = checkout.rev("HEAD")
    if head != sha:
        fail(f"the checkout at the workflow commit {sha}", f"HEAD {head}")
    baseline = (Path.cwd() / "baseline/game.dat").resolve(strict=True)
    try:
        pin(baseline, PIN["baseline_sha256"])
    except ValueError:
        fail(f"baseline/game.dat with SHA-256 {PIN['baseline_sha256']}", "a different file")
    return dict(sha=sha, PIN=PIN, native_commands=native_commands, protected_judge=protected_judge, Git=Git,
                audit=audit, measure_batch=measure_batch, config=measure_mod.CONFIG, built=built,
                measure=measure_mod,
                checkout=checkout, baseline=baseline)


def self_check():
    """The shard start-up without the sealed compiler: proves the layout before any compile job is spent."""
    p = prepare()
    sizes = source_files(p["Git"](Path.cwd() / ".git"), p["sha"])
    if not sizes:
        fail("source files under src/ at the checked-out commit", "none")
    print(f"nightly compile self-check: imports, projection hook, checkout {p['sha'][:12]}, baseline and "
          f"{len(sizes)} source files are in place.", flush=True)


def compile_files(files, out, label):
    """Compile and judge `files` (sorted TU paths) into out/; returns counts and batch seconds."""
    p = prepare()
    sha, PIN, Git = p["sha"], p["PIN"], p["Git"]
    native_commands, protected_judge, measure_batch = p["native_commands"], p["protected_judge"], p["measure_batch"]
    built, checkout, baseline = p["built"], p["checkout"], p["baseline"]
    tools = p["audit"](PIN)
    out.mkdir(parents=True, exist_ok=True)
    (out / "obj").mkdir(exist_ok=True)
    counts = {"files": len(files), "compiled": 0, "compile_errors": 0, "fully_matching": 0}
    batch_seconds = []
    split = {"compile": 0.0, "compare": 0.0}
    with tempfile.TemporaryDirectory(prefix="bfme-nightly-") as name, open(out / "judge.jsonl", "w") as log:
        work = Path(name)
        git = shard_repository(Git, work / "source.git", sha, p["config"])
        (git.path / "objects/info/alternates").write_text(str((checkout.path / "objects").resolve(strict=True)) + "\n")
        git.run("update-ref", "refs/heads/main", sha)
        judge = protected_judge(work / "home", tools, baseline)
        judge.BARE = git.path
        shared = share_config(p["measure"], judge, work / "config-once", p["config"])
        commands = native_commands(git, judge, sha, files, tools)
        blobs = blob_ids(checkout, sha)
        profiles = {c["tu"]: compile_profile(c) for c in commands}
        for begin in range(0, len(commands), BATCH):
            batch = commands[begin:begin + BATCH]
            names = [c["tu"] for c in batch]
            plan = dict(PIN, historical_base=sha, historical_head=sha, request_paths=names,
                        compile={"head": batch}, changed_paths=[])
            job = work / f"batch-{begin}"
            t0 = monotonic()
            spans = {}
            results = measure_batch(git, judge, "head", plan, tools, job, timing=spans)
            if list(results) != names:
                fail(f"a judge result for each of {len(names)} files", f"{len(results)} results")
            for tu in names:
                res = dict(results[tu], tu=tu)
                obj = job / "obj" / (tu.replace("/", "_") + ".obj")
                deps = header_dependencies(obj.with_suffix(".obj.compile.json"), job) if obj.is_file() else None
                if obj.is_file():
                    counts["compiled"] += 1
                    for suffix in (".obj", ".obj.compile.json"):
                        shutil.copyfile(obj.with_suffix(suffix), out / "obj" / obj.with_suffix(suffix).name)
                else:
                    counts["compile_errors"] += 1
                if res.get("functions") and res.get("function_match") == res.get("functions"):
                    counts["fully_matching"] += 1
                keep = {k: res.get(k) for k in ("tu", "functions", "function_match", "object_verified", "gates", "error")}
                keep["rows"] = [judge_row(r) for r in res.get("rows", [])]
                keep.update(blob=blobs.get(tu), header_deps_sha256=deps, compile_profile=profiles.get(tu))
                log.write(json.dumps(keep, sort_keys=True) + "\n")
            shutil.rmtree(job, ignore_errors=True)
            batch_seconds.append(round(monotonic() - t0, 1))
            for stage in ("compile", "compare"):
                split[stage] += spans.get(stage, 0.0)
            print(f"Nightly {label}: batch {begin // BATCH + 1}, {len(names)} files, {batch_seconds[-1]:.1f} s "
                  f"(compiler {spans.get('compile', 0.0):.1f} s, comparison {spans.get('compare', 0.0):.1f} s).", flush=True)
    counts["projections_built"] = len(built)
    counts["config"] = shared
    counts["checker"] = PIN.get("checker")
    counts["row_detail"] = True
    counts["compiler_s"] = round(split["compile"], 1)
    counts["comparison_s"] = round(split["compare"], 1)
    return counts, batch_seconds


def main(shard, shards, out):
    shard, shards, out = int(shard), int(shards), Path(out)
    sha = os.environ.get("GITHUB_SHA", "")
    started = monotonic()
    cpu0 = cpu_times()
    from gitrepo import Git
    sizes = source_files(Git(Path.cwd() / ".git"), sha)
    mine = assign(sizes, shards)[shard]
    print(f"Nightly shard {shard + 1} of {shards}: {len(mine)} of {len(sizes)} source files.", flush=True)
    counts, batch_seconds = compile_files(mine, out, f"shard {shard + 1}")
    counts["seconds"] = round(monotonic() - started, 1)
    ordered = sorted(batch_seconds)
    counts["batch_median_s"] = ordered[len(ordered) // 2] if ordered else None
    counts["host"] = host_facts(cpu0, cpu_times())
    (out / "shard.json").write_text(json.dumps(dict(counts, shard=shard, shards=shards, sha=sha), sort_keys=True) + "\n")
    print("Nightly shard summary: " + json.dumps(counts, sort_keys=True), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-check"]:
        self_check()
    elif len(sys.argv) == 4:
        main(*sys.argv[1:])
    else:
        fail("arguments SHARD SHARDS OUT_DIR, or --self-check", " ".join(sys.argv[1:]) or "none")
