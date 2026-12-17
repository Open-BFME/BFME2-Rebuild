"""Header layout evidence (H5) on the wide route, run in the wide-join job after the declaration probe.

Usage: h5_wide.py ADMITTED_PLAN_DIR OUTPUT_DIR

The wide route compiles in shards, so the head objects of newly matched functions are not here. Before choosing the
few translation units this step compiles in, it computes, on both sides, the reverse include closure of every changed
header (case-insensitive, through quoted and angle includes and the project include directories) and the distinct
effective compile contexts (/D, /Zp, /GR, /J, /Zc:wchar_t) of the includers, then seeds the probe hosts with at
least one known includer per changed header and per context before filling the rest of the budget. An unresolved
include that could be one of those headers, a context or header count over the budget, a downstream class that embeds
or derives from a changed class, or an edit outside a class body (macro, typedef, pack, include) that reaches an
includer holds at the top level of the receipt.

A change whose classes keep their shape passes. A moved member holds (it needs a witness, which the narrow route
gives). A retyped member is remeasured: every planned unit (not only the sampled ones) that mentions the member is a
candidate; one or two are measured base and head into the isolated work/remeasure directory, and their already-proven
MATCH rows witness monotonic refinements only. Writes OUTPUT_DIR/header-h5.json, bound to this run attempt exactly as
the narrow route binds it.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
for extra in (HERE.parent / "managed-check", HERE.parent / "managed-nt2"):
    sys.path.insert(0, str(extra))
sys.path.insert(0, str(HERE))

import h5_bridge  # noqa: E402
import h5_evidence  # noqa: E402

BUDGET = 6
MAX_REMEASURE = 2
INCLUDE = re.compile(rb'^[ \t]*#[ \t]*include[ \t]*(?:"([^"\r\n]+)"|<([^>\r\n]+)>)', re.M)
CONTEXT_FLAG = re.compile(r"-(?:D[A-Za-z_]\w*(?:=\w*)?|U[A-Za-z_]\w*|Zp[1248]?|GR-?|J|Zc:wchar_t-?)\Z")
HEADER_SUFFIX = (".h", ".hpp", ".hh", ".inl", ".inc", ".tbl")


def include_graph(files, directories):
    """{path: [resolved project paths]} and {path: [unresolved include names]}; resolution is case-insensitive
    (the compiler runs on a case-insensitive file system) through the including file's directory, then each project
    include directory."""
    folded = {path.casefold(): path for path in files}
    edges, unresolved = {}, {}
    for path, data in files.items():
        here = path.rsplit("/", 1)[0] if "/" in path else ""
        resolved, missing = [], []
        for quoted, angled in INCLUDE.findall(data):
            name = (quoted or angled).decode("ascii", "replace").replace("\\", "/")
            bases = ([here] if quoted else []) + list(directories)
            hit = None
            for base in bases:
                parts = [part for part in f"{base}/{name}".split("/") if part not in ("", ".")]
                stack = []
                for part in parts:
                    if part == "..":
                        if stack:
                            stack.pop()
                    else:
                        stack.append(part)
                hit = folded.get("/".join(stack).casefold())
                if hit:
                    break
            if hit:
                resolved.append(hit)
            else:
                missing.append(name)
        edges[path], unresolved[path] = resolved, missing
    return edges, unresolved


def reverse_closure(edges, header):
    """Every file that includes `header`, directly or through other files."""
    parents = {}
    for path, targets in edges.items():
        for target in targets:
            parents.setdefault(target, set()).add(path)
    seen, todo = set(), [header]
    while todo:
        for parent in parents.get(todo.pop(), ()):
            if parent not in seen:
                seen.add(parent)
                todo.append(parent)
    return seen


def context_key(row):
    """The flags that can change a class layout or a type identity between two includers."""
    return tuple(sorted(flag for flag in row.get("flags", ()) if isinstance(flag, str) and CONTEXT_FLAG.fullmatch(flag)))


def project_directories(rows):
    out = ["include", "src"]
    for row in rows:
        for flag in row.get("flags", ()):
            if isinstance(flag, str) and flag.startswith("-I") and flag[2:].split("/")[0] in ("include", "src"):
                if flag[2:] not in out:
                    out.append(flag[2:])
    return out


def select(plan, sides, rows_of, budget=BUDGET):
    """Choose the probe hosts before any sampling. sides: {"base": {path: bytes}, "head": {path: bytes}} (the full
    source projections). rows_of(paths) -> {path: compile row} on the head side. Returns (paths, hosts, held):
    paths the planned units to compile (seeds first), hosts {header: [unit per distinct context]}, held top-level
    reasons."""
    headers = [path for path in plan["changed_paths"] if path.startswith("include/")]
    request_paths = list(plan["request_paths"])
    order = {path: index for index, path in enumerate(request_paths)}
    held, hosts, seeds = [], {}, []
    rows = rows_of(request_paths)
    directories = project_directories(rows.values())
    includers = {}
    for side, files in sides.items():
        edges, unresolved = include_graph(files, directories)
        for header in headers:
            if header not in files:
                continue
            closure = reverse_closure(edges, header)
            names = {path.rsplit("/", 1)[-1].casefold() for path in closure | {header}
                     if path.lower().endswith(HEADER_SUFFIX)}
            for path, missing in sorted(unresolved.items()):
                risky = [name for name in missing if name.rsplit("/", 1)[-1].casefold() in names]
                if risky and (path in closure or path == header or path in order):
                    held.append(f"{path} includes {risky[0]}, which does not resolve and may be {header} or one "
                                "of its includers.")
                    break
            includers.setdefault(header, set()).update(path for path in closure if path in order)
            texts = {path: files[path] for path in closure if path.lower().endswith(HEADER_SUFFIX)}
            before, after = sides.get("base", {}).get(header), sides.get("head", {}).get(header)
            if side == "head" and before is not None and after is not None:
                changed = h5_evidence.changed_classes(before, after)
                for path, name in h5_evidence.downstream(texts, changed):
                    held.append(f"{name} in {path} embeds or derives from a changed class of {header}; its layout "
                                "needs a downstream remeasure.")
                    break
                edits = h5_evidence.outside_class_edits(before, after)
                if edits and closure:
                    held.append(f"{header}: an edit outside a class ({edits[0][:60]}) reaches "
                                f"{len([p for p in closure if p in order])} planned includers; held for a "
                                "downstream remeasure.")
    for header in headers:
        found = sorted(includers.get(header, ()), key=order.get)
        by_context = {}
        for path in found:
            if path in rows:
                by_context.setdefault(context_key(rows[path]), path)
        if not by_context:
            continue
        chosen = sorted(by_context.values(), key=order.get)
        hosts[header] = chosen
        seeds.extend(path for path in chosen if path not in seeds)
    if len(seeds) > budget:
        held.append(f"{len(seeds)} includer contexts exceed the H5 budget of {budget} units.")
        seeds = seeds[:budget]
        hosts = {header: [path for path in paths if path in seeds] for header, paths in hosts.items()}
    paths = seeds + [path for path in request_paths if path not in seeds][:max(0, budget - len(seeds))]
    return paths, hosts, list(dict.fromkeys(held))


def retype_members(result):
    out = []
    for item in result.get("headers", {}).values():
        for atom in (item.get("layout") or {}).get("atoms") or []:
            if atom.get("kind") == "retype":
                out.append(atom)
    return out


def candidates(plan, sources, members, limit=MAX_REMEASURE):
    """Every planned unit (the whole request list, not the sample) whose text mentions one retyped member."""
    words = [re.compile(rb"\b" + re.escape(atom["identity"].encode("ascii")) + rb"\b") for atom in members]
    found = []
    for path in plan["request_paths"]:
        data = sources.get(path)
        if data is not None and any(word.search(data) for word in words):
            found.append(path)
        if len(found) == limit:
            break
    return found


def run(plan, work, git, tip, judge, tools, request, worker, output, binding, *, native_commands, measure_pair,
        profile):
    """The wide H5 step with its dependencies passed in (tests replace the compiler and the measurement)."""
    projections = {side: worker.projection(git, rev) for side, rev in (("base", plan["base"]), ("head", tip))}
    sides = {side: {path: worker.decode(data, worker.MAX_SOURCE) for path, data in projection[0].items()}
             for side, projection in projections.items()}
    cache = {}

    def rows_of(paths):
        wanted = [path for path in paths if path not in cache]
        if wanted:
            for row in native_commands(git, judge, tip, wanted, tools):
                cache[row["tu"]] = row
        return {path: cache[path] for path in paths if path in cache}

    paths, hosts, held = select(plan, sides, rows_of)
    try:
        native = {"profile_sha256": profile,
                  "compile": {side: native_commands(git, judge, revision, paths, tools)
                              for side, revision in (("base", plan["base"]), ("head", tip))}}
        narrowed = dict(plan, request_paths=paths, h5_hosts=hosts)
        result = h5_bridge.narrow(narrowed, native, {}, {}, work, git, tip, request, worker, output, binding,
                                  held=held)
        members = retype_members(result)
        cands = candidates(plan, sides["head"], members) if members else []
        if not cands:
            return result
        remeasure = Path(work) / "remeasure"
        remeasure_plan = dict(plan, request_paths=cands, historical_base=plan["base"], historical_head=tip,
                              profile_sha256=profile,
                              compile={side: native_commands(git, judge, revision, cands, tools)
                                       for side, revision in (("base", plan["base"]), ("head", tip))})
        old, new = measure_pair(git, judge, remeasure_plan, tools, remeasure / "base", remeasure / "head")
        return h5_bridge.narrow(narrowed, native, old, new, work, git, tip, request, worker, output, binding,
                                obj_root=remeasure / "head" / "obj", extra_rows=remeasure_plan["compile"]["head"],
                                use_proven=True, held=held)
    except (TimeoutError, subprocess.TimeoutExpired, RuntimeError, OSError, ValueError, KeyError) as error:
        # A timeout or an unavailable compiler never passes: the receipt holds at the top level.
        result = {"version": 1, "binding": binding, "headers": {},
                  "held": list(held) + [f"The wide H5 step did not finish ({type(error).__name__}); held."]}
        out = Path(output)
        out.mkdir(mode=0o700, exist_ok=True)
        (out / "header-h5.json").write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
        return result


def main(admitted, output):
    from types import SimpleNamespace

    from common import PIN
    from compare import measure_pair, native_commands
    import measure
    import pool_protocol
    from pool_compare import projection
    from wide import admission, comparison_inputs

    plan, _ = admission(Path(admitted), kinds=("wide", "compile"))
    if not any(path.startswith("include/") for path in plan["changed_paths"]):
        return False
    with comparison_inputs(plan) as (work, git, tip, judge, tools):
        worker = SimpleNamespace(projection=projection, encode=pool_protocol.encode, decode=pool_protocol.decode,
                                 pack_sources=pool_protocol.pack_sources, MAX_OBJECT=pool_protocol.MAX_OBJECT,
                                 MAX_SOURCE=pool_protocol.MAX_FILE, profile=PIN["profile_sha256"], roots=tools)
        binding = {"repo": plan["repo"], **{key: plan[key] for key in ("number", "base", "head", "tree")},
                   "issuer": {"run": os.environ["GITHUB_RUN_ID"], "attempt": os.environ["GITHUB_RUN_ATTEMPT"]}}
        run(plan, work, git, tip, judge, tools, measure.request, worker, output, binding,
            native_commands=native_commands, measure_pair=measure_pair,
            profile=plan.get("profile_sha256") or PIN["profile_sha256"])
    receipt = Path(output) / "header-h5.json"
    if receipt.stat().st_size > h5_bridge.MAX_RECEIPT:
        receipt.unlink()
        return False
    json.loads(receipt.read_text())
    return True


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: h5_wide.py ADMITTED_PLAN_DIR OUTPUT_DIR")
    sys.exit(0 if main(sys.argv[1], sys.argv[2]) else 3)
