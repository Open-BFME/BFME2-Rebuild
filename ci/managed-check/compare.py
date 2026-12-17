"""Compare a protected base and validated source-only candidate on the sealed Boat image."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import io
import json
import multiprocessing
from time import monotonic
import os
from collections import Counter
from collections.abc import Mapping
from itertools import permutations
from pathlib import Path
import posixpath
import re
import struct
import sys
import tarfile
import tempfile
from types import SimpleNamespace

from common import DRIFT_MODES, HEX40, HEX64, PIN, check_rollout, digest, drift_rollout, encoded, read
from common import validate_binding, write
from common import shard_repository
from compact_extras import (LOSS_STATUSES, MAX_RECEIPT, RECEIPT_SCHEMA, RESOLVED_RULES, STATUS, VALID_STATUSES,
                            check_group_receipt, check_select_any_facts, check_side_record, evaluate_object_drift,
                            load_witnesses, receipt_record, run_binding, transport_units)
from fork_admission import check_policy
from managed_matrix import canonical_gate, check_gate_budget, check_pct
from intake import reconstruct
from gitrepo import Git, git_environment, safe_path
from pool_compare import TrustedPaths
from pool_protocol import decode
import measure as canary_measure
from measure import audit, pin, setup_home
from edited_functions import edited
from edited_functions import diff_lines
from finished_index import (GLOBAL as _FI_GLOBAL, MAX_SOURCE_ARCHIVE as _FI_MAX_ARCHIVE,
                            MEMBER as _FI_MEMBER, Owners, REAL_HEADERS as _FI_REAL_HEADERS,
                            RealHeaders, is_named_tu as _fi_is_named_tu)
from gateway import projection as public_projection
from progress_delta import ADDRESS as _PD_ADDRESS, DRAFT as _PD_DRAFT, INCLUDE as _PD_INCLUDE, drafts_in_use, progress
from reporting import GATES, SYMBOL, from_landing
from emitted_data import record_pairs
from provider_state import witnesses


def native_commands(git, judge, revision, paths, tools):
    sources, hashes = canary_measure.projection(git, revision)
    portable = TrustedPaths(tools, hashes)
    result = []
    for path in paths:
        command = portable.plan(judge, path, decode(sources[path], 1024**2), hashes[path])
        command["contract"] = digest(encoded({"compiler": "vc71-sealed-v1", "policy": PIN, **{
            key: command[key] for key in ("flags", "env")}}))
        result.append(command)
    return result


def protected_judge(work, roots, baseline):
    os.environ.update(LANG="C", LC_ALL="C")
    judge = setup_home(work, roots, baseline)
    # The sealed compiler supplies SDK headers only. Reuse the native
    # inventory verifier against that header-only view.
    judge.build.DXSDK_DIR = work / "bfme2-runner/repo/vendor/dxsdk-aug2005"
    judge.build.DXSDK_MANIFEST = Path(__file__).with_name("dxsdk-includes.manifest")
    import stlport_overlay
    judge.stlport46_overlay = lambda: Path(roots["overlay"])
    stlport_overlay.TREE = Path(roots["stlport46"])
    original = judge.build.compiler_environment

    def compiler_environment(root, source=None):
        env = original(root, source)
        env["WINEPATH"] = ";".join(judge.build.wine_path(path) for path in
                                   (root / "Vc7/bin", root / "Common7/IDE", Path(roots["vcruntime"])))
        return env

    judge.build.compiler_environment = compiler_environment
    if judge.checker_hash() != PIN["checker"]:
        raise ValueError("The protected native engine identity differs from the approved engine.")
    _install_config_and_ledger_memos(judge)
    return judge


def _install_config_and_ledger_memos(judge):
    """Deduplicate identical immutable config JSON parses and verified ledger loads within one process."""
    orig_config_read = getattr(judge, "_config_read", None)
    config_lock = getattr(judge, "_CONFIG_LOCK", None)
    if callable(orig_config_read):
        by_digest = {}

        def cached_config_read(path, payload=None):
            if payload is None:
                payload = Path(path).read_bytes()
            sig = hashlib.sha256(payload).digest()
            if config_lock is not None:
                with config_lock:
                    doc = by_digest.get(sig)
                    if doc is None:
                        if len(by_digest) >= 16:
                            by_digest.pop(next(iter(by_digest)))
                        doc = judge.json.loads(payload)
                        by_digest[sig] = doc
                    return doc, sig
            doc = by_digest.get(sig)
            if doc is None:
                if len(by_digest) >= 16:
                    by_digest.pop(next(iter(by_digest)))
                doc = judge.json.loads(payload)
                by_digest[sig] = doc
            return doc, sig

        judge._config_read = cached_config_read

    orig_ledger = getattr(judge, "ledger", None)
    if callable(orig_ledger):
        state = {"key": None, "digests": None, "ledger": None}

        def cached_ledger(job, verified_blobs=None):
            job_path = Path(job)
            bare = str(getattr(judge, "BARE", ""))
            names = ("map.json", "header_manifest.json", "symbols.json")
            try:
                main_ref = Git(Path(bare)).rev("refs/heads/main") if bare else ""
                digests = tuple(hashlib.sha256((job_path / "config" / name).read_bytes()).digest() for name in names)
            except Exception:
                main_ref, digests = None, None
            key = (bare, main_ref)
            if (digests is not None and main_ref is not None and state["ledger"] is not None
                    and state["key"] == key and state["digests"] == digests):
                return state["ledger"]
            loaded = orig_ledger(job_path, verified_blobs=verified_blobs)
            if digests is not None and main_ref is not None:
                state["key"] = key
                state["digests"] = digests
                state["ledger"] = loaded
            return loaded

        judge.ledger = cached_ledger


_FORK_JUDGE_CTX = None


def _fork_judge_one(tu):
    judge, job, ledger = _FORK_JUDGE_CTX
    return tu, judge.judge_tu(job, tu, ledger)


def judge_tus_parallel(judge, job, tus, ledger):
    """Evaluate `judge.judge_tu` across Linux fork COW workers when multiple TUs are present."""
    if len(tus) <= 1 or os.name != "posix":
        return {tu: judge.judge_tu(job, tu, ledger) for tu in tus}
    raw = os.environ.get("BFME_JUDGE_WORKERS", "").strip()
    if raw.isdigit():
        workers = max(1, min(int(raw), len(tus), 4))
    else:
        workers = max(1, min(os.cpu_count() or 1, len(tus), 4))
    if workers <= 1:
        return {tu: judge.judge_tu(job, tu, ledger) for tu in tus}
    # Pre-warm immutable per-process caches before fork so children share them copy-on-write.
    retail_fn = getattr(judge, "retail_pe", None)
    if callable(retail_fn):
        retail_fn()
    extent_fn = getattr(judge, "extent_evidence", None)
    if callable(extent_fn):
        try:
            extent_fn(tus[0])
        except (KeyError, TypeError, ValueError):
            pass
    draft_fn = getattr(judge, "draft_index", None)
    manifest = Path(job) / "config/header_manifest.json"
    if callable(draft_fn) and manifest.is_file():
        try:
            draft_fn(Path(job), manifest)
        except (OSError, KeyError, TypeError, ValueError):
            pass
    global _FORK_JUDGE_CTX
    _FORK_JUDGE_CTX = (judge, job, ledger)
    try:
        ctx = multiprocessing.get_context("fork")
        with ctx.Pool(processes=workers) as pool:
            pairs = pool.map(_fork_judge_one, list(tus))
        return dict(pairs)
    finally:
        _FORK_JUDGE_CTX = None


_ORIG_JUDGE_COMPILED = canary_measure.judge_compiled


def judge_compiled_fast(git, judge, side, plan, tools, job, sources, hashes, rows, results, *,
                        timing=None, compile_seconds=0.0):
    """Drop-in parallel-judge wrapper around `measure.judge_compiled` for multi-TU batches."""
    if (canary_measure.judge_compiled is not _ORIG_JUDGE_COMPILED
            or len(plan["request_paths"]) <= 1 or os.name != "posix"):
        return canary_measure.judge_compiled(
            git, judge, side, plan, tools, job, sources, hashes, rows, results,
            timing=timing, compile_seconds=compile_seconds,
        )
    base = plan["historical_base"]
    sha = plan["historical_" + side]
    if timing is not None:
        timing["compile"] = compile_seconds
    receipts = {}
    paths = TrustedPaths(tools, hashes)
    (job / "obj").mkdir(parents=True, exist_ok=True)
    for file in canary_measure.CONFIG:
        canary_measure.data_entry(git, base, "config/" + file, job)
    for want, value in zip(rows, results, strict=True):
        tu = want["tu"]
        if any(want[key] != value[key] for key in ("tu", "source", "contract")):
            raise ValueError("A compiler result changed its input identity.")
        canary_measure.data_entry(git, base, "expected/" + tu[4:] + ".json", job)
        needed = {tu}
        obj = job / "obj" / (tu.replace("/", "_") + ".obj")
        if value["status"] == "compiled":
            object_data = decode(value["artifact"], canary_measure.MAX_OBJECT)
            if canary_measure.check_object(object_data) != value["sha256"]:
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
            obj.with_suffix(".obj.includes.json").write_text(canary_measure.json.dumps(sorted(map(str, headers))))
            obj.with_suffix(".obj.compile.json").write_text(canary_measure.json.dumps(
                {"source_sha256": value["source"], "object_sha256": value["sha256"],
                 "headers": {str(path): canary_measure.file_hash(path) for path in sorted(headers)},
                 "compiler_contract": value["contract"]}))
            receipts[tu] = obj, ""
        elif value["status"] == "error" and isinstance(value["diagnostics"], str) and 0 < len(value["diagnostics"]) <= 2048:
            canary_measure.data_entry(git, sha, tu, job, max_size=1024**2)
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
        return judge_tus_parallel(judge, job, plan["request_paths"], ledger)
    finally:
        if timing is not None:
            timing["compare"] = monotonic() - started


LOCAL_LABEL = re.compile(r"\$L\d+\Z")
MAX_LOCAL_DEPTH = 8
SHARED_EH_NO_IDENTITY = "extra is reachable from kept code/data, an associative parent or a linker root; no retail identity"


def _verified_shared_eh_locations(outcome):
    """COFF (section, offset) pairs already proven by relocation_proof as ICF-folded shared EH code.

    When multiple matched functions in one TU share a single retail ICF-folded EH handler/unwind
    funclet, only one function's handler/funclet pairs with the single expected row; the other
    parents' handlers/funclets remain in rejected_extras with SHARED_EH_NO_IDENTITY even though
    relocation_proof already verified their exact bytes and relocations inside the MATCH-proven
    parent row. Fail closed: require status == MATCH and relocation_check.status == MATCH, plus
    both a binary-shared-EH-parent/content-shared-EH proof and a matching code proof for the
    same retail RVA.
    """
    locations = set()
    for row in outcome.get("rows") or ():
        if not isinstance(row, dict) or row.get("status") != "MATCH":
            continue
        rc = row.get("relocation_check")
        if not isinstance(rc, dict) or rc.get("status") != "MATCH":
            continue
        proofs = rc.get("proofs")
        if not isinstance(proofs, list):
            continue
        shared_rvas = {
            p["rva"] for p in proofs
            if isinstance(p, dict)
            and p.get("kind") in ("binary-shared-EH-parent", "content-shared-EH")
            and isinstance(p.get("rva"), str)
        }
        if not shared_rvas:
            continue
        for p in proofs:
            if (isinstance(p, dict) and p.get("kind") == "code" and p.get("rva") in shared_rvas
                    and type(p.get("compiled_section")) is int and type(p.get("compiled_offset")) is int):
                locations.add((p["compiled_section"], p["compiled_offset"]))
    return locations


def _is_verified_shared_eh_extra(row, proven_shared_eh, coff):
    if not proven_shared_eh or coff is None or row.get("why") != SHARED_EH_NO_IDENTITY:
        return False
    sym = row.get("symbol")
    if not isinstance(sym, str) or not (sym.startswith("__ehhandler$") or LOCAL_LABEL.fullmatch(sym)):
        return False
    try:
        idx = coff.index(sym)
        entry = coff.symbols[idx]
        return (entry["section"], entry["value"]) in proven_shared_eh
    except _COFF_ERRORS:
        return False


_COFF_ERRORS = (OSError, KeyError, TypeError, ValueError, AttributeError, IndexError, struct.error)


def _read_local_target(judge, obj, sym):
    try:
        return judge.read_body(obj, sym)
    except _COFF_ERRORS:
        coff_fn = getattr(judge, "coff", None)
        if not callable(coff_fn):
            return None
        try:
            coff = coff_fn(obj)
            idx = coff.index(sym)
            loc = coff.loc(idx)
            n = coff.extent(idx, code=False)
            body = coff.bytes(loc, n)
            relocs = [(o, k, coff.symbols[j]["name"]) for o, k, j in coff.relocs(loc, n)]
            return body, relocs
        except _COFF_ERRORS:
            return None


def _local_structural_digest(sym, judge, obj, visiting, seen_locals):
    if len(visiting) > MAX_LOCAL_DEPTH:
        return None
    if len(visiting) == 1:
        try:
            body, relocs = judge.read_body(obj, sym)
        except _COFF_ERRORS:
            return None
    else:
        loaded = _read_local_target(judge, obj, sym)
        if loaded is None:
            return None
        body, relocs = loaded
    if not isinstance(body, (bytes, bytearray)):
        return None
    ordered_relocs = sorted(
        ((int(off), int(rtype), target) for off, rtype, target in relocs),
        key=lambda item: (item[0], item[1], "" if isinstance(item[2], str) and LOCAL_LABEL.fullmatch(item[2]) else str(item[2])),
    )
    norm_relocs = []
    for off_i, rtype_i, target in ordered_relocs:
        addend = bytes(body[off_i:off_i + 4]).hex() if 0 <= off_i <= len(body) else ""
        if isinstance(target, str) and LOCAL_LABEL.fullmatch(target):
            if target in visiting:
                target_id = ["cycle", visiting.index(target)]
            elif target in seen_locals:
                target_id = ["local-ref", seen_locals[target]]
            else:
                cid = len(seen_locals)
                seen_locals[target] = cid
                target_digest = _local_structural_digest(target, judge, obj, visiting + (target,), seen_locals)
                if target_digest is None:
                    return None
                target_id = ["local", cid, target_digest]
        else:
            target_id = ["sym", str(target)]
        norm_relocs.append([off_i, rtype_i, addend, target_id])
    return digest(encoded({"len": len(body), "body": digest(bytes(body)), "relocs": norm_relocs}))


def local_label_fingerprint(row, judge=None, obj=None, *, targets_out=None):
    """Structural identity for compiler-generated MSVC local labels ($L<n>).

    MSVC numbers $L<n> labels from a per-unit counter that shifts when an included
    header changes line count. Hashing exact COFF body bytes (preserving relocation
    addends) and canonical local-target aliasing graphs keeps identical shifted
    labels equal while catching changed addends, distinct targets with identical
    bytes, or changed bodies. Returns None when readable COFF evidence is
    unavailable so callers fail closed to raw names.
    """
    if judge is None or obj is None or not Path(obj).is_file():
        return None
    seen_locals = {row["symbol"]: 0}
    struct_digest = _local_structural_digest(row["symbol"], judge, obj, (row["symbol"],), seen_locals)
    if struct_digest is None:
        return None
    if targets_out is not None:
        targets_out.update(seen_locals)
    return encoded({
        "kind": "local-label",
        "selection": int(row.get("comdat_selection", 0) or 0),
        "live": bool(row.get("referenced_by_kept")),
        "why": str(row.get("why") or ""),
        "struct": struct_digest,
    })


MAX_SHARED_COMPONENT = 6


def _canonical_component_digest(comp_items, judge, obj):
    """Graph-isomorphism-complete canonical digest for a connected component of local roots."""
    if len(comp_items) > MAX_SHARED_COMPONENT:
        return None
    best = None
    for order in permutations(comp_items):
        shared_seen = {row["symbol"]: idx for idx, (row, _s, _f, _t) in enumerate(order)}
        seq = []
        ok = True
        for row, _sym, _fp, _targets in order:
            sd = _local_structural_digest(row["symbol"], judge, obj, (row["symbol"],), shared_seen)
            if sd is None:
                ok = False
                break
            seq.append([
                int(row.get("comdat_selection", 0) or 0),
                bool(row.get("referenced_by_kept")),
                str(row.get("why") or ""),
                sd,
            ])
        if not ok:
            return None
        cand = encoded(seq)
        if best is None or cand < best:
            best = cand
    return digest(best) if best is not None else None


def unexpected_extra_facts(outcome, *, judge=None, obj=None):
    """Return (facts_set, full_symbol_map) for rejected extra code symbols."""
    facts = set()
    symbols = {}
    local_items = []
    proven_shared_eh = _verified_shared_eh_locations(outcome)
    coff = None
    if proven_shared_eh and judge is not None and obj is not None and Path(obj).is_file():
        coff_fn = getattr(judge, "coff", None)
        if callable(coff_fn):
            try:
                coff = coff_fn(obj)
            except _COFF_ERRORS:
                coff = None
    for row in outcome.get("rejected_extras") or ():
        if _is_verified_shared_eh_extra(row, proven_shared_eh, coff):
            continue
        sym = row["symbol"]
        targets = {}
        fp = (local_label_fingerprint(row, judge=judge, obj=obj, targets_out=targets)
              if isinstance(sym, str) and LOCAL_LABEL.fullmatch(sym) else None)
        if fp is not None:
            local_items.append((row, sym, fp, set(targets)))
        else:
            fact_hash = digest(encoded(sym))
            facts.add(("unexpected-code", fact_hash))
            if isinstance(sym, str) and SYMBOL.fullmatch(sym):
                symbols.setdefault(fact_hash, sym)

    # Partition normalized local roots into connected components sharing any local target.
    n = len(local_items)
    visited = [False] * n
    comp_fps = []
    for i in range(n):
        if visited[i]:
            continue
        comp_idx = []
        stack = [i]
        visited[i] = True
        while stack:
            cur = stack.pop()
            comp_idx.append(cur)
            cur_nodes = local_items[cur][3] | {local_items[cur][1]}
            for j in range(n):
                if not visited[j] and (cur_nodes & (local_items[j][3] | {local_items[j][1]})):
                    visited[j] = True
                    stack.append(j)
        comp = [local_items[k] for k in comp_idx]
        if len(comp) == 1:
            comp_fps.append((comp[0][2], comp[0][1]))
        else:
            cd = _canonical_component_digest(comp, judge, obj)
            if cd is None:
                # Too large or unreadable: fail closed to exact raw symbol names.
                for _row, sym, _fp, _targets in comp:
                    fact_hash = digest(encoded(sym))
                    facts.add(("unexpected-code", fact_hash))
                    if isinstance(sym, str) and SYMBOL.fullmatch(sym):
                        symbols.setdefault(fact_hash, sym)
            else:
                comp_fps.append((encoded(["local-component", cd]), comp[0][1]))

    local_counts = Counter()
    for fp, sym in sorted(comp_fps):
        occ = local_counts[fp]
        local_counts[fp] += 1
        fact_hash = digest(encoded(["local-label", digest(fp), occ]))
        facts.add(("unexpected-code", fact_hash))
        if isinstance(sym, str) and SYMBOL.fullmatch(sym):
            symbols.setdefault(fact_hash, sym)
    return facts, symbols


def native_blockers(outcome, *, judge=None, obj=None):
    """Keep stable failure identities, never native details or scratch paths."""
    if "blockers" in outcome:
        return outcome["blockers"]
    facts = {
        ("emitted-row", digest(encoded([int(row["rva"], 16), row["status"]])))
        for row in outcome["expected"] if row["status"] != "MATCH"
    }
    extra_facts, _ = unexpected_extra_facts(outcome, judge=judge, obj=obj)
    facts.update(extra_facts)
    for text in outcome["verification_blockers"]:
        if text == "compiled owned function order differs from retail RVA order":
            facts.add(("owned-order", digest(encoded(text))))
        elif text.startswith(("placeholder virtual in ", "unresolved draft ")):
            facts.add(("placeholder-virtual", digest(encoded(text))))
        else:
            receipt = next((message for message in (
                "no compiler input/object receipt", "source changed since compilation",
                "compiled object changed after its receipt", "header changed since compilation",
            ) if text.startswith(message)), None)
            if receipt:
                facts.add(("native-object", digest(encoded(receipt))))
            elif text.endswith("has ambiguous/missing COFF position"):
                facts.add(("native-object", digest(encoded(text))))
    return [list(fact) for fact in sorted(facts)]


def extra_blocker_text(records, judge=None):
    """The judge's single blocker line for a TU's rejected extras (emission_policy.extra_blocker)."""
    render = getattr(judge, "extra_blocker", None)
    if callable(render):
        return render(records)
    return "unexpected compiled code symbols: " + ", ".join(r["symbol"] + " (" + r["why"] + ")" for r in records)


def select_any_facts(outcome, *, judge=None, obj=None):
    """Bounded pre-resolution facts for emission_policy.resolve_batch_extras over a complete side.

    Read before any resolution: a provider counts only while its TU is verified before the pass, each candidate
    carries the exact unexpected-code blocker hash its resolution removes, and every other verification blocker
    (compile errors, gates, receipts, owned rows) is counted, not projected, so the recomputed VERIFIED is exact."""
    rejected = list(outcome.get("rejected_extras") or ())
    providers = sorted({(key["owner"], key["rva"], key["symbol"], key["link_index"])
                        for key in outcome.get("select_any_providers") or ()})
    known = ({fact_hash for _kind, fact_hash in unexpected_extra_facts(outcome, judge=judge, obj=obj)[0]}
             if any(extra.get("select_any_candidate") for extra in rejected) else set())
    candidates = set()
    for extra in rejected:
        key = extra.get("select_any_candidate")
        fact_hash = digest(encoded(extra["symbol"])) if key else None
        # A candidate whose blocker is not identified exactly stays an ordinary blocker.
        if key and fact_hash in known:
            candidates.add((key["owner"], key["rva"], key["symbol"], key["link_index"], fact_hash))
    blockers = set(outcome.get("verification_blockers") or ())
    if rejected:
        blockers.discard(extra_blocker_text(rejected, judge))
    independent = sorted(blockers)
    return check_select_any_facts({
        "verified": bool(outcome.get("object_verified")),
        "providers": [list(item) for item in providers],
        "candidates": [list(item) for item in sorted(candidates)],
        "rejected_extras": len(rejected),
        "independent_blockers": {"count": len(independent), "sha256": digest(encoded(independent))},
        "has_non_extra_blockers": bool(independent),
    })


def object_file(job, path):
    obj = Path(job) / "obj" / (path.replace("/", "_") + ".obj")
    return obj if obj.is_file() else None


def tu_ledger_names(judge, path):
    """Accepted ledger names of the TU's one object; section 3.2 identity keeps those static guards by name."""
    ledger = judge.map_index(judge.MAP)
    units = ledger["objects"].get(path, ())
    if len(units) != 1:
        raise ValueError("A compared translation unit must map to exactly one ledger object.")
    owner = units[0]["object_id"]
    rows = ledger["by_object"].get(owner, []) + ledger["by_object"].get("retained:" + owner, [])
    return frozenset(name for row in rows for name in row.get("accepted_names") or ())


