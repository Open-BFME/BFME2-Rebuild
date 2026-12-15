"""Run H5 inside the narrow comparison (ci/managed-check/compare.py), where the authenticated head objects, the head
compile rows and the compiler request are in scope. Called like the inline export, behind BFME_H5_EXPORT:

    from h5_bridge import narrow
    narrow(plan, native, old, new, work, git, tip, request, worker, out_root, binding)

  plan     the admitted plan (changed_paths, request_paths, base, ...); plan["h5_hosts"] may name, per changed
           header, the includer translation units to host its probes (one per distinct compile context, the first
           being the primary), as the wide route computes them
  native   plan plus compile={"base": rows, "head": rows} (each row: tu, source, contract, flags, env)
  old/new  measure results per TU: {"rows": [{"rva": "0x...", "status", "credited", "proof", "symbol", ...}], ...}
  work     the comparison's private directory: work/head/obj/<tu with / as _>.obj
  git, tip the protected repository and the reconstructed head commit
  request  the sealed compiler request function (measure.request)
  worker   a namespace of the pool helpers (projection, encode, decode, pack_sources, MAX_OBJECT, MAX_SOURCE),
           profile and roots; passed in so tests can replace the compiler

Layout probes are hosted by a translation unit that already includes the header, compiled with that unit's own
compile row, so they see exactly the compile context of the comparison: the probe's global forward declaration goes
ahead of the unit's first inclusion of the header (after a leading UTF-8 byte order mark), only the probe body is
appended, and the compiler's include list must show the unit read the substituted header. A unit that does not
include the header can never supply the measurement. The witness compiles use the head rows with only the header
(and, for a statement-scoped redirect, the unit) replaced; the reverted compiles of a retype atom ask the worker for
its complete diagnostic summary, which must bind this request, profile, unit, contract and source.

  binding  {"repo", "number", "base", "head", "tree", "issuer": {"run", "attempt"}} of this protected attempt

Writes out_root/header-h5.json: {"version": 1, "binding", "headers": {path: evidence}, "held"}; the caller wraps it
so that a failure here never changes the comparison.
"""
import hashlib
import json
from pathlib import Path

import h5_evidence as h5
import h5_layout as layout
from h5_witness import Held

MAX_HEADERS = 4
MAX_PROBE_HOSTS = 4
TABLE = "config/member_names.tsv"


def credited_rows(old, new):
    """Rows newly credited with proof by this change, per TU, in the form evidence() takes."""
    out = []
    for path, item in sorted(new.items()):
        before = {row["rva"]: row for row in (old.get(path) or {}).get("rows", [])}
        for row in item.get("rows", []):
            prior = before.get(row["rva"], {})
            now_credited = row.get("credited", row.get("status") == "MATCH") and row.get("proof") == "proven"
            was_credited = prior.get("credited", prior.get("status") == "MATCH") and prior.get("proof") == "proven"
            if now_credited and row.get("status") == "MATCH" and not was_credited and row.get("symbol"):
                out.append({"rva": int(row["rva"], 16), "path": path, "symbol": row["symbol"],
                            "before": {"credited": False},
                            "after": {"credited": True, "proof": True, "status": "MATCH"}})
    return out


def proven_rows(old, new):
    """Rows already MATCH with proof on both sides: they can witness a monotonic retype refinement, never a flip
    and never a moved member."""
    out = []
    for path, item in sorted(new.items()):
        before = {row["rva"]: row for row in (old.get(path) or {}).get("rows", [])}
        for row in item.get("rows", []):
            prior = before.get(row["rva"], {})
            both = all(side.get("credited", side.get("status") == "MATCH") and side.get("proof") == "proven"
                       and side.get("status") == "MATCH" for side in (row, prior))
            if both and row.get("symbol"):
                out.append({"rva": int(row["rva"], 16), "path": path, "symbol": row["symbol"],
                            "before": {"credited": True},
                            "after": {"credited": True, "proof": True, "status": "MATCH"}})
    return out


