"""Trusted base-side COFF object cache with full dependency verification."""
import gzip
import json
import os
from pathlib import Path
import re
import time
import zlib

from common import HEX64, digest, encoded
from engine.gen.compiler_inputs import fold_name, literal_includes_only, receipt_agrees, volatile_reason
import measure as canary_measure
from measure import data_entry, file_hash
from pool_compare import projection
from pool_protocol import MAX_OBJECT, check_object, decode, encode

SCHEMA = 5  # Bind computed and short-name includes to every projected name.
CONFIG = None  # None -> read canary_measure.CONFIG dynamically (honors asm_allowlist.json)
MAX_CACHE_BYTES = 256 * 1024 * 1024
MAX_ENTRY_BYTES = 8 * 1024 * 1024


def _basename(path):
    return fold_name(path.replace("\\", "/").rsplit("/", 1)[-1])


def basename_index(hashes):
    """Map casefolded basename -> list of exact projection paths."""
    index = {}
    for path in hashes:
        index.setdefault(_basename(path), []).append(path)
    return index


def _dep_basenames(tu, source_deps, sealed_deps):
    """Casefolded basenames of the TU and every recorded source or sealed dependency."""
    names = {_basename(tu)}
    for rel_path, _ in source_deps:
        names.add(_basename(rel_path))
    for _, rel_path, _ in sealed_deps:
        names.add(_basename(rel_path))
    return names


def path_set_digest(hashes, basenames=None, *, index=None):
    """Digest of base projection paths that could shadow this TU's includes.

    When `basenames` is provided (casefolded basenames of the TU and every
    recorded source/sealed dependency), hashes only the sorted base paths
    sharing one of those basenames. Any added, renamed, or removed file on base
    with a matching basename (in any directory or casing) changes this digest,
    while unrelated Draft header additions/deletions leave other TUs cached.
    """
    if basenames is None:
        return digest(encoded(sorted(hashes)))
    if index is not None:
        selected = sorted(path for name in basenames for path in index.get(name, ()))
    else:
        selected = sorted(path for path in hashes if _basename(path) in basenames)
    return digest(encoded(selected))


def entry_key(row, plan):
    return digest(encoded([
        "bfme-base-obj-v1",
        row["tu"],
        row["source"],
        row["contract"],
        plan["profile_sha256"],
        plan["image_sha256"],
    ]))


def blob_info(git, revision, paths):
    """Read ordered blob identities and sizes from one exact revision."""
    if not paths:
        return {}
    query = "".join(f"{revision}:{path}\n" for path in paths).encode("ascii")
    if query.count(b"\n") != len(paths) or b"\0" in query or b"\r" in query:
        raise ValueError("Invalid batch object name.")
    response = git.run("cat-file", "--batch-check", data=query, check=False)
    lines = response.stdout.splitlines()
    if response.returncode or len(lines) != len(paths):
        return {}
    found = {}
    for path, line in zip(paths, lines, strict=True):
        match = re.fullmatch(rb"([0-9a-f]{40}) blob ([0-9]+)", line)
        if match:
            found[path] = (match[1].decode("ascii"), int(match[2]))
    return found


def _judge_keys(git, plan, tus, config_files):
    """Share only the config lookup. Each judgment still binds its own expected blob."""
    checker = plan.get("checker")
    baseline = plan.get("baseline_sha256")
    base = plan.get("historical_base")
    if git is None or not checker or not baseline or not base or not tus:
        return {}
    config = ["config/" + name for name in sorted(config_files)]
    expected = {tu: "expected/" + tu[4:] + ".json" for tu in tus}
    blobs = blob_info(git, base, [*config, *expected.values()])
    if any(ref not in blobs for ref in config):
        return {}
    shared = {ref: blobs[ref][0] for ref in config}
    return {tu: digest(encoded(["bfme-base-judge-v1", checker, baseline, {**shared, ref: blobs[ref][0]}]))
            for tu, ref in expected.items() if ref in blobs}


def judge_key(git, plan, tu, config_files=None):
    files = canary_measure.CONFIG if config_files is None else config_files
    return _judge_keys(git, plan, [tu], files).get(tu)


