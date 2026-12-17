"""Protected matrix preparation, per-runner native comparison and receipt join."""
from contextlib import contextmanager
from functools import cache
import os
from pathlib import Path
import re
import sys
import tempfile
from time import monotonic
from types import SimpleNamespace

import base_cache
from common import HEX64, PIN, check_rollout, digest, drift_rollout, encoded, read, validate_binding, write
from compare import difference, make_report, native_commands, protected_judge, native_blockers, emitted_row_pairs, unexpected_symbol_pairs, measure_batch, measure_pair, memoized_projection
from compare import bounded_partials, craft_counts, drift_summary, head_header_texts, object_file, paired_fields
from compare import plan_policy, trusted_tus, tu_scope
from compare import index as indexed_table
from compact_extras import PAIRED_FIELDS, load_witnesses, resolve_compact_extras
from fork_admission import check_policy
from emitted_data import record_pairs
from compact_matrix import craft_total, make_compact, join_compact
from common import shard_repository
from edited_functions import diff_lines
from edited_functions import edited
from finished_index import Owners
from gitrepo import Git
from intake import reconstruct
from managed_matrix import SIDES, assignment, check_native, compiler_receipt, gate_fingerprints, make
from measure import audit, pin
from pool_protocol import safe_diagnostics
from reporting import STATES, numeric, safe_listing
from wide_plan import identity

RUNNERS = 24
BATCH = 8
MAX_SHARD_TUS = 4 * BATCH
MAX_RECEIPT = 4 * 1024**2


def admission(path, *, kinds=("wide",)):
    path = Path(path)
    saved = path / "plan.json"
    plan = validate_binding(read(saved))
    decision = read(path / "decision.json", 4096)
    plan_hash = digest(saved.read_bytes())
    if (decision["kind"] not in kinds or decision["plan"] != plan_hash
            or any(decision[key] != plan[key] for key in ("number", "repo", "base", "head", "tree"))
            or plan["base"] != os.environ["GITHUB_SHA"]):
        raise ValueError("The wide input differs from protected admission.")
    # The decision repeats the plan's drift policy and cleanup class exactly (the rollout: verify_rollout).
    check_policy(decision, plan_policy(plan))
    return plan, plan_hash


def verify_rollout(path, plan):
    """The plan's and decision's rollout must be this run's repository rollout (no mixed or stale generation)."""
    rollout = check_rollout(plan, drift_rollout(os.environ))
    check_rollout(read(Path(path) / "decision.json", 4096), rollout)
    return rollout


@contextmanager
def comparison_inputs(plan):
    baseline = (Path.cwd() / "baseline/game.dat").resolve(strict=True)
    pin(baseline, PIN["baseline_sha256"])
    tools = audit(PIN)
    with tempfile.TemporaryDirectory(prefix="bfme-managed-wide-") as name:
        work = Path(name)
        git = shard_repository(Git, work / "source.git", plan["base"])
        checkout = Git(Path.cwd() / ".git")
        if checkout.rev("HEAD") != plan["base"]:
            raise ValueError("The wide comparison has an unexpected base checkout.")
        alternates = git.path / "objects/info/alternates"
        alternates.write_text(str((checkout.path / "objects").resolve(strict=True)) + "\n")
        git.run("update-ref", "refs/heads/main", plan["base"])
        tip = reconstruct(git, plan)
        judge = protected_judge(work / "home", tools, baseline)
        judge.BARE = git.path
        yield work, git, tip, judge, tools