def objects_identical(base_obj, head_obj, ledger_names=frozenset()):
    """Section 3.2 whole-object identity of one compiled pair; None (never True) when either side has no object."""
    if base_obj is None or head_obj is None or not Path(base_obj).is_file() or not Path(head_obj).is_file():
        return None
    import binary_model  # tools/judge, sealed and on sys.path once protected_judge() has loaded the judge
    identical, _reasons = binary_model.compare_objects_identical(Path(base_obj).read_bytes(),
                                                                 Path(head_obj).read_bytes(), ledger_names)
    return bool(identical)


def emitted_complete_rows(outcome):
    """Every compiler-emitted (non-owned) expected row of one side as [RVA, status], uncapped and sorted."""
    rows = {}
    for row in outcome.get("expected") or ():
        address, status = int(row["rva"], 16), row["status"]
        key = f"0x{address:08X}"
        if key in rows or not isinstance(status, str) or not STATUS.fullmatch(status):
            raise ValueError("The native comparison has a malformed emitted row.")
        rows[key] = status
    return [[key, rows[key]] for key in sorted(rows)]


def trusted_tus(plan):
    tus = plan.get("trusted_attested_tus", [])
    if not isinstance(tus, list) or not all(isinstance(path, str) for path in tus):
        raise ValueError("The protected plan has malformed attested translation units.")
    return frozenset(tus)