def _entry_path(cache_dir, key):
    return Path(cache_dir) / key[:2] / f"{key}.json.gz"


def _read_gzip_bounded(path, limit=MAX_ENTRY_BYTES):
    with gzip.open(path, "rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Cached object entry exceeded its size limit.")
    return json.loads(data.decode("ascii"))


def _verify_sealed_dep(tools, role, rel_path, expected_sha):
    if role not in tools or not isinstance(rel_path, str) or not rel_path or Path(rel_path).is_absolute():
        return None
    root = Path(tools[role]).resolve(strict=True)
    target = (root / rel_path).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file():
        return None
    if file_hash(target) != expected_sha:
        return None
    return target


def verify_hit(cache_dir, row, plan, sources, hashes, tools, *, expected_judge_key=None, index=None):
    """Verify one cached base TU without mutating `job`. Returns hit dict or None."""
    if hashes.get(row["tu"]) != row["source"] or row["tu"] not in sources:
        return None
    key = entry_key(row, plan)
    path = _entry_path(cache_dir, key)
    if not path.is_file():
        return None
    try:
        entry = _read_gzip_bounded(path)
        if (not isinstance(entry, dict) or entry.get("version") != SCHEMA
                or entry.get("key") != key or entry.get("tu") != row["tu"]
                or entry.get("source") != row["source"] or entry.get("contract") != row["contract"]
                or entry.get("profile") != plan["profile_sha256"]
                or entry.get("image") != plan["image_sha256"]):
            return None
        obj_sha = entry.get("object_sha256")
        if not isinstance(obj_sha, str) or not HEX64.fullmatch(obj_sha):
            return None
        source_deps = entry.get("source_deps")
        sealed_deps = entry.get("sealed_deps")
        if not isinstance(source_deps, list) or not isinstance(sealed_deps, list):
            return None
        verified_source = []
        for item in source_deps:
            if not (isinstance(item, list) and len(item) == 2 and all(isinstance(x, str) for x in item)):
                return None
            rel_path, dep_sha = item
            if hashes.get(rel_path) != dep_sha or rel_path not in sources:
                return None
            verified_source.append((rel_path, dep_sha))
        verified_sealed = []
        for item in sealed_deps:
            if not (isinstance(item, list) and len(item) == 3 and all(isinstance(x, str) for x in item)):
                return None
            role, rel_path, dep_sha = item
            target = _verify_sealed_dep(tools, role, rel_path, dep_sha)
            if target is None:
                return None
            verified_sealed.append((target, dep_sha))
        if type(entry.get("literal_includes")) is not bool:
            return None
        dep_names = (_dep_basenames(row["tu"], source_deps, sealed_deps)
                     if entry["literal_includes"] else None)
        if entry.get("path_set_sha") != path_set_digest(hashes, dep_names, index=index):
            return None
        obj_bytes = decode(entry.get("object_b64"), MAX_OBJECT)
        if check_object(obj_bytes) != obj_sha:
            return None
        cached_outcome = None
        if (expected_judge_key and entry.get("judge_key") == expected_judge_key
                and isinstance(entry.get("outcome"), dict)
                and isinstance(entry["outcome"].get("rows"), list)
                and isinstance(entry["outcome"].get("gates"), list)
                and isinstance(entry["outcome"].get("object_verified"), bool)
                and not entry["outcome"].get("error")):
            cached_outcome = entry["outcome"]
    except (OSError, ValueError, TypeError, KeyError, EOFError, zlib.error):
        return None
    return {
        "cache_path": path,
        "row": row,
        "object_sha256": obj_sha,
        "object_bytes": obj_bytes,
        "verified_source": verified_source,
        "verified_sealed": verified_sealed,
        "outcome": cached_outcome,
    }


def materialize_hit(hit, sources, job):
    """Write a verified hit into `job` matching `measure.measure()` layout."""
    tu = hit["row"]["tu"]
    return _materialize_hits({tu: hit}, sources, job)[tu]