def choose_runner_count(tu_count, *, max_runners=RUNNERS, target_per_shard=10):
    if not 1 <= max_runners <= 32:
        raise ValueError("Select between 1 and 32 managed wide runners.")
    if not 1 <= target_per_shard <= 32:
        raise ValueError("Select between 1 and 32 translation units per wide shard.")
    # Each shard supports at most 4 recovery groups of 8 TUs (32 TUs).
    min_for_groups = (tu_count + MAX_SHARD_TUS - 1) // MAX_SHARD_TUS
    if max_runners < min_for_groups:
        raise ValueError(f"Select at least {min_for_groups} wide runners for {tu_count} translation units.")
    desired = max(min_for_groups, (tu_count + target_per_shard - 1) // target_per_shard)
    return max(1, min(max_runners, desired, tu_count))


def tu_weights(git, base, tip, paths):
    """Approximate compile cost by source file byte size so LPT sharding avoids stragglers."""
    weights = dict.fromkeys(paths, 0)
    for rev in (base, tip):
        pending = [path for path, size in weights.items() if not size]
        if not pending:
            break
        for path, (_, size) in base_cache.blob_info(git, rev, pending).items():
            weights[path] = size
    return {path: max(1, size) for path, size in weights.items()}


def balanced_chunks(total, max_size=BATCH):
    """Split `total` items into even slices <= `max_size` (e.g. 9 -> [5, 4] instead of [8, 1])."""
    if total <= 0:
        return []
    groups = (total + max_size - 1) // max_size
    base, extra = divmod(total, groups)
    slices, start = [], 0
    for idx in range(groups):
        size = base + (1 if idx < extra else 0)
        slices.append((start, start + size))
        start += size
    return slices


def wide_matrix(plan, commands, weights, runners):
    # Each recovery group starts an interpreter and uploads a checkpoint.
    # If byte balancing gives one runner an extra round, try a tighter
    # limit and keep it only when the total checkpoint count stays flat or falls.
    def checkpoints(document):
        rows = BATCH * len(SIDES)
        return [(len(shard["compile"]) + rows - 1) // rows for shard in document["partition"]["shards"]]

    original = make(plan, commands, limit=runners, weights=weights, max_tus_per_shard=MAX_SHARD_TUS)
    per_round = runners * BATCH
    rounds = (len(plan["request_paths"]) + per_round - 1) // per_round
    counts = checkpoints(original)
    if max(counts) <= rounds:
        return original
    bounded = make(plan, commands, limit=runners, weights=weights, max_tus_per_shard=rounds * BATCH)
    return bounded if sum(checkpoints(bounded)) <= sum(counts) else original


def base_cache_keys(document):
    """Archive lookup hints only. Each restored base object still needs verify_hit."""
    return [identity(sorted(base_cache.entry_key(row, document["pins"])
                            for row in shard["compile"] if row["side"] == SIDES["base"]))
            for shard in document["partition"]["shards"]]


def plan_matrix(source, out):
    plan, _ = admission(source)
    verify_rollout(source, plan)
    with comparison_inputs(plan) as (_, git, tip, judge, tools):
        commands = {side: native_commands(git, judge, rev, plan["request_paths"], tools)
                    for side, rev in (("base", plan["base"]), ("head", tip))}
        weights = tu_weights(git, plan["base"], tip, plan["request_paths"])
    max_runners = int(os.environ.get("MANAGED_WIDE_SHARDS", RUNNERS))
    target_per_shard = int(os.environ.get("MANAGED_WIDE_TUS_PER_SHARD", "10"))
    runners = choose_runner_count(len(plan["request_paths"]), max_runners=max_runners, target_per_shard=target_per_shard)
    document = wide_matrix(plan, commands, weights, runners)
    out.mkdir(mode=0o700)
    write(out / "matrix.json", document)
    indexes = list(range(len(document["partition"]["shards"])))
    print(f"Wide plan: {len(weights)} pairs on {len(indexes)} runners.", flush=True)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
        stream.write("shards=[" + ",".join(map(str, indexes)) + "]\n")
        stream.write("matrix_sha=" + identity(document) + "\n")
        stream.write("base_cache_keys=" + encoded(base_cache_keys(document)).decode())


def load_matrix(path, expected, plan):
    doc = read(Path(path) / "matrix.json", 3 * 1024**2)
    if (not HEX64.fullmatch(expected) or identity(doc) != expected
            or doc["scope_sha256"] != identity(plan)
            or doc["partition"]["binding"] != {key: plan[key] for key in ("base", "head", "tree")}
            or doc["partition"]["compile_rows"] != 2 * len(plan["request_paths"])):
        raise ValueError("The sealed compile matrix differs from the protected plan.")
    return doc


def sanitize_row(row, base_status):
    """A public row. A PARTIAL row, or a head row that newly matched, keeps its paired symbol as a SHA-256 only."""
    kept = {key: row[key] for key in ("rva", "status", "credited", "proof", "pct") if key in row}
    symbol = row.get("symbol")
    gained = (base_status is not None and row["status"] == "MATCH"
              and base_status.get(int(row["rva"], 16)) != "MATCH")
    if isinstance(symbol, str) and (row["status"] == "PARTIAL" or gained):
        kept["symbol_sha256"] = digest(symbol.encode("utf-8"))
    return kept


def sanitize_outcome(raw, path, changed, *, judge=None, obj=None, baseline=None, include_symbols=True):
    base_status = ({int(row["rva"], 16): row["status"] for row in baseline["rows"]}
                   if baseline is not None else None)
    verdict = {"rows": [sanitize_row(row, base_status) for row in raw["rows"]],
               "object_verified": bool(raw.get("object_verified")),
               # One shared fingerprint rule; more than 512 occurrences is refused before the set collapses them.
               "gates": gate_fingerprints(raw["gates"]),
               "blockers": native_blockers(raw, judge=judge, obj=obj)}
    for name in ("select_any_facts", *PAIRED_FIELDS):
        if name in raw:
            verdict[name] = raw[name]
    if include_symbols:
        pairs = unexpected_symbol_pairs(raw, judge=judge, obj=obj, baseline=baseline)
        if pairs:
            verdict["unexpected_symbols"] = pairs
        epairs = emitted_row_pairs(raw, baseline=baseline)
        if epairs:
            verdict["emitted_rows"] = epairs
    if raw.get("error"):
        located = safe_diagnostics(path, raw["error"], tuple(sorted(changed)))
        diagnostics = "\n".join(line for line in located.splitlines() if line.split("(", 1)[0] in changed)
        verdict["error"] = diagnostics or "Compilation failed in an affected translation unit."
    check_native(verdict)
    return verdict


def clean_difference(value, listing):
    return {key: field for key, field in {
        "first": numeric(value.get("first"), 2**31),
        "compiled_size": numeric(value.get("compiled_size"), 2**31),
        "retail_size": numeric(value.get("retail_size"), 2**31),
        "compiled_listing": safe_listing(value.get("compiled_listing", [])) if listing else [],
    }.items() if field is not None}


def resolve_base_cache(cache_dir=None):
    """Return a validated base COFF cache directory, or None to fail closed to normal base compiles."""
    raw = os.environ.get("BFME_BASE_CACHE") if cache_dir is None else cache_dir
    if not raw:
        return None
    try:
        path = Path(raw)
        path.mkdir(parents=True, exist_ok=True)
        if not path.is_dir():
            return None
        return path
    except OSError:
        return None


def compile_shard(source, matrix, expected, index, out, *, cache_dir=None):
    plan, _ = admission(source)
    rollout = verify_rollout(source, plan)
    doc = load_matrix(matrix, expected, plan)
    compile_assigned(plan, doc, expected, index, out, label=str(index), cache_dir=cache_dir, rollout=rollout)


def fit_receipt(receipt, limit=MAX_RECEIPT):
    """Drop display-only Craft counts, then advisory inline evidence, until the encoded receipt fits. Mandatory
    paired and select-any facts are never dropped: a receipt that still does not fit is refused."""
    for name, note in (("craft", "Craft summary counts"), ("inline", "Inline virtual advisory evidence")):
        if len(encoded(receipt)) <= limit:
            break
        if receipt.get(name) is not None:
            receipt[name] = None
            print(f"{note} exceeded the shard budget.", file=sys.stderr)
    if len(encoded(receipt)) > limit:
        raise ValueError("The mandatory shard facts exceed the 4 MiB receipt allowance.")
    return receipt


def compile_assigned(plan, doc, expected, index, out, *, label, cache_dir=None, rollout):
    @cache
    def dependency_name(job, raw):
        path = Path(raw)
        try:
            return str(path.relative_to(job))
        except ValueError:
            return "sealed/" + path.name

    commands_by_side = assignment(doc, index, expected=expected)
    started = monotonic()
    total = {stage: 0.0 for stage in ("compile", "compare")}
    units = len(commands_by_side[SIDES["base"]])
    active_cache = resolve_base_cache(cache_dir)
    cache_stats = {"hits": 0, "judged_hits": 0, "misses": 0, "stored": 0} if active_cache is not None else None
    print(f"Wide shard {label}: {units} translation units / {2 * units} paired sides planned.", flush=True)
    records, reports, details, inline_objects = [], {side: {} for side in SIDES}, {}, {}
    trusted = trusted_tus(plan)
    with comparison_inputs(plan) as (work, git, tip, judge, tools):
        owners = Owners(git, plan["base"])

        @cache
        def edited_keys():
            # Computed once per shard job: the partial listings and every pair's object-drift facts read it.
            adapter = SimpleNamespace(ANNOT=judge.ANNOT, land_gate9=SimpleNamespace(diff_lines=diff_lines))
            return frozenset((item["owner"], item["address"])
                             for item in edited(git, adapter, plan["base"], tip, owners))

        changed = set(plan["changed_paths"])
        base_commands = commands_by_side[SIDES["base"]]
        head_commands = commands_by_side[SIDES["head"]]
        base_paths = [row["tu"] for row in base_commands]
        head_paths = [row["tu"] for row in head_commands]
        if base_paths != head_paths:
            raise ValueError("Shard base and head assignments differ.")
        job = None
        with memoized_projection():
            for rev, commands, paths in ((plan["base"], base_commands, base_paths), (tip, head_commands, head_paths)):
                if native_commands(git, judge, rev, paths, tools) != commands:
                    raise ValueError("A shard command differs from the protected native compiler settings.")
            base_index = None
            if active_cache is not None:
                try:
                    _, base_hashes = base_cache.projection(git, plan["base"])
                    base_index = base_cache.basename_index(base_hashes)
                except Exception:
                    active_cache = None
                    cache_stats = None
            cache_arg = str(active_cache) if active_cache is not None else ""
            for chunk_index, (begin, end) in enumerate(balanced_chunks(len(base_paths), BATCH), start=1):
                b_batch = base_commands[begin:end]
                h_batch = head_commands[begin:end]
                names = [command["tu"] for command in b_batch]
                native = dict(plan, historical_base=plan["base"], historical_head=tip,
                              request_paths=names, compile={"base": b_batch, "head": h_batch})
                b_job = work / f"base-{begin}"
                h_job = work / f"head-{begin}"
                b_spans, h_spans = {}, {}
                try:
                    # A chunk is never a complete side: the join resolves select-any extras once, over every TU.
                    b_results, h_results = measure_pair(
                        git, judge, native, tools, b_job, h_job,
                        resolve_local=False, capture_facts=True,
                        cache_dir=cache_arg,
                        base_timing=b_spans, head_timing=h_spans,
                        base_cache_stats=cache_stats,
                        base_basename_index=base_index,
                    )
                finally:
                    batch_compile = b_spans.get("compile", 0.0) + h_spans.get("compile", 0.0)
                    batch_compare = b_spans.get("compare", 0.0) + h_spans.get("compare", 0.0)
                    total["compile"] += batch_compile
                    total["compare"] += batch_compare
                    print(f"Wide shard {label}: paired batch {chunk_index}, {len(names)} files, "
                          f"compiler RPC {batch_compile:.2f} s, native comparison {batch_compare:.2f} s.", flush=True)
                job = h_job
                for side, batch, results, side_job in (("base", b_batch, b_results, b_job),
                                                       ("head", h_batch, h_results, h_job)):
                    if list(results) != names:
                        raise ValueError("The trusted comparator omitted a planned TU.")
                    for command in batch:
                        path = command["tu"]
                        raw = results[path]
                        obj = side_job / "obj" / (path.replace("/", "_") + ".obj")
                        value = {key: command[key] for key in ("tu", "source", "contract")} | {"side": SIDES[side]}
                        base_outcome = reports["base"].get(path) if side == "head" else None
                        if side == "head":
                            # Both objects of the pair are on this runner: the mandatory paired facts come now.
                            head_obj = object_file(h_job, path)
                            raw.update(paired_fields(judge, path, b_results[path], raw, object_file(b_job, path),
                                                     head_obj, trusted_attested_tus=trusted,
                                                     edited_scope=tu_scope(edited_keys(), path),
                                                     head_headers=head_header_texts(h_job, head_obj)))
                        reports[side][path] = sanitize_outcome(
                            raw, path, changed, judge=judge, obj=obj if obj.is_file() else None,
                            baseline=base_outcome, include_symbols=(side == "head"),
                        )
                        if obj.is_file():
                            inline_objects[(SIDES[side], path)] = obj
                            local = read(obj.with_suffix(".obj.compile.json"), 4 * 1024**2)
                            if (local["source_sha256"] != command["source"] or local["compiler_contract"] != command["contract"]
                                    or not HEX64.fullmatch(local["object_sha256"])):
                                raise ValueError("The local comparison changed a verified compiler receipt.")
                            dependencies = sorted((dependency_name(side_job, dep_path), checksum)
                                                  for dep_path, checksum in local["headers"].items())
                            value.update(status="compiled", object_sha256=local["object_sha256"], dependencies=dependencies)
                        elif raw.get("error"):
                            value["status"] = "error"
                        else:
                            raise ValueError("The local comparison omitted the compiler outcome.")
                        records.append(value)
                        if side == "head" and obj.is_file():
                            for row in raw["rows"]:
                                if row["status"] != "PARTIAL":
                                    continue
                                listing = (path, int(row["rva"], 16)) in edited_keys()
                                record = difference(judge, obj, row, listing)
                                if record:
                                    details[path + "@" + row["rva"]] = clean_difference(record, listing)
        # Both authenticated objects of a pair stay on one runner.
        objects = [(path, inline_objects.get((SIDES["base"], path)), inline_objects.get((SIDES["head"], path)))
                   for path in reports["head"]]
        record_pairs(judge, job, objects, reports["head"])
        compiler = compiler_receipt(doc, index, records)
        atom_started = monotonic()
        try:
            from virtual_atoms import collect
            inline = collect(compiler, find_object=lambda side, tu: inline_objects[(side, tu)])
        except Exception:
            inline = None
            print("Inline virtual advisory evidence is unavailable for this shard.", file=sys.stderr)
        print(f"Wide shard {label}: virtual extraction {monotonic() - atom_started:.2f} s.", flush=True)
    if cache_stats is not None:
        print(f"Wide shard {label}: base cache {cache_stats['hits']}/{units} hits "
              f"({cache_stats['judged_hits']} judged), {cache_stats['misses']} compiled "
              f"({cache_stats['stored']} stored).", flush=True)
    print(f"Wide shard {label}: {units} paired files, compiler RPC {total['compile']:.2f} s, "
          f"native comparison {total['compare']:.2f} s, elapsed {monotonic() - started:.2f} s.", flush=True)
    # Display-only, counted over every row before any display cap.
    craft = craft_counts(indexed_table(reports["base"]), indexed_table(reports["head"]))
    receipt = make_compact(doc, expected=expected, run=os.environ["GITHUB_RUN_ID"],
                           attempt=os.environ["GITHUB_RUN_ATTEMPT"], rollout=rollout,
                           compiler=compiler, native=reports, details=details, inline=inline, craft=craft)
    fit_receipt(receipt)
    out.mkdir(mode=0o700)
    target = out / "shard.json"
    write(target, receipt)
    if target.stat().st_size > MAX_RECEIPT:
        raise ValueError("The protected shard verdict exceeded its size allowance.")


def join_receipts(doc, artifacts, expected, run, attempt, *, rollout=None):
    expected_dirs = {f"shard-{index}" for index in range(len(doc["partition"]["shards"]))}
    if {item.name for item in artifacts.iterdir()} != expected_dirs:
        raise ValueError("The wide comparison is missing a shard or has an unexpected one.")
    receipts = [read(artifacts / folder / "shard.json", MAX_RECEIPT) for folder in sorted(expected_dirs)]
    tables, details, _inline = join_compact(doc, receipts, expected=expected, run=run, attempt=attempt,
                                            rollout=rollout)
    partial = {path + "@" + row["rva"] for path, outcome in tables["head"].items()
               for row in outcome["rows"] if row["status"] == "PARTIAL"}
    if details.keys() - partial:
        raise ValueError("A shard supplied near-miss details outside its partial results.")
    return tables, details, craft_total(receipts)


def combine(source, matrix, expected, staging, out):
    plan, plan_sha = admission(source)
    doc = load_matrix(matrix, expected, plan)
    # Same-run downloads keep the artifact directory, including its attempt-prefix name.
    prefix = "bfme-wide-" + os.environ["GITHUB_RUN_ATTEMPT"] + "-"
    normalized = staging.parent / "shards-for-join"
    normalized.mkdir(mode=0o700)
    for path in staging.iterdir():
        index = path.name.removeprefix(prefix)
        if not path.name.startswith(prefix) or not re.fullmatch(r"(?:0|[1-9][0-9]?)", index) or not path.is_dir():
            raise ValueError("The wide download contains an unexpected artifact.")
        (normalized / ("shard-" + index)).symlink_to(path.resolve(strict=True))
    combine_selected(source, matrix, expected, normalized, out)


def combine_selected(source, matrix, expected, staging, out):
    plan, plan_sha = admission(source)
    rollout = verify_rollout(source, plan)
    doc = load_matrix(matrix, expected, plan)
    run = {"id": os.environ["GITHUB_RUN_ID"], "attempt": os.environ["GITHUB_RUN_ATTEMPT"]}
    tables, offsets, craft = join_receipts(doc, staging, expected, run["id"], run["attempt"], rollout=rollout)
    if "select_any_witnesses" not in plan:
        raise ValueError("The wide plan has no bound select-any witness artifact.")
    witnesses = load_witnesses(source, plan["select_any_witnesses"], base=plan["base"])
    # One exact pass over each complete side, before the report: no shard saw the whole affected set.
    tables = {side: resolve_compact_extras(tables[side], witnesses) for side in ("base", "head")}

    def lookup(path, row, own):
        result = offsets.get(path + "@" + row["rva"])
        return clean_difference(result, own) if result else None
    details = {}
    with comparison_inputs(plan) as (_, git, tip, judge, _tools):
        report, counts, functions = make_report(git, judge, plan, tip, tables["base"], tables["head"],
            lambda _path: None, lookup_difference=lookup, details=details)
    # The display-only Craft footer stays only when every shard kept its counts and they agree with the join.
    if craft is None or craft != report.get("craft"):
        report.pop("craft", None)
    stats = {"runners": len(doc["partition"]["shards"]), "paired_results": 2 * len(tables["base"])}
    out.mkdir(mode=0o700)
    # make_report resolved object drift once over the joined tables with the full pull request's gain.
    write(out / "verdict.json", {key: plan[key] for key in ("version", "repo", "number", "base", "head", "tree")}
          | {"plan": plan_sha, "report": report, "counts": counts, "functions": functions,
             "matrix": stats, "run": run, "partial_regressed": bounded_partials(details["partial_regressed"])}
          | rollout | plan_policy(plan) | drift_summary(details["object_drift"]))


def main(mode, *args):
    os.umask(0o077)
    if mode == "plan":
        plan_matrix(*map(Path, args))
    elif mode == "compile":
        source, matrix, expected, index, out = args
        compile_shard(Path(source), Path(matrix), expected, int(index), Path(out))
    elif mode == "join":
        source, matrix, expected, staging, out = args
        combine(Path(source), Path(matrix), expected, Path(staging), Path(out))
    else:
        raise ValueError("Unknown protected matrix operation.")


if __name__ == "__main__":
    main(*sys.argv[1:])