POLICY_TU_KEYS = ("identity_strict_tus", "trusted_attested_tus", "class_b_tus")


def policy_tus(plan):
    """The translation units the protected plan places under identity, attested and Class B drift policy (sorted,
    unique lists bound before the plan hash; never a default)."""
    scopes = {}
    for key in POLICY_TU_KEYS:
        tus = plan.get(key)
        if not isinstance(tus, list) or not all(isinstance(path, str) for path in tus) or tus != sorted(set(tus)):
            raise ValueError("The protected plan has malformed drift-policy translation units.")
        scopes[key] = frozenset(tus)
    return scopes


def plan_policy(plan):
    """The drift policy of a protected plan: merge-group exactly on merge-queue shards, a pull request policy
    otherwise."""
    fields = check_policy(plan)
    if (fields["drift_policy"] == "merge-group") != (plan.get("sharded") is True):
        raise ValueError("The protected plan's drift policy does not match its route.")
    policy_tus(plan)
    return fields


DRIFT_FAULT = "!comparator-fault"
MAX_HEADER_BYTES = 64 * 1024**2


def ledger_rows(judge):
    """Every ledger row the judge loaded (config/map.json rows), for the comparator's counterpart lookups."""
    doc = getattr(judge, "MAP", None)
    rows = doc.get("rows") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        raise ValueError("The object-drift comparison needs the loaded ledger rows.")
    return rows


def drift_rows(outcome):
    """A side's owned and emitted rows, as the comparator reads them."""
    return [row for row in list(outcome.get("rows") or ()) + list(outcome.get("expected") or ())
            if isinstance(row, dict)]


def edited_scope_pairs(scope):
    """Project edited_items() dicts or (owner, address) tuples to (owner, numeric address) pairs."""
    pairs = set()
    for item in scope or ():
        if isinstance(item, dict):
            owner, addr = item.get("owner"), item.get("address")
        else:
            owner, addr = item
        if addr is not None:
            pairs.add((owner, int(addr, 16) if isinstance(addr, str) else addr))
    return frozenset(pairs)


def edited_display_items(scope, owners):
    """Project edited_items() dicts or (owner, address) pairs to the bounded display records reporting.py expects."""
    if not scope:
        return []
    out = []
    for item in scope:
        if isinstance(item, dict):
            out.append(item)
            continue
        owner, addr = item
        num = int(addr, 16) if isinstance(addr, str) else addr
        meta = owners.functions.get(num) if owners is not None and hasattr(owners, "functions") else None
        name = meta[1] if meta else (f"0x{num:08X}" if num is not None else "")
        out.append({"path": owner, "owner": owner, "address": num, "function": name,
                    "before_body": True, "after_body": True, "line": 1})
    if not isinstance(scope, (list, tuple)):
        out.sort(key=lambda r: (r["owner"] or "", -1 if r["address"] is None else r["address"]))
    return out


def tu_scope(scope, path):
    """The numeric RVAs edited in PATH from edited_items() records or (owner, address) pairs."""
    return frozenset(address for owner, address in edited_scope_pairs(scope) if owner == path)


def head_header_texts(job, obj):
    """{path: text} of the repository headers the head object's compiler receipt lists (sealed SDK and STLport
    headers excluded), for the comparator's inheritance closure; None when the receipt has no listing."""
    listing = Path(obj).with_suffix(".obj.includes.json") if obj is not None else None
    if listing is None or not listing.is_file():
        return None
    root, texts, total = Path(job).resolve(), {}, 0
    for raw in json.loads(listing.read_text(encoding="utf-8")):
        header = Path(raw)
        try:
            name = header.resolve().relative_to(root).as_posix()
        except (OSError, ValueError):
            continue
        if not header.is_file():
            continue
        data = header.read_bytes()
        total += len(data)
        if total > MAX_HEADER_BYTES:
            raise ValueError("The head object's repository headers exceed the object-drift allowance.")
        texts[name] = data.decode("utf-8", "replace")
    return texts