def _materialize_hits(hits, sources, job):
    """Stage the union of verified project files once, keeping per-object receipts separate."""
    needed = set(hits)
    needed.update(path for hit in hits.values() for path, _ in hit["verified_source"])
    paths = {}
    for filename in needed:
        target = job / filename
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(decode(sources[filename], 1024**2))
        paths[filename] = str(target)
    obj_dir = job / "obj"
    obj_dir.mkdir(parents=True, exist_ok=True)
    return {tu: _materialize_object(hit, paths, obj_dir) for tu, hit in hits.items()}


def _materialize_object(hit, paths, obj_dir):
    try:
        os.utime(hit["cache_path"], None)
    except OSError:
        pass
    row = hit["row"]
    tu = row["tu"]
    obj = obj_dir / (tu.replace("/", "_") + ".obj")
    obj.write_bytes(hit["object_bytes"])
    headers_map = {paths[rel_path]: dep_sha for rel_path, dep_sha in hit["verified_source"]}
    for target, dep_sha in hit["verified_sealed"]:
        headers_map[str(target)] = dep_sha
    obj.with_suffix(".obj.includes.json").write_text(json.dumps(sorted(headers_map)))
    obj.with_suffix(".obj.compile.json").write_text(json.dumps({
        "source_sha256": row["source"],
        "object_sha256": hit["object_sha256"],
        "headers": dict(sorted(headers_map.items())),
        "compiler_contract": row["contract"],
    }))
    return obj


def prune(cache_dir, max_bytes=MAX_CACHE_BYTES):
    root = Path(cache_dir)
    if not root.is_dir():
        return
    entries, total = [], 0
    for item in root.rglob("*.json.gz"):
        try:
            st = item.stat()
        except OSError:
            continue
        entries.append((st.st_mtime, st.st_size, item))
        total += st.st_size
    if total <= max_bytes:
        return
    entries.sort()
    for _, size, item in entries:
        try:
            item.unlink()
            total -= size
        except OSError:
            pass
        if total <= max_bytes:
            break