def _wire(native, sources, rows, worker):
    return json.dumps({"version": 1, "profile": native["profile_sha256"], "source": worker.pack_sources(sources),
                       "plan": rows}, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def summary_of(found, row, wire, profile):
    """The worker's complete diagnostic summary for one reverted compile, bound to this exact request."""
    summary = found.get("diagnostic_summary")
    if not isinstance(summary, dict):
        raise Held("the compiler returned no diagnostic summary (the worker image predates it)")
    expected = {"version": 1, "request": hashlib.sha256(wire).hexdigest(), "profile": profile, "tu": row["tu"],
                "contract": row["contract"], "source": row["source"]}
    if any(summary.get(key) != value for key, value in expected.items()):
        raise Held("the diagnostic summary does not bind this request, profile, unit, contract and source")
    return summary


def narrow(plan, native, old, new, work, git, tip, request, worker, out_root, binding, *, obj_root=None,
           extra_rows=(), use_proven=False, held=()):
    """obj_root: where the authenticated head objects are (default work/head/obj; the wide route passes its isolated
    work/remeasure/head/obj). extra_rows: head compile rows of remeasured units. use_proven: pass already-proven MATCH
    rows for monotonic retype atoms. held: top-level holds computed by the caller."""
    headers = [path for path in plan["changed_paths"] if path.startswith("include/")]
    result = {"version": 1, "binding": binding, "headers": {}, "held": list(held)}
    if len(headers) > MAX_HEADERS:
        result["held"].append(f"{len(headers)} headers changed; H5 measures at most {MAX_HEADERS}.")
        headers = []
    rows = credited_rows(old, new)
    proven = proven_rows(old, new) if use_proven else []
    root = Path(obj_root) if obj_root is not None else Path(work) / "head" / "obj"
    head_objects = {}
    for path in sorted({row["path"] for row in rows + proven}):
        obj = root / (path.replace("/", "_") + ".obj")
        if obj.is_file():
            head_objects[path] = obj.read_bytes()
    for row in rows + proven:
        if row["path"] in head_objects:
            row["head_object"] = hashlib.sha256(head_objects[row["path"]]).hexdigest()
    rows = [row for row in rows if "head_object" in row]
    proven = [row for row in proven if "head_object" in row]
    projections = {"base": worker.projection(git, plan["base"]), "head": worker.projection(git, tip)}
    head_rows = {row["tu"]: row for row in native["compile"]["head"]}
    for row in extra_rows:
        head_rows.setdefault(row["tu"], row)
    hosts_plan = plan.get("h5_hosts") or {}

    def show(rev, path):
        done = git.run("show", f"{rev}:{path}", check=False)
        return done.stdout if done.returncode == 0 else None

    try:
        table = layout.read_table(show(plan["base"], TABLE))
    except Held as reason:
        result["held"].append(str(reason))
        table = {}

    def includer_of(side, header, rows):
        """The first planned TU whose own compile on that side read this header (its .includes.json receipt)."""
        for path in plan["request_paths"]:
            listing = Path(work) / side / "obj" / (path.replace("/", "_") + ".obj.includes.json")
            if path not in rows or not listing.is_file():
                continue
            try:
                names = json.loads(listing.read_text())
            except ValueError:
                continue
            if any(str(name).replace("\\", "/").endswith("/" + header) for name in names):
                return path
        return None

    def hosts(side, header):
        rows = {row["tu"]: row for row in native["compile"][side]}
        planned = [path for path in hosts_plan.get(header, ()) if path in rows][:MAX_PROBE_HOSTS]
        if planned:
            return rows, planned, True
        includer = includer_of(side, header, rows)
        receipts = any((Path(work) / side / "obj" / (path.replace("/", "_") + ".obj.includes.json")).is_file()
                       for path in plan["request_paths"])
        if includer is None and receipts:
            raise Held(f"No translation unit on the {side} side compiles {header}; its layout cannot be measured.")
        if includer:
            return rows, [includer], True
        # Without a receipt naming an includer (the wide route without hosts), try a few planned units; each is
        # accepted only when the probe compile's own include list shows it read the substituted header.
        return rows, [path for path in plan["request_paths"] if path in rows][:MAX_PROBE_HOSTS], False

    def compile_probe(side, header, header_bytes, probe_source, rows, candidate, compose=layout.host_unit):
        sources = dict(projections[side][0])
        unit = compose(worker.decode(sources[candidate], worker.MAX_SOURCE), probe_source)
        sources[header] = worker.encode(header_bytes)
        sources[candidate] = worker.encode(unit)
        row = dict(rows[candidate], source=hashlib.sha256(unit).hexdigest())
        reply = request("compile", _wire(native, sources, [row], worker))
        found = (reply.get("results") or [{}])[0]
        if found.get("tu") != candidate:
            raise Held(f"Layout probe for {header} returned an unexpected compiler result on the {side} side.")
        if found.get("status") != "compiled":
            diag = ""
            raw_diag = found.get("diagnostics") or ""
            if isinstance(raw_diag, str):
                first = next((ln.strip() for ln in raw_diag.splitlines() if ln.strip()), "")
                clean = "".join(ch if 32 <= ord(ch) < 127 else " " for ch in first)[:100].strip()
                if clean:
                    diag = f" ({clean})"
            raise Held(f"Layout probe for {header} failed to compile on the {side} side{diag}.")
        read = {tuple(item[:3]) for item in found.get("includes", []) if isinstance(item, (list, tuple))}
        if ("source", header, hashlib.sha256(header_bytes).hexdigest()) not in read:
            raise Held(f"{candidate} does not include {header}; it cannot host its layout probe.")
        return worker.decode(found["artifact"], worker.MAX_OBJECT)

    def probe_compile(side, header_bytes, probe_source, header, compose=layout.host_unit):
        """Compile the probe in the primary host (or the first candidate that includes the header)."""
        rows, candidates, exact = hosts(side, header)
        for candidate in candidates:
            try:
                return compile_probe(side, header, header_bytes, probe_source, rows, candidate, compose)
            except Held:
                if exact:
                    raise
        raise Held(f"No translation unit on the {side} side compiles {header}; its layout cannot be measured.")

    def probe_contexts(side, header_bytes, probe_source, header):
        """The same probe in every further planned host (one per distinct compile context)."""
        rows = {row["tu"]: row for row in native["compile"][side]}
        planned = [path for path in hosts_plan.get(header, ()) if path in rows][:MAX_PROBE_HOSTS]
        return [compile_probe(side, header, header_bytes, probe_source, rows, path) for path in planned[1:]]

    def tu_compile(header, header_bytes, paths):
        sources = dict(projections["head"][0])
        sources[header] = worker.encode(header_bytes)
        wanted = [head_rows[path] for path in paths if path in head_rows]
        reply = request("compile", _wire(native, sources, wanted, worker))
        objects = {}
        for want, value in zip(wanted, reply.get("results", []), strict=True):
            if value.get("tu") != want["tu"] or value.get("status") != "compiled":
                continue
            objects[want["tu"]] = worker.decode(value["artifact"], worker.MAX_OBJECT)
        return objects

    def tu_run(header, header_bytes, path, unit):
        if path not in head_rows:
            raise Held(f"{path} has no head compile row.")
        sources = dict(projections["head"][0])
        sources[header] = worker.encode(header_bytes)
        sources[path] = worker.encode(unit)
        row = dict(head_rows[path], source=hashlib.sha256(unit).hexdigest(), diagnostic_summary=1)
        wire = _wire(native, sources, [row], worker)
        reply = request("compile", wire)
        found = (reply.get("results") or [{}])[0]
        if found.get("tu") != path or found.get("status") not in ("compiled", "error"):
            raise Held(f"The reverted compile of {path} returned an unexpected result.")
        summary = summary_of(found, row, wire, native["profile_sha256"])
        obj = worker.decode(found["artifact"], worker.MAX_OBJECT) if found["status"] == "compiled" else None
        return {"status": found["status"], "object": obj, "summary": summary}

    def unit_sources(paths):
        out = {}
        for path in paths:
            encoded = projections["head"][0].get(path)
            if encoded is not None:
                out[path] = worker.decode(encoded, worker.MAX_SOURCE)
        return out

    witness_paths = sorted({row["path"] for row in rows + proven})
    for header in headers:
        try:
            evidence = h5.evidence(header, show(plan["base"], header), show(tip, header), rows, head_objects,
                                   lambda side, data, source: probe_compile(side, data, source, header),
                                   lambda data, paths: tu_compile(header, data, paths),
                                   tu_run=lambda data, path, unit: tu_run(header, data, path, unit),
                                   proven=proven, table=table, sources=unit_sources(witness_paths),
                                   probe_contexts=lambda side, data, source: probe_contexts(side, data, source,
                                                                                             header),
                                   decl_compile=lambda side, data, source: probe_compile(
                                       side, data, source, header, layout.declaration_unit))
        except Held as reason:
            evidence = {"layout": {"complete": False, "compatible_shape": False, "safe_off": False, "atoms": []},
                        "access": {"reads": []}, "held": [str(reason)]}
        result["headers"][header] = evidence
        conflicts = [item for item in evidence.get("held", []) if "another compile context" in item]
        if conflicts:
            result["held"].append(f"{header}: {conflicts[0]}")
    out = Path(out_root)
    out.mkdir(mode=0o700, exist_ok=True)
    (out / "header-h5.json").write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
    return result


MAX_RECEIPT = 256 * 1024


def from_compare(plan, native, old, new, work, git, tip, roots, out_root, env=None):
    """Called by ci/managed-check/compare.py behind BFME_H5_EXPORT, inside its comparison. Builds the worker from the
    comparison's own modules (already imported there) and binds the receipt to this run attempt. Returns True when a
    bounded receipt was written."""
    import os
    from types import SimpleNamespace

    import measure
    import pool_protocol
    from common import PIN
    from pool_compare import projection

    env = os.environ if env is None else env
    worker = SimpleNamespace(projection=projection, encode=pool_protocol.encode, decode=pool_protocol.decode,
                             pack_sources=pool_protocol.pack_sources, MAX_OBJECT=pool_protocol.MAX_OBJECT,
                             MAX_SOURCE=pool_protocol.MAX_FILE, profile=PIN["profile_sha256"], roots=roots)
    binding = {"repo": plan["repo"], **{key: plan[key] for key in ("number", "base", "head", "tree")},
               "issuer": {"run": env["GITHUB_RUN_ID"], "attempt": env["GITHUB_RUN_ATTEMPT"]}}
    narrow(plan, native, old, new, work, git, tip, measure.request, worker, out_root, binding, use_proven=True)
    receipt = Path(out_root) / "header-h5.json"
    if receipt.stat().st_size > MAX_RECEIPT:
        receipt.unlink()
        return False
    return True