def object_drift(judge, path, base_raw, head_raw, base_obj, head_obj, *, edited_scope=None, head_headers=None):
    """The unit-anchored drift facts of one compiled pair (tools/judge/binary_model.compare_object_drift), in their
    bounded transport form. Every field stays None, meaning not evaluated, only when either side has no object (a
    compile error); a comparator fault is unexplained drift, never identity."""
    if base_obj is None or head_obj is None or not Path(base_obj).is_file() or not Path(head_obj).is_file():
        return {"objects_identical": None, "unexplained_drift_units_ordinary": None,
                "unexplained_drift_units_strict": None, "partial_conditional_rows": None}
    import binary_model  # tools/judge, sealed and on sys.path once protected_judge() has loaded the judge
    rows = ledger_rows(judge)
    try:
        result = binary_model.compare_object_drift(
            Path(base_obj).read_bytes(), Path(head_obj).read_bytes(), ledger_rows=rows,
            base_rows=drift_rows(base_raw), head_rows=drift_rows(head_raw),
            edited_scope=frozenset(edited_scope or ()), head_headers=head_headers)
    except Exception:  # noqa: BLE001 - the identity check below decides; enforce refuses the fault
        print(f"The object-drift comparator failed on {path}; its drift counts as unexplained.", file=sys.stderr)
        identical = bool(objects_identical(base_obj, head_obj, tu_ledger_names(judge, path)))
        units = [] if identical else [DRIFT_FAULT]
        return {"objects_identical": identical, "unexplained_drift_units_ordinary": units,
                "unexplained_drift_units_strict": units, "partial_conditional_rows": [] if identical else None}
    identical = result["objects_identical"] is True
    return {"objects_identical": identical,
            "unexplained_drift_units_ordinary": [] if identical else transport_units(
                result["unexplained_drift_units_ordinary"]),
            "unexplained_drift_units_strict": [] if identical else transport_units(
                result["unexplained_drift_units_strict"]),
            "partial_conditional_rows": [dict(row) for row in result["partial_conditional_rows"]]}


def paired_fields(judge, path, base_raw, head_raw, base_obj, head_obj, *, trusted_attested_tus=frozenset(),
                  edited_scope=None, head_headers=None):
    """Mandatory per-TU paired facts, computed while both compiled objects of the pair exist: the PARTIAL
    regressions, the complete emitted rows, and the unit-anchored drift facts (both the ordinary and the strict
    explanation, so the final strict-versus-ordinary choice never depends on how the units were sharded)."""
    before, base_issues = row_facts(base_raw)
    after, head_issues = row_facts(head_raw)
    if base_issues or head_issues:
        raise ValueError(f"Incomplete paired evidence in {path}: {(base_issues + head_issues)[0]}.")
    found, _allowed = tu_partial_findings(path, before, after, trusted=path in trusted_attested_tus, strict=True)
    drift = object_drift(judge, path, base_raw, head_raw, base_obj, head_obj, edited_scope=edited_scope,
                         head_headers=head_headers)
    return drift | {"partial_regressed": found, "emitted_complete_rows": emitted_complete_rows(head_raw)}


def unexpected_symbol_pairs(outcome, *, judge=None, obj=None, baseline=None):
    """Return bounded, allowlisted [digest, symbol] pairs for rejected extra code symbols.

    When `baseline` is supplied, filter out facts already present on base before applying
    the 32-symbol cap so pre-existing base symbols never crowd out a newly introduced one.
    """
    if "unexpected_symbols" in outcome and isinstance(outcome["unexpected_symbols"], list):
        if all(isinstance(pair, list) and len(pair) == 2 for pair in outcome["unexpected_symbols"]):
            return outcome["unexpected_symbols"][:32]
    _, symbols = unexpected_extra_facts(outcome, judge=judge, obj=obj)
    if baseline is not None:
        base_hashes = {fact[1] for fact in native_blockers(baseline) if fact[0] == "unexpected-code"}
        symbols = {h: s for h, s in symbols.items() if h not in base_hashes}
    return [[h, s] for h, s in sorted(symbols.items())[:32]]


def emitted_row_pairs(outcome, *, baseline=None):
    """Return bounded [digest, rva, status, name] tuples for non-MATCH expected rows."""
    if "emitted_rows" in outcome and isinstance(outcome["emitted_rows"], list):
        if all(isinstance(p, list) and len(p) == 4 for p in outcome["emitted_rows"]):
            return outcome["emitted_rows"][:32]
    base_hashes = ({fact[1] for fact in native_blockers(baseline) if fact[0] == "emitted-row"}
                   if baseline is not None else set())
    pairs = []
    for row in outcome.get("expected") or ():
        if not isinstance(row, dict):
            continue
        status, rva = row.get("status"), row.get("rva")
        if not status or status == "MATCH" or not rva:
            continue
        try:
            fact_hash = digest(encoded([int(rva, 16), status]))
        except (TypeError, ValueError):
            continue
        if fact_hash in base_hashes:
            continue
        name = row.get("symbol") or row.get("name") or ""
        pairs.append([fact_hash, str(rva), str(status), str(name)[:120]])
    return sorted(pairs)[:32]


def attach_blockers(judge, side_dir, table, *, baseline=None, include_symbols=True):
    """Precompute structural blockers and safe symbol labels using compiled COFF objects."""
    for path, outcome in table.items():
        if "blockers" in outcome:
            continue
        obj = side_dir / "obj" / (path.replace("/", "_") + ".obj")
        target = obj if obj.is_file() else None
        outcome["blockers"] = native_blockers(outcome, judge=judge, obj=target)
        if include_symbols:
            base_outcome = baseline.get(path) if isinstance(baseline, dict) else None
            pairs = unexpected_symbol_pairs(outcome, judge=judge, obj=target, baseline=base_outcome)
            if pairs:
                outcome["unexpected_symbols"] = pairs
            epairs = emitted_row_pairs(outcome, baseline=base_outcome)
            if epairs:
                outcome["emitted_rows"] = epairs


PARTIAL_TOLERANCE_TENTHS = 1
JUNK_PARTIAL_TENTHS = 250


def row_facts(item):
    """{numeric RVA: (status, PARTIAL integer tenths, paired-symbol SHA-256)} plus any incomplete or invalid
    evidence. A sanitized row carries symbol_sha256; a native row's symbol is hashed here."""
    facts, issues = {}, []
    for row in item["rows"]:
        status = row.get("status")
        try:
            address = int(row.get("rva"), 16)
        except (TypeError, ValueError):
            issues.append("a row has a malformed address")
            continue
        if address in facts:
            issues.append(f"row 0x{address:08X} repeats")
        if status not in VALID_STATUSES:
            issues.append(f"row 0x{address:08X} has the unknown status {status!r}")
        elif status == "UNKNOWN_RVA":
            issues.append(f"row 0x{address:08X} is UNKNOWN_RVA")
        tenths = None
        if "pct" in row and not check_pct(row["pct"]):
            issues.append(f"row 0x{address:08X} has an invalid percentage")
        elif status == "PARTIAL":
            if "pct" in row:
                tenths = round(row["pct"] * 10)
            else:
                issues.append(f"PARTIAL row 0x{address:08X} has no percentage")
        if "symbol_sha256" in row:
            symbol = row["symbol_sha256"]
            if symbol is not None and not (isinstance(symbol, str) and HEX64.fullmatch(symbol)):
                issues.append(f"row 0x{address:08X} has a malformed symbol digest")
                symbol = None
        elif status in ("PARTIAL", "MATCH") and isinstance(row.get("symbol"), str):
            symbol = digest(row["symbol"].encode("utf-8"))
        else:
            symbol = None
        facts[address] = (status, tenths, symbol)
    return facts, issues


def index(table):
    result = {}
    for path, item in table.items():
        facts, issues = row_facts(item)
        result[path] = {
            "verified": item.get("object_verified", False),
            "error": bool(item.get("error")),
            # Raw occurrences and transported fingerprints compare in one form (managed_matrix.gate_fingerprint).
            "gates": {canonical_gate(gate) for gate in item["gates"]},
            "blockers": {tuple(fact) for fact in native_blockers(item)},
            "unexpected_symbols": {pair[0]: pair[1] for pair in unexpected_symbol_pairs(item)},
            "emitted_rows": {pair[0]: (pair[1], pair[2], pair[3]) for pair in emitted_row_pairs(item)},
            "proven": {row["rva"] for row in item["rows"]
                       if row.get("credited", row["status"] == "MATCH") and row.get("proof") == "proven"},
            "rows": {row["rva"]: (row["status"], row.get("pct", 100.0 if row["status"] == "MATCH" else 0.0))
                     for row in item["rows"]},
            "row_facts": facts,
            "issues": issues,
        }
    return result


def _sibling(address, before, after, old_symbol, new_symbol):
    """Positive 1-to-1 evidence that a re-paired PARTIAL row only exchanged its symbol inside the TU: exactly one
    other row now pairs the old symbol, and that row either held the new symbol as a PARTIAL (a clean swap) or
    gained MATCH. Only symbols every route transports are read (PARTIAL rows and newly matched head rows)."""
    found = 0
    for other, current in after.items():
        prior = before.get(other)
        if other == address or current is None:
            continue
        gained = current[0] == "MATCH" and (prior is None or prior[0] != "MATCH")
        if current[0] != "PARTIAL" and not gained:
            continue
        if current[2] is None or current[2] != old_symbol:
            continue
        swapped = prior is not None and prior[0] == "PARTIAL" and prior[2] == new_symbol
        found += bool(swapped or gained)
    return found == 1


def tu_partial_findings(path, before, after, *, trusted=False, strict=True):
    """(findings, allowed) for one TU's complete owned-row union, in integer tenths.

    A finding is [rva, "loss", before, status, None] for PARTIAL -> MISSING/MISNAMED/WRONG_REFERENCE/COMPILE_ERROR
    (allowed only below 25.0% on an attested TU) or [rva, "drop", before, "PARTIAL", after] for a drop of more
    than one tenth (a changed paired symbol is allowed only with positive sibling evidence). strict refuses a row on
    one side only and UNKNOWN_RVA as incomplete evidence; the precheck's single-revision path passes strict=False."""
    findings, allowed = [], []
    for address in sorted(set(before) | set(after)):
        prior, current = before.get(address), after.get(address)
        if strict and (prior is None or current is None or prior[0] == "UNKNOWN_RVA" or current[0] == "UNKNOWN_RVA"):
            raise ValueError(f"Incomplete paired evidence in {path} at 0x{address:08X}.")
        if prior is None or prior[0] != "PARTIAL" or prior[1] is None:
            continue
        status, key = (current or ("MISSING", None, None))[0], f"0x{address:08X}"
        if status in LOSS_STATUSES or status == "UNKNOWN_RVA":
            if trusted and prior[1] < JUNK_PARTIAL_TENTHS:
                allowed.append([key, "attested-junk", prior[1], status, None])
            else:
                findings.append([key, "loss", prior[1], status, None])
        elif (status == "PARTIAL" and current[1] is not None
              and prior[1] - current[1] > PARTIAL_TOLERANCE_TENTHS):
            if (prior[2] is not None and current[2] is not None and prior[2] != current[2]
                    and _sibling(address, before, after, prior[2], current[2])):
                allowed.append([key, "sibling-re-pair", prior[1], status, current[1]])
            else:
                findings.append([key, "drop", prior[1], status, current[1]])
    return findings, allowed