def store(cache_dir, row, plan, job, tools, hashes, *, outcome=None, expected_judge_key=None, index=None):
    """Store one freshly compiled base TU into `cache_dir`. Returns True if stored."""
    tu = row["tu"]
    obj = job / "obj" / (tu.replace("/", "_") + ".obj")
    meta_path = obj.with_suffix(".obj.compile.json")
    if not (obj.is_file() and meta_path.is_file()):
        return False
    try:
        meta = json.loads(meta_path.read_text())
        if (not isinstance(meta, dict) or not isinstance(meta.get("headers"), dict)
                or meta.get("source_sha256") != row["source"]
                or meta.get("compiler_contract") != row["contract"]
                or not HEX64.fullmatch(meta.get("object_sha256", ""))):
            return False
        source = (job / tu).read_bytes()
        inputs = [source]
        if (hashes.get(tu) != row["source"] or digest(source) != row["source"]
                or not receipt_agrees(obj, meta["headers"])):
            return False
        obj_bytes = obj.read_bytes()
        if check_object(obj_bytes) != meta["object_sha256"]:
            return False
        resolved_job = job.resolve(strict=True)
        resolved_tools = {role: Path(root).resolve(strict=True) for role, root in tools.items()}
        source_deps, sealed_deps = [], []
        for raw_path, dep_sha in sorted(meta["headers"].items()):
            if not isinstance(dep_sha, str) or not HEX64.fullmatch(dep_sha):
                return False
            candidate = Path(raw_path).resolve(strict=True)
            project = candidate.is_relative_to(resolved_job)
            if project:
                rel = candidate.relative_to(resolved_job).as_posix()
                if hashes.get(rel) != dep_sha:
                    return False
                source_deps.append([rel, dep_sha])
            else:
                for role, root in resolved_tools.items():
                    if candidate.is_relative_to(root):
                        sealed_deps.append([role, candidate.relative_to(root).as_posix(), dep_sha])
                        break
                else:
                    return False
            data = candidate.read_bytes()
            if digest(data) != dep_sha:
                return False
            inputs.append(data)
        if volatile_reason(inputs, encoded(row.get("flags", []))):
            return False
        literal = literal_includes_only(inputs)
        dep_names = _dep_basenames(tu, source_deps, sealed_deps) if literal else None
        key = entry_key(row, plan)
        payload = {
            "version": SCHEMA,
            "key": key,
            "tu": tu,
            "source": row["source"],
            "contract": row["contract"],
            "profile": plan["profile_sha256"],
            "image": plan["image_sha256"],
            "literal_includes": literal,
            "path_set_sha": path_set_digest(hashes, dep_names, index=index),
            "object_sha256": meta["object_sha256"],
            "source_deps": source_deps,
            "sealed_deps": sealed_deps,
            "object_b64": encode(obj_bytes),
        }
        raw_payload = None
        if (expected_judge_key and HEX64.fullmatch(expected_judge_key)
                and isinstance(outcome, dict) and isinstance(outcome.get("rows"), list)
                and isinstance(outcome.get("gates"), list)
                and isinstance(outcome.get("object_verified"), bool)
                and not outcome.get("error")):
            raw_payload = encoded(dict(payload, judge_key=expected_judge_key, outcome=outcome))
        if raw_payload is None or len(raw_payload) > MAX_ENTRY_BYTES:
            raw_payload = encoded(payload)
        if len(raw_payload) > MAX_ENTRY_BYTES:
            return False
        dest = _entry_path(cache_dir, key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(f".tmp.{os.getpid()}")
        with gzip.open(tmp, "wb", compresslevel=4) as stream:
            stream.write(raw_payload)
        os.replace(tmp, dest)
        return True
    except (OSError, ValueError, TypeError, KeyError):
        return False


def plan_base_cache(git, plan, tools, cache_dir, *, index=None):
    """Partition `plan['compile']['base']` into verified cache hits and misses.

    Fails closed: if `cache_dir` is unusable or unreadable, returns `cache_root=None`
    and treats every base TU as a cache miss so normal compilation proceeds.
    """
    base = plan["historical_base"]
    sources, hashes = projection(git, base)
    rows = plan["compile"]["base"]
    try:
        cache_root = Path(cache_dir)
        cache_root.mkdir(parents=True, exist_ok=True)
        if not cache_root.is_dir():
            return None, sources, hashes, {}, list(rows)
    except OSError:
        return None, sources, hashes, {}, list(rows)
    if index is None:
        index = basename_index(hashes)
    cfg_files = canary_measure.CONFIG if CONFIG is None else CONFIG
    keys = _judge_keys(git, plan, [row["tu"] for row in rows], cfg_files)
    hit_payloads, missed_rows = {}, []
    for row in rows:
        jkey = keys.get(row["tu"])
        hit = verify_hit(cache_root, row, plan, sources, hashes, tools, expected_judge_key=jkey, index=index)
        if hit is not None:
            hit_payloads[row["tu"]] = hit
        else:
            missed_rows.append(row)
    return cache_root, sources, hashes, hit_payloads, missed_rows


def finish_base_cache(git, judge, plan, tools, job, cache_root, sources, hashes, hit_payloads,
                      missed_rows, miss_results, *, timing=None, compile_s=0.0, compare_s=0.0,
                      index=None, stats=None):
    """Store newly compiled misses, materialize & judge hits, and return ordered results."""
    base = plan["historical_base"]
    rows = plan["compile"]["base"]
    cfg_files = canary_measure.CONFIG if CONFIG is None else CONFIG
    pending = [row["tu"] for row in missed_rows if not (miss_results.get(row["tu"]) or {}).get("error")]
    pending.extend(tu for tu, hit in hit_payloads.items() if hit.get("outcome") is None)
    keys = _judge_keys(git, plan, pending, cfg_files) if cache_root is not None else {}
    if index is None and pending and cache_root is not None:
        index = basename_index(hashes)
    results = {}
    stored_count = 0
    if missed_rows:
        results.update(miss_results)
        if cache_root is not None:
            for row in missed_rows:
                tu = row["tu"]
                outcome = miss_results.get(tu)
                if not (outcome or {}).get("error"):
                    jkey = keys.get(tu)
                    if store(cache_root, row, plan, job, tools, hashes, outcome=outcome,
                             expected_judge_key=jkey, index=index):
                        stored_count += 1

    judged_hits = 0
    if hit_payloads:
        hit_objs = _materialize_hits(hit_payloads, sources, job)
        unjudged = {}
        for tu, hit in hit_payloads.items():
            if hit.get("outcome") is not None:
                results[tu] = hit["outcome"]
                judged_hits += 1
            else:
                unjudged[tu] = hit_objs[tu]
        if unjudged:
            for file in cfg_files:
                if not (job / "config" / file).is_file():
                    data_entry(git, base, "config/" + file, job)
            for tu in unjudged:
                if not (job / "expected" / (tu[4:] + ".json")).is_file():
                    data_entry(git, base, "expected/" + tu[4:] + ".json", job)

            def precompiled_hit(work, name):
                raw = (work / name).read_text(encoding="utf-8-sig", errors="replace")
                return unjudged[name], "", judge.effective_source(name, raw)

            had_compile_tu = hasattr(judge, "compile_tu")
            prev_compile_tu = getattr(judge, "compile_tu", None)
            judge.compile_tu = precompiled_hit
            started = time.monotonic()
            try:
                ledger = judge.ledger(job)
                ordered_unjudged = [tu for tu in plan["request_paths"] if tu in unjudged]
                if len(ordered_unjudged) >= 2 and os.name == "posix":
                    import compare as _compare
                    results.update(_compare.judge_tus_parallel(judge, job, ordered_unjudged, ledger))
                else:
                    for tu in ordered_unjudged:
                        results[tu] = judge.judge_tu(job, tu, ledger)
            finally:
                if had_compile_tu:
                    judge.compile_tu = prev_compile_tu
                elif hasattr(judge, "compile_tu"):
                    delattr(judge, "compile_tu")
                compare_s += time.monotonic() - started
            # Upgrade object-only hits in place with their verified judge outcome for future runs.
            if cache_root is not None:
                row_by_tu = {row["tu"]: row for row in rows}
                for tu in unjudged:
                    outcome = results.get(tu)
                    if not (outcome or {}).get("error"):
                        jkey = keys.get(tu)
                        if jkey and store(cache_root, row_by_tu[tu], plan, job, tools, hashes,
                                          outcome=outcome, expected_judge_key=jkey, index=index):
                            stored_count += 1

    if cache_root is not None and stored_count > 0:
        prune(cache_root)
        try:
            (cache_root / ".updated").write_text(f"{int(time.time())}\n")
        except OSError:
            pass

    if stats is not None:
        stats["hits"] = stats.get("hits", 0) + len(hit_payloads)
        stats["judged_hits"] = stats.get("judged_hits", 0) + judged_hits
        stats["misses"] = stats.get("misses", 0) + len(missed_rows)
        stats["stored"] = stats.get("stored", 0) + stored_count

    if timing is not None:
        timing["compile"] = compile_s
        timing["compare"] = compare_s
    print(f"Base compile cache: {len(hit_payloads)}/{len(rows)} hits ({judged_hits} judged), {len(missed_rows)} compiled.", flush=True)
    return {tu: results[tu] for tu in plan["request_paths"]}


def measure_base_with_cache(git, judge, plan, tools, job, cache_dir, *, measure_fn, timing=None):
    """Serve verified base TUs from `cache_dir` and compile only cache misses."""
    cache_root, sources, hashes, hit_payloads, missed_rows = plan_base_cache(git, plan, tools, cache_dir)
    compile_s, compare_s = 0.0, 0.0
    miss_results = {}
    if missed_rows:
        miss_plan = dict(
            plan,
            request_paths=[row["tu"] for row in missed_rows],
            compile=dict(plan["compile"], base=missed_rows),
        )
        miss_timing = {} if timing is not None else None
        miss_results = measure_fn(git, judge, "base", miss_plan, tools, job, timing=miss_timing)
        if miss_timing:
            compile_s += miss_timing.get("compile", 0.0)
            compare_s += miss_timing.get("compare", 0.0)
    return finish_base_cache(
        git, judge, plan, tools, job, cache_root, sources, hashes, hit_payloads,
        missed_rows, miss_results, timing=timing, compile_s=compile_s, compare_s=compare_s,
    )
