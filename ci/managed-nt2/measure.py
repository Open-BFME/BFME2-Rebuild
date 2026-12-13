"""Recompile and judge both sides of the exact private nt2 canary in a Boat job."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic
import time

from gitrepo import Git
from pool_compare import projection, TrustedPaths
from pool_protocol import MAX_OBJECT, check_object, contributed_source_problem, decode, digest, pack_sources

ROOT = Path(__file__).resolve().parent
JUDGE_ROOT = ROOT.parents[1] / "tools" / "judge"
SEALED = Path("/opt/boat-compiler")
ENTRY = Path("/usr/local/libexec/bfme2-compiler/run")
ENTRY_SHA = "3c5253ceace321aa6855d5f313a951f2db79ab00cbb06bcd78c0c80d08fa7630"
PROBE_SHA = "88888c03f6f12eedd455273f0cd131ef7637dba66f83503bf29ed89544b208ab"
COMPILER = "2ecf86a3edfd3deae498e08298e210e984537ce9e11759930561e43f40bd2515"
MAX_REPLY = 96 * 1024**2
CONFIG = ("map.json", "symbols.json", "header_manifest.json")


def file_hash(path):
    with Path(path).open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def pin(path, expected):
    if not path.is_file() or file_hash(path) != expected:
        raise ValueError("A protected compiler or comparison input differs from its approved digest.")


def request(operation, payload=b"", limit=MAX_REPLY):
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        ran = subprocess.run(["/usr/bin/prlimit", f"--fsize={limit}:{limit}", "--",
                              "/usr/bin/sudo", "-n", "--", str(ENTRY), operation], input=payload,
                             stdout=output, stderr=errors, close_fds=True, timeout=480,
                             env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}, check=False)
        output.seek(0)
        raw = output.read(limit + 1)
        if ran.returncode or not 0 < len(raw) <= limit:
            raise RuntimeError("The sealed compiler job was unavailable.")
    return json.loads(raw)


def audit(plan):
    pin(ENTRY, ENTRY_SHA)
    pin(ENTRY.with_name("managed_probe.py"), PROBE_SHA)
    pin(SEALED / "worker.json", plan["profile_sha256"])
    pin(SEALED / "image-inventory.json", plan["image_sha256"])
    proof = request("probe", limit=65536)
    fields = ("private_paths_absent", "private_mounts_absent", "credential_environment_absent",
              "network_sockets_denied", "network_namespace_private", "unprivileged_compiler",
              "no_inherited_network_descriptors", "no_new_privileges")
    if (proof["profile"] != plan["profile_sha256"] or proof["compiler_sha256"] != COMPILER
            or proof["image_inventory_verified"] is not True
            or any(proof["checks"].get(key) is not True for key in fields)):
        raise ValueError("The compiler process did not prove the required isolation.")
    return json.loads((SEALED / "worker.json").read_bytes())["roots"]


def setup_home(home, tools, baseline):
    runner = home / "bfme2-runner/repo"
    runner.mkdir(parents=True)
    (runner / "tools").symlink_to(JUDGE_ROOT / "runner-tools")
    install = runner / "baselines/bfme2/workshop-vanilla-1.06/files"
    install.mkdir(parents=True)
    (install / "game.dat").symlink_to(baseline)
    gen = home / "pilot/gen"
    (gen / "wine/dosdevices").mkdir(parents=True)
    (gen / "wine/dosdevices/z:").symlink_to("/")
    links = {"stlport45": runner / "vendor/stlport", "stlport46": runner / "vendor/stlport-4.6",
             "dx": runner / "vendor/dxsdk-aug2005/Include",
             "allocator": runner / "reference/shims/bfmealloc_alloconly",
             "overlay": gen / "build/stlport46"}
    for label, path in links.items():
        if label in tools:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(tools[label])
    os.environ.update(
        HOME=str(home),
        VC71_ROOT=str(tools["vc"]),
        PILOT_REMOTE="0",
        BFME_JUDGE_RUNNER=str(runner),
        BFME_JUDGE_STATE=str(gen),
        BFME_JUDGE_WINEPREFIX=str(gen / "wine"),
        BFME_JUDGE_RETAIL=str(baseline),
        BFME_JUDGE_REPO=str(home / "pilot/next2.git"),
        BFME_JUDGE_DEMANGLER=str(JUDGE_ROOT / "bin/demangle"),
    )
    sys.path.insert(0, str(JUDGE_ROOT / "bin"))
    import judge
    judge.build.EXE = baseline
    return judge


def data_entry(git, rev, name, root, *, max_size=128 * 1024**2):
    oid = f"{rev}:{name}"
    if int(git.value("cat-file", "-s", oid)) > max_size:
        raise ValueError("A protected ledger blob exceeds its cap.")
    data = git.run("cat-file", "blob", oid).stdout
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def compile_workers(count):
    """Number of concurrent isolated sealed-compiler RPCs for this host."""
    raw = os.environ.get("BFME_COMPILE_WORKERS", "").strip()
    if raw.isdigit():
        cap = max(1, min(int(raw), 4))
    else:
        cap = max(1, min(os.cpu_count() or 2, 4))
    return max(1, min(count, cap))


def prepare_compile_side(git, side, plan):
    """Validate and pack one side's compile request on the main thread."""
    base = plan["historical_base"]
    sha = plan["historical_" + side]
    sources, hashes = projection(git, sha)
    rows = plan["compile"][side]
    if [row["tu"] for row in rows] != plan["request_paths"] or len(rows) > 8:
        raise ValueError("The exact paired compiler plan changed.")
    if any(row["source"] != hashes.get(row["tu"]) for row in rows):
        raise ValueError("The TU source differs from the exact recorded native plan.")
    if side == "head":
        changes = git.changes(base, sha)
        if sorted(change.path for change in changes) != plan["changed_paths"]:
            raise ValueError("The canary's changed paths drifted.")
        for change in changes:
            if change.mode != "000000" and contributed_source_problem(decode(sources[change.path], 1024**2)):
                raise ValueError("The canary violated compiler source-input policy.")
    packed = pack_sources(sources)
    return sources, hashes, rows, packed