def partial_regressions(old, new, *, edited_scope=None, trusted_attested_tus=frozenset()):
    """PARTIAL regression facts over every owned row of every TU, edited and collateral alike."""
    strict = edited_scope is not None
    trusted = frozenset(trusted_attested_tus)
    findings, allowed = [], []
    for path in sorted(set(old) | set(new)):
        before = (old.get(path) or {}).get("row_facts", {})
        after = (new.get(path) or {}).get("row_facts", {})
        found, excused = tu_partial_findings(path, before, after, trusted=path in trusted, strict=strict)
        for target, rows in ((findings, found), (allowed, excused)):
            for rva, reason, before_tenths, status, after_tenths in rows:
                target.append({"path": path, "role": "owned", "rva": rva, "reason": reason,
                               "before_tenths": before_tenths, "after_status": status, "after_tenths": after_tenths,
                               "edited": (path, int(rva, 16)) in edited_scope if strict else None})
    return findings, allowed


def partial_hint(fact):
    before = f"PARTIAL {fact['before_tenths'] / 10:.1f}%"
    after = f"PARTIAL {fact['after_tenths'] / 10:.1f}%" if fact["reason"] == "drop" else fact["after_status"]
    scope = "an edited" if fact["edited"] else "a collateral"
    return f"{fact['path']} at {fact['rva']}: {before} became {after} on {scope} row."


def _require_complete(old, new):
    if set(old) != set(new):
        raise ValueError("Incomplete paired evidence: base and head measured different translation units.")
    for path in sorted(old):
        problems = old[path]["issues"] + new[path]["issues"]
        if problems:
            raise ValueError(f"Incomplete paired evidence in {path}: {problems[0]}.")
        if old[path]["row_facts"].keys() != new[path]["row_facts"].keys():
            raise ValueError(f"Incomplete paired evidence in {path}: an owned row exists on one side only.")


def craft_counts(old, new):
    """Display-only Craft counts over every row, before any display cap (gained_proven + gained_unproven ==
    counts["gained"])."""
    gained_proven = gained_unproven = upgrades = 0
    for path in old:
        prior, current = old[path], new[path]
        before = {address for address, row in prior["rows"].items() if row[0] == "MATCH"}
        after = {address for address, row in current["rows"].items() if row[0] == "MATCH"}
        for address in after - before:
            if address in current["proven"]:
                gained_proven += 1
            else:
                gained_unproven += 1
        upgrades += len((current["proven"] - prior["proven"]) & before & after)
    return {"gained_proven": gained_proven, "gained_unproven": gained_unproven, "proof_upgrades": upgrades}


def reduction(old, new, *, edited_scope=None, object_drift_mode="report", trusted_attested_tus=frozenset()):
    """Refusal counts, rules and hints. edited_scope=None keeps the single-revision precheck semantics
    (local precheck). A set of (tu, numeric_rva) selects paired hosted evidence, which must be
    complete: a TU or owned row on one side only, an UNKNOWN_RVA row, an unknown status or an invalid percentage
    stops the comparison. PARTIAL regressions are always counted; only "enforce" refuses them."""
    if object_drift_mode not in DRIFT_MODES:
        raise ValueError("Unknown object-drift mode.")
    if edited_scope is not None:
        _require_complete(old, new)
    counts = dict.fromkeys(("gained", "lost_credit", "lost_proof", "lost_verified",
                            "new_compiler_errors", "new_source_gates"), 0)
    rules, hint = set(), []
    for path in old:
        prior, current = old[path], new[path]
        before = {address for address, row in prior["rows"].items() if row[0] == "MATCH"}
        after = {address for address, row in current["rows"].items() if row[0] == "MATCH"}
        counts["gained"] += len(after - before)
        counts["lost_credit"] += len(before - after)
        counts["lost_proof"] += len(prior["proven"] - current["proven"])
        counts["lost_verified"] += int(prior["verified"] and not current["verified"])
        counts["new_compiler_errors"] += int(not prior["error"] and current["error"])
        added = current["gates"] - prior["gates"]
        counts["new_source_gates"] += len(added)
        new_blockers = sorted(current["blockers"] - prior["blockers"])
        rules.update(kind for kind, _ in new_blockers)
        sym_map = current.get("unexpected_symbols") or {}
        emitted_by_hash = {
            digest(encoded([int(address, 16), status])): (address, status, pct)
            for address, (status, pct) in current["rows"].items()
            if status != "MATCH"
        }
        for kind, fact_hash in new_blockers:
            if kind == "unexpected-code" and fact_hash in sym_map:
                hint.append(f"{path}: unexpected emitted code symbol `{sym_map[fact_hash]}`.")
            elif kind == "emitted-row":
                row_info = emitted_by_hash.get(fact_hash)
                exp_info = (current.get("emitted_rows") or {}).get(fact_hash)
                if row_info is not None:
                    address, status, pct = row_info
                    previous = prior["rows"].get(address, ("MISSING", 0.0))[0]
                    hint.append(f"{path} at {address}: emitted function {status} ({pct:.1f}% vs retail; previously {previous}).")
                elif exp_info is not None:
                    address, status, name = exp_info
                    label = f" `{name}`" if name else ""
                    hint.append(f"{path} at {address}{label}: emitted function {status} (expected row mismatch vs retail).")
                else:
                    hint.append(f"{path}: an emitted function did not match retail.")
            elif kind == "owned-order":
                hint.append(f"{path}: compiled owned function order differs from retail RVA order.")
            elif kind == "placeholder-virtual":
                hint.append(f"{path}: placeholder virtual or unresolved draft type in compiled object.")
            elif kind == "native-object":
                hint.append(f"{path}: object verification blocker (missing/ambiguous COFF position or stale receipt).")
        for address, (status, _) in current["rows"].items():
            previous = prior["rows"].get(address, ("MISSING", 0.0))[0]
            if previous == status:
                continue
            if status in {"WRONG_REFERENCE", "MISNAMED"}:
                rules.add("wrong-reference" if status == "WRONG_REFERENCE" else "native-identity")
            elif previous == "MISSING" and status == "PARTIAL":
                rules.add("partial-body")
            else:
                continue
            hint.append(f"{path} at {address}: {previous} to {status}.")
        if prior["rows"].keys() - current["rows"].keys():
            rules.add("regression")
        for problem in sorted(added):
            reason = next((phrase for phrase in GATES if phrase in problem), None)
            rules.add(gate_rule(problem))
            if reason:
                hint.append(GATES[reason])
    findings, _allowed = partial_regressions(old, new, edited_scope=edited_scope,
                                             trusted_attested_tus=trusted_attested_tus)
    counts["partial_regressed"] = len(findings)
    if findings and object_drift_mode == "enforce":
        rules.add("partial-regression")
        hint.extend(partial_hint(fact) for fact in findings[:8])
    for key, rule in (("lost_credit", "regression"), ("lost_proof", "reference-proof"),
                      ("lost_verified", "verified"), ("new_compiler_errors", "compile")):
        if counts[key]:
            rules.add(rule)
    return counts, rules, hint


def gate_rule(problem):
    """The refusal a new gate occurrence or fingerprint raises; a fingerprint label keeps these words."""
    if "annotations" in problem:
        return "annotation"
    if "banned construct" in problem:
        return "source-construct"
    if "assembly" in problem or " asm " in problem:
        return "assembly"
    return "native-source"


def nearby(judge, body, first):
    lines = []
    for line in judge.disasm(body, 0):
        address, separator, text = line.strip().partition(":")
        if separator and re.fullmatch("[0-9a-f]+", address):
            lines.append({"offset": int(address, 16), "text": " ".join(text.split())})
    position = next((i - 1 for i, row in enumerate(lines) if row["offset"] > first), len(lines) - 1)
    start = max(0, min(position - 3, len(lines) - 8))
    return lines[start:start + 8]


def difference(judge, obj, row, allow_listing):
    symbol, size = row.get("symbol"), row.get("size")
    if not symbol or type(size) is not int or not 0 < size < 1024**2:
        return None
    try:
        compiled, relocs = judge.read_body(obj, symbol)
        if len(compiled) > size and all(byte == 0xCC for byte in compiled[size:]):
            compiled = compiled[:size]
        old = judge.build.read_target_bytes(int(row["rva"], 16), size)
        left = judge.masked(compiled, relocs, max(len(compiled), size))[:len(compiled)]
        right = judge.mask_like(old, left, relocs, size)
        first = next((i for i, pair in enumerate(zip(left, right)) if pair[0] != pair[1]),
                     min(len(left), len(right)) if len(left) != len(right) else None)
        result = {"first": first, "compiled_size": len(compiled), "retail_size": size}
        if allow_listing and first is not None:
            result["compiled_listing"] = nearby(judge, compiled, first)
        return result
    except (OSError, KeyError, TypeError, ValueError):
        return None


def _owners_for(git, judge, base):
    """Build Owners from verified in-memory `judge.MAP` when it matches `base`, else load from git."""
    doc = getattr(judge, "MAP", None)
    bare = getattr(judge, "BARE", None)
    if (isinstance(doc, dict) and isinstance(doc.get("objects"), list) and isinstance(doc.get("rows"), list)
            and bare is not None and str(bare) == str(git.path)):
        try:
            if git.rev("refs/heads/main") == base:
                owners = Owners.__new__(Owners)
                obj_index = {}
                for obj in doc["objects"]:
                    identity = obj["object_id"]
                    if identity in obj_index:
                        raise ValueError("The trusted owner map repeats an object identity.")
                    obj_index[identity] = obj.get("tu")
                owners.functions = {}
                owners.metadata = {}
                for row in doc["rows"]:
                    address = row.get("rva")
                    if not isinstance(address, str) or not _PD_ADDRESS.fullmatch(address):
                        continue
                    rva = int(address, 16)
                    owners.metadata[rva] = {"name": row.get("name"), "size": row.get("size")}
                    if row.get("role") != "owned":
                        continue
                    if rva in owners.functions:
                        raise ValueError("The trusted owner map repeats an owned function address.")
                    owners.functions[rva] = (obj_index.get(row.get("object")), row.get("name") or "", row.get("size"))
                return owners
        except Exception:
            pass
    return Owners(git, base)


def _archive_args(revision):
    return ("archive", "--format=tar", revision, "--", "src", "include")