def make_compile_wire(profile_sha256, packed_sources, rows):
    wire = json.dumps({"version": 1, "profile": profile_sha256,
                       "source": packed_sources, "plan": rows},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    if len(wire) > 92 * 1024**2:
        raise ValueError("The compiler input is too large.")
    return wire


RPC_ATTEMPTS = 3
RPC_BACKOFF_S = (2.0, 4.0)


def execute_compile_rpc(profile_sha256, packed_sources, rows):
    """Run one isolated sealed-compiler RPC and verify its exact reply envelope."""
    wire = make_compile_wire(profile_sha256, packed_sources, rows)
    for attempt in range(RPC_ATTEMPTS):
        try:
            reply = request("compile", wire)
            break
        except RuntimeError as exc:
            if str(exc) != "The sealed compiler job was unavailable." or attempt + 1 >= RPC_ATTEMPTS:
                raise
            time.sleep(RPC_BACKOFF_S[min(attempt, len(RPC_BACKOFF_S) - 1)])
    if (reply["version"] != 1 or reply["request"] != digest(wire)
            or reply["profile"] != profile_sha256 or len(reply["results"]) != len(rows)):
        raise ValueError("The compiler response is incompatible with the exact source plan.")
    return reply["results"]


def compile_batch_rpc(git, side, plan, *, workers=None):
    """Compile `plan['compile'][side]` using up to `workers` concurrent sealed RPCs."""
    sources, hashes, rows, packed = prepare_compile_side(git, side, plan)
    profile = plan["profile_sha256"]
    width = compile_workers(len(rows)) if workers is None else max(1, min(len(rows), int(workers)))
    started = monotonic()
    if width <= 1 or len(rows) <= 1:
        results = execute_compile_rpc(profile, packed, rows)
    else:
        indexed_chunks = [[(i, rows[i]) for i in range(slot, len(rows), width)] for slot in range(width)]
        indexed_chunks = [chunk for chunk in indexed_chunks if chunk]
        assembled = [None] * len(rows)
        with ThreadPoolExecutor(max_workers=len(indexed_chunks)) as pool:
            futures = [
                (chunk, pool.submit(execute_compile_rpc, profile, packed, [row for _, row in chunk]))
                for chunk in indexed_chunks
            ]
            for chunk, future in futures:
                chunk_results = future.result()
                for (orig_idx, _), value in zip(chunk, chunk_results, strict=True):
                    assembled[orig_idx] = value
        results = assembled
    return sources, hashes, rows, results, monotonic() - started


def judge_compiled(git, judge, side, plan, tools, job, sources, hashes, rows, results, *,
                   timing=None, compile_seconds=0.0):
    """Verify compiled COFF receipts, stage files into `job`, and judge sequentially."""
    base = plan["historical_base"]
    sha = plan["historical_" + side]
    if timing is not None:
        timing["compile"] = compile_seconds
    receipts = {}
    paths = TrustedPaths(tools, hashes)
    (job / "obj").mkdir(parents=True, exist_ok=True)
    for file in CONFIG:
        data_entry(git, base, "config/" + file, job)
    for want, value in zip(rows, results, strict=True):
        tu = want["tu"]
        if any(want[key] != value[key] for key in ("tu", "source", "contract")):
            raise ValueError("A compiler result changed its input identity.")
        data_entry(git, base, "expected/" + tu[4:] + ".json", job)
        needed = {tu}
        obj = job / "obj" / (tu.replace("/", "_") + ".obj")
        if value["status"] == "compiled":
            object_data = decode(value["artifact"], MAX_OBJECT)
            if check_object(object_data) != value["sha256"]:
                raise ValueError("The COFF does not match its compiler receipt.")
            found = [paths.dependency(row) for row in value["includes"]]
            if len(set(found)) != len(found):
                raise ValueError("The compiler receipt repeated a dependency.")
            needed.update(path for kind, path in found if kind == "source")
            headers = {(job if kind == "source" else Path(tools[kind])) / file for kind, file in found}
            for filename in needed:
                target = job / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(decode(sources[filename], 1024**2))
            obj.write_bytes(object_data)
            obj.with_suffix(".obj.includes.json").write_text(json.dumps(sorted(map(str, headers))))
            obj.with_suffix(".obj.compile.json").write_text(json.dumps(
                {"source_sha256": value["source"], "object_sha256": value["sha256"],
                 "headers": {str(path): file_hash(path) for path in sorted(headers)},
                 "compiler_contract": value["contract"]}))
            receipts[tu] = obj, ""
        elif value["status"] == "error" and isinstance(value["diagnostics"], str) and 0 < len(value["diagnostics"]) <= 2048:
            data_entry(git, sha, tu, job, max_size=1024**2)
            receipts[tu] = None, value["diagnostics"]
        else:
            raise ValueError("The compiler returned an unsupported outcome.")

    def precompiled(work, name):
        obj, error = receipts[name]
        raw = (work / name).read_text(encoding="utf-8-sig", errors="replace")
        return obj, error, judge.effective_source(name, raw)

    judge.compile_tu = precompiled
    started = monotonic()
    try:
        ledger = judge.ledger(job)
        return {tu: judge.judge_tu(job, tu, ledger) for tu in plan["request_paths"]}
    finally:
        if timing is not None:
            timing["compare"] = monotonic() - started


def measure(git, judge, side, plan, tools, job, *, timing=None):
    started = monotonic()
    try:
        sources, hashes, rows, results, compile_s = compile_batch_rpc(git, side, plan)
    except Exception:
        if timing is not None:
            timing["compile"] = monotonic() - started
        raise
    return judge_compiled(git, judge, side, plan, tools, job, sources, hashes, rows, results,
                          timing=timing, compile_seconds=compile_s)