def _projection_key(git, revision):
    # Only the job's private bare repo and full object IDs are stable. Git
    # reads committed attributes from the revision, but local settings and
    # external attributes can also change what gets exported.
    if not isinstance(revision, str) or not HEX40.fullmatch(revision) or not hasattr(git, "path"):
        return None
    env = git_environment()
    repo = Path(git.path)
    settings = [repo / "config", repo / "info/attributes"]
    if "HOME" in env:
        settings.append(Path(env["HOME"]) / ".config/git/attributes")
    stamps = []
    for path in settings:
        try:
            stat = path.stat()
        except FileNotFoundError:
            stamps.append(None)
        except OSError:
            return None
        else:
            stamps.append((stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
    return (str(repo), getattr(git, "hooks", None), revision, tuple(env.items()), tuple(stamps))


class _Includes(Mapping):
    """Resolve paths against the full index, but scan directives only on first use."""

    def __init__(self, files):
        self._files = files
        self._labels = {}

    def __contains__(self, path):
        return path in self._files

    def __iter__(self):
        return iter(self._files)

    def __len__(self):
        return len(self._files)

    def __getitem__(self, path):
        if path not in self._labels:
            self._labels[path] = tuple(
                m[1].decode("utf-8", "surrogateescape")
                for line in self._files[path].splitlines()
                if b"#" in line and (m := _PD_INCLUDE.match(line))
            )
        return self._labels[path]


class _LazyRealHeaders:
    """Exact drop-in equivalent of `RealHeaders` that parses headers lazily on closure demand."""
    def __init__(self, git, tree, definitions, shared_memo=None, *, archives=None, sources=None):
        saved = archives.pop(_projection_key(git, tree), None) if archives else None
        if saved is not None and saved[0] is git:
            raw = saved[1]
        else:
            raw = git.run(*_archive_args(tree)).stdout
        if len(raw) > _FI_MAX_ARCHIVE:
            raise ValueError("The exact source tree exceeds the progress census limit.")
        self._definitions = definitions
        self._memo = {} if shared_memo is None else shared_memo
        files = {}
        self._raw_headers = {}
        self._classes = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            for entry in archive:
                name = entry.name
                if not entry.isfile() or not safe_path(name):
                    continue
                with archive.extractfile(entry) as stream:
                    content = stream.read()
                # progress() only queries an owner present on this side. Its
                # closure can visit any accepted include/ path, including
                # a Draft that itself includes real headers.
                if sources is None or name in sources or name.startswith("include/"):
                    files[name] = content
                if name.startswith("include/") and not name.startswith(_PD_DRAFT) and name.lower().endswith(_FI_REAL_HEADERS):
                    self._raw_headers[name] = content
        self.includes = _Includes(files)
        self._closures = {}

    def _classes_for(self, header):
        found = self._classes.get(header)
        if found is not None:
            return found
        raw = self._raw_headers.get(header)
        if raw is None:
            return ()
        sig = hashlib.sha256(raw).digest()
        parsed = self._memo.get(sig)
        if parsed is None:
            parsed = self._definitions(raw.decode("utf-8", "replace"))
            self._memo[sig] = parsed
        self._classes[header] = parsed
        return parsed

    def resolve(self, origin, label):
        token = label.replace("\\", "/")
        for path in (token, "include/" + token, posixpath.join(posixpath.dirname(origin), token)):
            candidate = posixpath.normpath(path)
            if candidate in self.includes and candidate.startswith("include/"):
                return candidate
        return None

    def closure(self, owner):
        if owner in self._closures:
            return self._closures[owner]
        stack = [owner]
        seen = set()
        while stack:
            path = stack.pop()
            for label in self.includes.get(path, ()):
                child = self.resolve(path, label)
                if child and child not in seen:
                    seen.add(child)
                    stack.append(child)
        # Keep the cache on this revision. A process-wide method cache
        # would keep every archived file alive after its report is done.
        if len(self._closures) < 4096:
            self._closures[owner] = seen
        return seen

    def ready(self, owner, name):
        if not _fi_is_named_tu(owner) or owner not in self.includes:
            return False
        if _FI_GLOBAL.match(name):
            return True
        member = _FI_MEMBER.match(name)
        return bool(member) and sum(member[1] in self._classes_for(header)
                                    for header in self.closure(owner)) == 1


def verify_transported_partials(table, findings):
    """Each TU's transported PARTIAL facts equal the complete paired reduction's facts for that TU."""
    expected = {}
    for fact in findings:
        expected.setdefault(fact["path"], set()).add(
            (fact["rva"], fact["reason"], fact["before_tenths"], fact["after_status"], fact["after_tenths"]))
    for path, item in table.items():
        if "partial_regressed" in item and {tuple(row) for row in item["partial_regressed"]} != expected.get(path, set()):
            raise ValueError("A transported PARTIAL regression fact differs from the complete paired reduction.")


def edited_items(git, judge, base, tip, owners=None):
    """(owners, edited() items) for base..tip, computed once per job and shared by the drift facts and the report."""
    owners = _owners_for(git, judge, base) if owners is None else owners
    adapter = SimpleNamespace(ANNOT=judge.ANNOT, land_gate9=SimpleNamespace(diff_lines=diff_lines))
    return owners, edited(git, adapter, base, tip, owners)


def resolve_object_drift(plan, rollout, old, new, gained):
    """The one strict-versus-ordinary resolution over a complete side pair (compact_extras.evaluate_object_drift)."""
    fields, scopes = plan_policy(plan), policy_tus(plan)
    return evaluate_object_drift(new, total_gained=gained, cleanup_class=fields["cleanup_class"],
                                 drift_policy=fields["drift_policy"],
                                 identity_strict_tus=scopes["identity_strict_tus"],
                                 trusted_attested_tus=scopes["trusted_attested_tus"],
                                 class_b_tus=scopes["class_b_tus"],
                                 object_drift_mode=rollout["object_drift_mode"], base_tables=old)


def drift_summary(drift):
    """The verdict's bounded, source-free object-drift record."""
    return {"all_objects_identical": drift["all_objects_identical"],
            "trusted_drift_used": drift["trusted_drift_used"],
            "object_drift_violations": [dict(item) for item in drift["findings"][:16]]}


def make_report(git, judge, plan, tip, old, new, find_object, *, lookup_difference=None, archives=None,
                details=None, owners=None, scope=None):
    from header_definitions import global_class_defs

    base = plan["base"]
    rollout = check_rollout(plan)
    # The edited scope comes first: PARTIAL facts name edited and collateral rows, and a paired reduction (any
    # edited_scope, even empty) refuses incomplete evidence. A caller that already computed it passes it in.
    if scope is None:
        owners, scope = edited_items(git, judge, base, tip, owners)
    elif owners is None:
        raise ValueError("An edited scope needs the owners it was computed with.")
    edited_scope = edited_scope_pairs(scope)
    trusted = trusted_tus(plan)
    indexed_old, indexed_new = index(old), index(new)
    counts, rules, hints = reduction(indexed_old, indexed_new, edited_scope=edited_scope,
                                     object_drift_mode=rollout["object_drift_mode"], trusted_attested_tus=trusted)
    findings, _allowed = partial_regressions(indexed_old, indexed_new, edited_scope=edited_scope,
                                             trusted_attested_tus=trusted)
    verify_transported_partials(new, findings)
    # Object drift resolves once over this complete pull request with its full gain. A merge-queue shard is never the
    # complete group: merge_queue_report.py resolves the group's drift, so a shard refuses nothing for it here.
    drift = resolve_object_drift(plan, rollout, old, new, counts["gained"])
    if plan.get("sharded") is not True:
        rules |= drift["rules"]
        hints.extend(drift["hints"])
    craft = craft_counts(indexed_old, indexed_new)
    state = {"new": indexed_new, "gains": counts["gained"], "jt": plan["request_paths"],
             "kind": "regression" if rules else "ok"}
    changed = set(plan["changed_paths"])
    prior = {"base_results": indexed_old, "results": new}
    def first_difference(path, row, _raw, own):
        if lookup_difference:
            return lookup_difference(path, row, own)
        obj = find_object(path)
        return difference(judge, obj, row, own) if obj else None

    report = from_landing(state, prior, changed, first_difference, owners,
                          edited=edited_display_items(scope, owners))
    header_memo = {}
    old_headers = _LazyRealHeaders(git, base, global_class_defs, header_memo, archives=archives, sources=indexed_old)
    new_headers = _LazyRealHeaders(git, tip, global_class_defs, header_memo, archives=archives, sources=indexed_new)

    def finished(address, after):
        tree = new_headers if after else old_headers
        source, name, _ = owners.functions[address]
        return tree.ready(source, name)

    report["progress"] = progress(indexed_old, indexed_new, owners.path, finished,
                                  drafts_in_use(git, base), drafts_in_use(git, tip))
    report["progress"]["lost"] = max(report["lost_count"], report["progress"]["lost"])
    report["codes"] = sorted(rules)
    clean = public_projection(report, changed)
    clean["messages"] = list(dict.fromkeys(hints))[:8]
    extra = [(path, item["emitted_data"]) for path, item in sorted(new.items()) if item.get("emitted_data")]
    if extra:
        clean["emitted_data"] = {"count": sum(item["count"] for _, item in extra),
                                 "rows": [{"path": path, **item} for path, item in extra[:8]]}
    functions = [{"path": row["path"], "line": row["line"], "function": row["function"],
                  "rva": row["rva"], "before": row["old"], "after": row["new"]}
                 for row in clean["edited"]]
    clean["craft"] = craft
    if details is not None:
        details.update(rules=set(rules), partial_regressed=findings, edited_scope=edited_scope, object_drift=drift)
    return clean, counts, functions


def bounded_partials(findings, limit=64):
    """The first PARTIAL regression facts for the verdict artifact (source-free; edited and collateral)."""
    return [dict(fact) for fact in findings[:limit]]


@contextmanager
def memoized_projection(*, keep_archives=False):
    """Share verified compiler inputs within one job. Only narrow reports need the tar bytes."""
    import base_cache as base_cache_mod
    built, packed = {}, {}
    archives = {} if keep_archives else None
    orig_m_proj = canary_measure.projection
    orig_m_pack = canary_measure.pack_sources
    orig_b_proj = base_cache_mod.projection

    def cached_projection(git, revision):
        key = _projection_key(git, revision)
        if key is None:
            return orig_m_proj(git, revision)
        saved = built.get(key)
        if saved is not None and saved[0] is git:
            return saved[1]

        # The census has its own file policy and archive limit. Save the
        # original input, never a reconstruction from compiler-selected files.
        raw = None

        def run(*args, **kwargs):
            nonlocal raw
            result = git.run(*args, **kwargs)
            if not kwargs and args == _archive_args(revision):
                raw = result.stdout
            return result

        value = orig_m_proj(SimpleNamespace(run=run), revision)
        if raw is not None and key == _projection_key(git, revision):
            built[key] = (git, value)
            if archives is not None:
                archives[key] = (git, raw)
        return value

    def cached_pack(files):
        key = id(files)
        if key not in packed or packed[key][0] is not files:
            packed[key] = (files, orig_m_pack(files))
        return packed[key][1]

    canary_measure.projection = base_cache_mod.projection = cached_projection
    canary_measure.pack_sources = cached_pack
    try:
        yield archives
    finally:
        canary_measure.projection = orig_m_proj
        canary_measure.pack_sources = orig_m_pack
        base_cache_mod.projection = orig_b_proj


@contextmanager
def _with_asm_allowance(git, base):
    previous = canary_measure.CONFIG
    asm = "asm_allowlist.json"
    if git.run("cat-file", "-e", f"{base}:config/{asm}", check=False).returncode == 0:
        canary_measure.CONFIG = (*previous, asm)
    try:
        yield
    finally:
        canary_measure.CONFIG = previous


_ORIG_MEASURE = canary_measure.measure


def _measure_fast(git, judge, side, plan, tools, job, *, timing=None):
    if (canary_measure.measure is not _ORIG_MEASURE
            or len(plan["request_paths"]) <= 1 or os.name != "posix"):
        if timing is None:
            return canary_measure.measure(git, judge, side, plan, tools, job)
        return canary_measure.measure(git, judge, side, plan, tools, job, timing=timing)
    started = monotonic()
    try:
        sources, hashes, rows, results, compile_s = canary_measure.compile_batch_rpc(git, side, plan)
    except Exception:
        if timing is not None:
            timing["compile"] = monotonic() - started
        raise
    return judge_compiled_fast(
        git, judge, side, plan, tools, job, sources, hashes, rows, results,
        timing=timing, compile_seconds=compile_s,
    )


def measure_batch(git, judge, side, plan, tools, job, *, timing=None, resolve_local=True, providers=None):
    """Preserve the optional assembly allowances from the protected base. A sharded route passes
    resolve_local=False: a chunk is never a complete side, so only the join resolves select-any extras."""
    with _with_asm_allowance(git, plan["historical_base"]):
        cache_dir = os.environ.get("BFME_BASE_CACHE") if side == "base" else None
        if cache_dir:
            import base_cache
            results = base_cache.measure_base_with_cache(
                git, judge, plan, tools, job, cache_dir,
                measure_fn=_measure_fast, timing=timing,
            )
        else:
            results = _measure_fast(git, judge, side, plan, tools, job, timing=timing)
        if resolve_local:
            resolve_extras(judge, plan, results, git=git, providers=providers)
        return results


def measure_pair(git, judge, plan, tools, base_job, head_job, *, resolve_local=True, providers=None,
                 capture_facts=False, **options):
    """capture_facts records each TU's pre-resolution select-any facts before any resolution; a sharded route
    passes resolve_local=False and resolves the complete sides at its join."""
    old, new = _measure_pair(git, judge, plan, tools, base_job, head_job, **options)
    if capture_facts:
        for results, job in ((old, base_job), (new, head_job)):
            for path, result in results.items():
                result["select_any_facts"] = select_any_facts(result, judge=judge, obj=object_file(job, path))
    if resolve_local:
        for results in (old, new):
            resolve_extras(judge, plan, results, git=git, providers=providers)
    return old, new


def resolve_extras(judge, plan, results, *, git=None, providers=None):
    """providers: pre-resolved [tu, owner, rva, symbol, link_index] witness rows bound in the plan; None reads the
    legacy inline plan["select_any"] through the judge's ledger."""
    if any(extra.get("select_any_candidate") for result in results.values()
           for extra in result.get("rejected_extras", ())):
        if providers is not None:
            providers = [(tu, {"owner": owner, "object": owner, "rva": rva, "symbol": symbol,
                               "link_index": link_index}) for tu, owner, rva, symbol, link_index in providers]
        else:
            if (plan.get("select_any") and getattr(judge, "MAP", None) is None
                    and git is not None and plan.get("historical_base")):
                judge.MAP = judge.json.loads(
                    git.run("cat-file", "blob", f"{plan['historical_base']}:config/map.json").stdout
                )
            providers = witnesses(plan["select_any"], judge) if plan.get("select_any") else ()
        judge.resolve_batch_extras(results, providers)


def saved_witnesses(directory, plan):
    """The plan's bound select-any witness artifact (an explicitly empty set is valid; a missing or changed file is
    an error). None selects a legacy plan's inline select_any field."""
    binding = plan.get("select_any_witnesses")
    if binding is None:
        return None
    return load_witnesses(directory, binding, base=plan["base"])


def _measure_pair(git, judge, plan, tools, base_job, head_job, *,
                 cache_dir=None, base_timing=None, head_timing=None,
                 base_cache_stats=None, base_basename_index=None):
    """Compile uncached base and head sides concurrently across host vCPUs, then judge across vCPUs."""
    if cache_dir is None:
        cache_dir = os.environ.get("BFME_BASE_CACHE")
    with _with_asm_allowance(git, plan["historical_base"]):
        base_cache_state = None
        if cache_dir:
            import base_cache
            cache_root, base_sources, base_hashes, hit_payloads, missed_rows = base_cache.plan_base_cache(
                git, plan, tools, cache_dir, index=base_basename_index,
            )
            if cache_root is not None:
                base_cache_state = (base_cache, cache_root, base_sources, base_hashes, hit_payloads, missed_rows)
                base_plan = (
                    dict(plan, request_paths=[r["tu"] for r in missed_rows],
                         compile=dict(plan["compile"], base=missed_rows))
                    if missed_rows else None
                )
            else:
                base_plan = plan
        else:
            base_plan = plan
        head_plan = plan
        base_count = len(base_plan["compile"]["base"]) if base_plan else 0
        head_count = len(head_plan["compile"]["head"])
        workers = canary_measure.compile_workers(base_count + head_count)

        if base_plan is None:
            base_cache_mod, cache_root, base_sources, base_hashes, hit_payloads, missed_rows = base_cache_state
            old = base_cache_mod.finish_base_cache(
                git, judge, plan, tools, base_job, cache_root, base_sources, base_hashes,
                hit_payloads, missed_rows, {}, timing=base_timing,
                index=base_basename_index, stats=base_cache_stats,
            )
            new = _measure_fast(git, judge, "head", head_plan, tools, head_job, timing=head_timing)
            return old, new

        if workers <= 1:
            # Concurrency cap of 1: base and head carry distinct source projections, so run one RPC per side serially.
            if base_cache_state is not None:
                base_cache_mod, cache_root, base_sources, base_hashes, hit_payloads, missed_rows = base_cache_state
                miss_timing = {} if base_timing is not None else None
                try:
                    miss_results = _measure_fast(git, judge, "base", base_plan, tools, base_job, timing=miss_timing)
                finally:
                    if base_timing is not None and miss_timing:
                        base_timing.update(miss_timing)
                old = base_cache_mod.finish_base_cache(
                    git, judge, plan, tools, base_job, cache_root, base_sources, base_hashes,
                    hit_payloads, missed_rows, miss_results, timing=base_timing,
                    compile_s=(miss_timing or {}).get("compile", 0.0),
                    compare_s=(miss_timing or {}).get("compare", 0.0),
                    index=base_basename_index, stats=base_cache_stats,
                )
            else:
                old = _measure_fast(git, judge, "base", base_plan, tools, base_job, timing=base_timing)
            new = _measure_fast(git, judge, "head", head_plan, tools, head_job, timing=head_timing)
            return old, new

        b_sources, b_hashes, b_rows, b_packed = canary_measure.prepare_compile_side(git, "base", base_plan)
        h_sources, h_hashes, h_rows, h_packed = canary_measure.prepare_compile_side(git, "head", head_plan)
        profile = plan["profile_sha256"]

        def build_chunks(rows, max_chunks):
            count = max(1, min(len(rows), max_chunks))
            groups = [[(i, rows[i]) for i in range(slot, len(rows), count)] for slot in range(count)]
            return [g for g in groups if g]

        total_rows = len(b_rows) + len(h_rows)
        b_slots = max(1, min(len(b_rows), (workers * len(b_rows) + total_rows // 2) // total_rows))
        if b_slots >= workers:
            b_slots = workers - 1
        h_slots = max(1, min(len(h_rows), workers - b_slots))
        b_chunks = build_chunks(b_rows, b_slots)
        h_chunks = build_chunks(h_rows, h_slots)
        b_results = [None] * len(b_rows)
        h_results = [None] * len(h_rows)
        started = monotonic()
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                tasks = []
                for chunk in b_chunks:
                    fut = pool.submit(canary_measure.execute_compile_rpc, profile, b_packed, [r for _, r in chunk])
                    tasks.append(("base", chunk, fut))
                for chunk in h_chunks:
                    fut = pool.submit(canary_measure.execute_compile_rpc, profile, h_packed, [r for _, r in chunk])
                    tasks.append(("head", chunk, fut))
                for side_name, chunk, fut in tasks:
                    out_list = b_results if side_name == "base" else h_results
                    for (orig_idx, _), value in zip(chunk, fut.result(), strict=True):
                        out_list[orig_idx] = value
        finally:
            wall_compile = monotonic() - started
            if base_timing is not None:
                base_timing["compile"] = wall_compile

        if base_cache_state is not None:
            base_cache_mod, cache_root, base_sources, base_hashes, hit_payloads, missed_rows = base_cache_state
            miss_timing = {} if base_timing is not None else None
            miss_results = judge_compiled_fast(
                git, judge, "base", base_plan, tools, base_job, b_sources, b_hashes, b_rows, b_results,
                timing=miss_timing, compile_seconds=wall_compile,
            )
            old = base_cache_mod.finish_base_cache(
                git, judge, plan, tools, base_job, cache_root, base_sources, base_hashes,
                hit_payloads, missed_rows, miss_results, timing=base_timing,
                compile_s=(miss_timing or {}).get("compile", 0.0),
                compare_s=(miss_timing or {}).get("compare", 0.0),
                index=base_basename_index, stats=base_cache_stats,
            )
        else:
            old = judge_compiled_fast(
                git, judge, "base", base_plan, tools, base_job, b_sources, b_hashes, b_rows, b_results,
                timing=base_timing, compile_seconds=wall_compile,
            )
        new = judge_compiled_fast(
            git, judge, "head", head_plan, tools, head_job, h_sources, h_hashes, h_rows, h_results,
            timing=head_timing, compile_seconds=0.0,
        )
        return old, new

def main(admission, out):
    admission, out = Path(admission), Path(out)
    plan_path = admission / "plan.json"
    plan, decision = validate_binding(read(plan_path, 18 * 1024**2)), read(admission / "decision.json", 4096)
    with plan_path.open("rb") as raw_plan:
        plan_hash = hashlib.file_digest(raw_plan, "sha256").hexdigest()
    if decision.get("plan") != plan_hash or any(decision.get(key) != plan[key] for key in ("repo", "base", "head", "tree", "number")):
        raise ValueError("The protected intake receipt and its plan differ.")
    # The rollout bound before the plan hash is this run's repository rollout: no mixed mode, no stale generation.
    rollout = check_rollout(plan, drift_rollout(os.environ))
    check_rollout(decision, rollout)
    # The drift policy and cleanup class are bound the same way: the decision repeats the plan's exactly.
    drift_fields = plan_policy(plan)
    check_policy(decision, drift_fields)
    run = run_binding(os.environ)
    if plan["base"] != os.environ["GITHUB_SHA"] or len(plan["request_paths"]) > 8:
        raise ValueError("This workflow requires the admitted protected revision and at most eight translation units.")
    if not plan["request_paths"] or sorted(set(plan["request_paths"])) != plan["request_paths"]:
        raise ValueError("The admitted translation-unit list is invalid.")
    # A merge-queue shard is never the complete group: its report resolves select-any extras over every shard.
    sharded = plan.get("sharded", False)
    if type(sharded) is not bool:
        raise ValueError("The protected plan has a malformed shard marker.")
    witnesses = None if sharded else saved_witnesses(admission, plan)
    trusted = trusted_tus(plan)
    baseline = (Path.cwd() / "baseline/game.dat").resolve(strict=True)
    pin(baseline, PIN["baseline_sha256"])
    roots = audit(PIN)
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="bfme-managed-check-") as name:
        work = Path(name)
        git = shard_repository(Git, work / "source.git", plan["base"])
        alternate = (Path.cwd() / ".git/objects").resolve(strict=True)
        (git.path / "objects/info/alternates").write_text(str(alternate) + "\n")
        if Git(Path.cwd() / ".git").rev("HEAD") != plan["base"]:
            raise ValueError("The trusted comparator did not receive the admitted main commit.")
        git.run("update-ref", "refs/heads/main", plan["base"])
        tip = reconstruct(git, plan)
        judge = protected_judge(work / "home", roots, baseline)
        judge.BARE = git.path
        with memoized_projection(keep_archives=True) as archives:
            native = dict(plan, historical_base=plan["base"], historical_head=tip,
                          compile={side: native_commands(git, judge, rev, plan["request_paths"], roots)
                                   for side, rev in (("base", plan["base"]), ("head", tip))})
            old, new = measure_pair(git, judge, native, roots, work / "base", work / "head",
                                    resolve_local=not sharded, providers=witnesses, capture_facts=True)
        git.release_ledgers()
        attach_blockers(judge, work / "base", old, include_symbols=False)
        attach_blockers(judge, work / "head", new, baseline=old, include_symbols=True)
        objects = [(path, *(work / side / "obj" / (path.replace("/", "_") + ".obj")
                            for side in ("base", "head"))) for path in plan["request_paths"]]
        record_pairs(judge, work / "head", objects, new)
        # The edited scope is computed once for the job: the drift facts and the report both read it.
        owners, scope = edited_items(git, judge, plan["base"], tip)
        # Mandatory paired facts and their validation run here, unconditionally and before the report: never behind
        # an optional export and never inside its exception handler.
        for path in plan["request_paths"]:
            check_gate_budget(old[path]["gates"])
            check_gate_budget(new[path]["gates"])
            head_obj = object_file(work / "head", path)
            new[path].update(paired_fields(judge, path, old[path], new[path], object_file(work / "base", path),
                                           head_obj, trusted_attested_tus=trusted,
                                           edited_scope=tu_scope(scope, path),
                                           head_headers=head_header_texts(work / "head", head_obj)))
            check_side_record(old[path], "parent")
            check_side_record(new[path], "candidate")
        details = {}
        report, counts, functions = make_report(git, judge, plan, tip, old, new,
            lambda path: work / "head/obj" / (path.replace("/", "_") + ".obj"), archives=archives, details=details,
            owners=owners, scope=scope)
        receipt = group_receipt(plan, plan_hash, rollout, run, old, new, details["rules"]) if sharded else None
        if advisory_root := os.environ.get("BFME_INLINE_EXPORT"):
            try:
                from inline_payload import narrow
                matrix_sha = narrow(plan, native, {"base": old, "head": new}, work, advisory_root)
                with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
                    stream.write("inline_matrix_sha=" + matrix_sha + "\n")
            except Exception:
                print("Inline virtual advisory evidence is unavailable for this run.", file=sys.stderr)
        if h5_root := os.environ.get("BFME_H5_EXPORT"):
            # Header layout evidence (H5), behind the header switch. A failure here never changes the comparison.
            try:
                sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "header-witness"))
                from h5_bridge import from_compare
                if from_compare(plan, native, old, new, work, git, tip, roots, h5_root):
                    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
                        stream.write("h5=yes\n")
            except Exception:
                print("Header layout evidence is unavailable for this run.", file=sys.stderr)
    out.mkdir(mode=0o700)
    write(out / "verdict.json", {key: plan[key] for key in ("version", "repo", "number", "base", "head", "tree")}
          | {"plan": plan_hash, "report": report, "counts": counts, "functions": functions, "run": run,
             "partial_regressed": bounded_partials(details["partial_regressed"])} | rollout | drift_fields
          | drift_summary(details["object_drift"]))
    if receipt is not None:
        write(out / "receipt.json", receipt)
        if (out / "receipt.json").stat().st_size > MAX_RECEIPT:
            raise ValueError("The mandatory merge-queue receipt exceeded its size allowance.")


def group_receipt(plan, plan_hash, rollout, run, old, new, rules):
    """A merge-queue shard's mandatory, source-free receipt: pre-resolution tables of both sides (with the head's
    paired facts) and the refusals decided without select-any resolution. The report rebuilds the rest."""
    binding = {key: plan[key] for key in ("repo", "number", "base", "head", "tree")} | {"plan": plan_hash}
    receipt = {"schema": RECEIPT_SCHEMA, "run": run, "binding": binding, **rollout,
               "tables": {"base": {path: receipt_record(old[path], "parent") for path in plan["request_paths"]},
                          "head": {path: receipt_record(new[path], "candidate") for path in plan["request_paths"]}},
               "independent_rules": sorted(set(rules) - RESOLVED_RULES)}
    check_group_receipt(receipt, run=run, binding=binding, rollout=rollout)
    if len(encoded(receipt)) > MAX_RECEIPT:
        raise ValueError("The mandatory merge-queue receipt exceeded its size allowance.")
    return receipt


if __name__ == "__main__":
    main(*sys.argv[1:])

