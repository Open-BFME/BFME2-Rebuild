"""Linking figure: how many of the names the rebuilt program needs are provided, and how each one resolves.

  python3 -B ci/nightly/link_census.py SHARD_ROOT --names ci/nightly/link-names/library-names.txt --out OUT.json
      [--map config/map.json] [--missing-out MISSING.tsv] [--revision SHA] [--sidecar SIDECAR.jsonl[.gz]]
      [--baseline baseline/game.dat --forcers-out FORCERS.json [--projection PROJECTION.json]]
  python3 -B ci/nightly/link_census.py delta OLD_SIDECAR NEW_SIDECAR [--out DELTA.json] [--top N]
      [--allow-names-change]

Reads the symbol tables of every compiled object (`*.obj`) in the given directories and resolves them the way the
link planner does (the vendored planner/resolve.py), against each other and against the names the standard libraries
and import libraries define (listed in the names file). Writes OUT.json:

  needed      distinct names that some rebuilt object refers to (an undefined, weak or forced reference) and that it
              does not define itself; the linker's own built-in names are left out
  missing     the needed names that no rebuilt object and no listed library defines
  provided    needed - missing
  pair        [provided, needed], the form the progress card reads: name coverage. A name defined twice, or reached
              only through an alternate name or a weak default, still counts here
  resolution  how each needed name resolves (see STATUSES); its pair counts only direct providers with compatible
              metadata. It cannot establish which candidate linked or whether their bodies are identical
  revision    the commit every compile shard says it compiled (shard.json), or null when the shards do not agree

For a missing name, its callers (and the referrer counts of --missing-out) are the distinct objects whose reference
stays unresolved; for any other name, the distinct objects that refer to it without defining it.

The model holds a provider where several candidates exist; it never asserts which one LINK selects. With --sidecar
it also writes one record per needed name (callers, providers, the provider chosen or held) for comparing two
pinned revisions with the delta command. The same objects and the same names file always give the same numbers.

With --forcers-out (which needs --revision and --baseline, the retail image checked against its pinned SHA-256 and
read for its exported names, the retail data roots) it also writes emission-forcers.json: the emission-forcer audit
of coff_audit.py over the same complete object set, bound to this run (run id and attempt), to the measured roster
of every judged file (path, blob, header dependencies, compile profile), to the object set and to one
comparable_input_digest over the source trees, the retail data roots, the retained reference-base projection, the
baseline, the compile profiles and the census policy. OUT.json then names that file's digests under
emission_forcers; the sidecar and its schema are unchanged. A forcer audit that cannot run is reported and leaves
no file, never the linking figure unmeasured.
"""
import argparse
import collections
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import sys
import subprocess
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent / "planner"))
sys.path.insert(1, str(Path(__file__).resolve().parent))
import coff_audit  # noqa: E402
import coffsym  # noqa: E402
import resolve  # noqa: E402

LINKER_KNOWN = {"___ImageBase"}
SIDECAR_SCHEMA = "bfme2-link-sidecar/1"
DELTA_SCHEMA = "bfme2-link-delta/1"
MODEL = "static resolution by ci/nightly/planner/resolve.py; where several providers exist LINK selection is not asserted"
# One status per needed name, first match wins:
#   missing           nothing defines it (the census's missing names)
#   multiply_defined  two or more strong definitions, or a strong and a COMDAT one: a real link refuses it
#   ambiguous         candidates whose evidence differs (a strong and a common definition; COMDAT copies with
#                     different selections, kinds or sizes): which bytes link depends on a selection not modelled
#   strong            exactly one strong (non-COMDAT, absolute or no-duplicates COMDAT) definition
#   comdat            one or more COMDAT copies with the same selection, kind and size
#   common            one or more common (communal) definitions and nothing else
#   library           only a listed library defines it
#   alias             no definition of the name; reached only through an /alternatename directive
#   weak_default      no definition of the name; only weak references, bound to their default (or to nothing)
STATUSES = ("missing", "multiply_defined", "ambiguous", "strong", "comdat", "common", "library", "alias",
            "weak_default")
RESOLVED = ("strong", "comdat", "common", "library")
CONFLICTED = ("multiply_defined", "ambiguous")
STRONG_KINDS = ("strong", "abs", "comdat-nodup")
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
# the retail image every nightly measures against (PIN["baseline_sha256"] of ci/managed-check/common.py)
BASELINE_SHA256 = "f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640"


def kind(name):
    if name.startswith("__imp_"):
        return "import"
    if name.startswith("??_7") or name.startswith("??_R"):
        return "vtable-or-type-info"
    if name.startswith("?"):
        return "c++"
    return "c"


def definition(s, name):
    """One object's definition of a name as {kind, what, size, sel}: kind is strong, abs, common, comdat or
    comdat-nodup (a COMDAT that refuses duplicates, which the planner counts as strong); what is code, data, bss,
    common or abs; size is the section's size (a common symbol's requested size); sel the COMDAT selection."""
    d = s["defs"][name]
    comdat, what, size = d[0], d[1], d[2]
    if what == "common":
        return {"kind": "common", "what": what, "size": size, "sel": None}
    if not comdat:
        return {"kind": "abs" if what == "abs" else "strong", "what": what, "size": size, "sel": None}
    sec = (s.get("secs") or {}).get(d[4]) if len(d) > 4 else None
    sel = sec[1] if sec else None
    return {"kind": "comdat-nodup" if sel == 1 else "comdat", "what": what, "size": size, "sel": sel}


def classify(provs):
    """(status, reason) of a name with at least one object definition, from its [(object, definition)]."""
    strong = [d for _, d in provs if d["kind"] in STRONG_KINDS]
    commons = [d for _, d in provs if d["kind"] == "common"]
    comdats = [d for _, d in provs if d["kind"] == "comdat"]
    if len(strong) > 1:
        return "multiply_defined", "strong"
    if strong and comdats:
        return "multiply_defined", "strong+comdat"
    if strong and commons:
        return "ambiguous", "strong+common"
    if strong:
        return "strong", None
    if comdats and commons:
        return "ambiguous", "comdat+common"
    if comdats:
        if len(comdats) > 1:
            sels = {d["sel"] for d in comdats}
            sizes = {d["size"] for d in comdats}
            if sels in ({3}, {4}) and len(sizes) > 1:
                return "multiply_defined", "comdat-size-mismatch"
            if sels == {4}:
                return "ambiguous", "comdat-exact-match-unchecked"
            if len(sels) == 1 and not sels <= {2, 3, 6}:
                return "ambiguous", "comdat-selection-unchecked"
        if len({d["sel"] for d in comdats}) > 1:
            return "ambiguous", "comdat-selection"
        if len({d["what"] for d in comdats}) > 1:
            return "ambiguous", "comdat-kind"
        if len({d["size"] for d in comdats}) > 1 and comdats[0]["sel"] != 6:
            return "ambiguous", "comdat-size"
        return "comdat", None
    return "common", None


def census(object_paths, library_names):
    order = sorted(object_paths, key=lambda p: Path(p).name)
    idx = {p: coffsym.obj_symbols(p) for p in order}
    idx["<libraries>"] = {"lib": True, "defs": {n: [False, "lib", 0, "", 0] for n in library_names},
                          "undefs": [], "weak": {}}
    r = resolve.resolve(order + ["<libraries>"], idx)
    missing = {n for n in r["unresolved"] if n not in LINKER_KNOWN}
    callers = collections.defaultdict(set)
    weak_defaults = collections.defaultdict(set)
    alt = collections.defaultdict(list)
    for p in order:
        s = idx[p]
        own = set(s.get("defs", {}))
        refs = set(s.get("undefs", [])) | set(s.get("weak", {})) | set(s.get("include", []))
        for n in refs - own:
            if n not in LINKER_KNOWN:
                callers[n].add(Path(p).name)
        for w, a in s.get("weak", {}).items():
            weak_defaults[w].add(a)
        for a, b in s.get("alt", []):
            alt[a].append(b)
    for n in missing:
        callers[n] = {Path(p).name for p in r["unresolved"][n] if p in idx}
    needed = set(callers)
    defined_all = set(r["strong"]) | set(r["comdat"]) | set(r["libdefs"])

    def reaches(n, depth):
        return n in defined_all or (depth < 8 and any(reaches(b, depth + 1) for b in alt.get(n, ())))

    records = {}
    for n in sorted(needed):
        paths = sorted(set(r["strong"].get(n, [])) | set(r["comdat"].get(n, [])), key=lambda p: Path(p).name)
        provs = [(Path(p).name, definition(idx[p], n)) for p in paths]
        via = []
        if n in missing:
            weak = any(a and reaches(a, 0) for a in weak_defaults.get(n, ()))
            status, reason = "missing", "weak-default-elsewhere" if weak else None
        elif provs:
            status, reason = classify(provs)
        elif n in r["libdefs"]:
            status, reason = "library", None
        elif any(reaches(b, 1) for b in alt.get(n, ())):
            status, reason = "alias", None
            via = sorted({b for b in alt[n] if reaches(b, 1)})
        else:
            via = sorted(a for a in weak_defaults.get(n, ()) if a and reaches(a, 0))
            status, reason = "weak_default", None if via else "no-default"
        chosen = provs[0][0] if len(provs) == 1 and status in RESOLVED else None
        winner = r["winner"].get(n)
        held = Path(winner).name if len(provs) > 1 and winner in idx else None
        records[n] = {"status": status, "reason": reason, "callers": sorted(callers[n]),
                      "providers": [dict(d, obj=o) for o, d in provs], "chosen": chosen, "held": held,
                      "library": n in r["libdefs"], "via": via}
    by_status = collections.Counter(rec["status"] for rec in records.values())
    by_kind = collections.Counter(kind(n) for n in missing)
    referrers = {n: records[n]["callers"] for n in missing}
    defined = set()
    for p in order:
        defined |= set(idx[p].get("defs", {}))
    resolved = sum(by_status[s] for s in RESOLVED)
    resolution = {
        "model": MODEL,
        "by_status": {s: by_status[s] for s in STATUSES},
        "resolved": resolved, "pair": [resolved, len(needed)],
        "selection_not_asserted": sum(1 for rec in records.values() if rec["held"]),
        "object_shadows_library": sum(1 for rec in records.values() if rec["providers"] and rec["library"]),
        "multiply_defined_names": sorted(n for n, rec in records.items() if rec["status"] == "multiply_defined"),
        "ambiguous_names": {n: rec["reason"] for n, rec in sorted(records.items()) if rec["status"] == "ambiguous"},
    }
    return {"objects": len(order), "needed": len(needed), "missing": len(missing),
            "provided": len(needed) - len(missing), "pair": [len(needed) - len(missing), len(needed)],
            "missing_by_kind": dict(sorted(by_kind.items())), "duplicates": len(r["duplicates"]),
            "duplicate_names": sorted(r["duplicates"]), "resolution": resolution,
            "_referrers": referrers, "_defined": defined, "_records": records}


def program_functions(map_json, defined):
    """Of every distinct function address the ledger says the original program owns, how many our files define
    under one of its accepted names: [provided, total]."""
    names = collections.defaultdict(set)
    for row in map_json["rows"]:
        if row.get("role") == "owned":
            names[row["rva"]].update([row["name"]] + list(row.get("accepted_names") or []))
    provided = sum(1 for ns in names.values() if ns & defined)
    return [provided, len(names)]


def source_of(root):
    """{object file name: source path} from the shards' judge.jsonl."""
    out = {}
    for jl in Path(root).rglob("judge.jsonl"):
        for line in jl.read_text().splitlines():
            if line.strip():
                tu = json.loads(line)["tu"]
                out[tu.replace("/", "_") + ".obj"] = tu
    return out


def missing_table(referrers, source, sha, date, objects):
    """The missing names, most referred first: one row per name with the number of rebuilt objects referring to it
    and the source path of the first such object in sorted order."""
    rows = sorted(referrers.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    out = [f"# link census of {sha} on {date} objects={objects} missing={len(rows)}",
           "symbol\treferrers\tfirst_referrer"]
    out += [f"{n}\t{len(rs)}\t{source.get(rs[0], rs[0]) if rs else ''}" for n, rs in rows]
    return "\n".join(out) + "\n"


def object_set(root):
    """The exact objects the compile shards under `root` say they produced, checked against their receipts.

    Each shard directory holds judge.jsonl (one judged source file per line) and obj/<file>.obj with its
    <file>.obj.compile.json receipt. Returns the sorted object paths; raises ValueError naming the first defect:
    an object for a file no shard judged, a file judged twice, an object found twice, a judged and compiled file
    without its object, or an object whose SHA-256 differs from its receipt."""
    expected, judged = set(), set()
    for jl in sorted(Path(root).rglob("judge.jsonl")):
        for line in jl.read_text().splitlines():
            if not line.strip():
                continue
            tu = json.loads(line)["tu"]
            if tu in judged:
                raise ValueError(f"expected each source file judged once; found {tu} twice")
            judged.add(tu)
            if not json.loads(line).get("error"):
                expected.add(tu.replace("/", "_") + ".obj")
    found = collections.defaultdict(list)
    for p in Path(root).rglob("*.obj"):
        found[p.name].append(p)
    twice = sorted(n for n, ps in found.items() if len(ps) > 1)
    if twice:
        raise ValueError(f"expected each object once; found {twice[0]} {len(found[twice[0]])} times")
    extra = sorted(set(found) - expected)
    missing = sorted(expected - set(found))
    if extra or missing:
        raise ValueError(f"expected exactly the {len(expected)} objects the shards record; found {len(found)} "
                         f"({len(extra)} unrecorded, first {extra[:1]}; {len(missing)} absent, first {missing[:1]})")
    for name, (p,) in sorted(found.items()):
        receipt = p.with_name(name + ".compile.json")
        want = json.loads(receipt.read_text()).get("object_sha256") if receipt.is_file() else None
        if want != hashlib.sha256(p.read_bytes()).hexdigest():
            raise ValueError(f"expected {name} to match its compile receipt; found {'a different object' if want else 'no receipt'}")
    return sorted(str(ps[0]) for ps in found.values())


def shard_revision(root):
    """Validate the entire compile partition, including shards that would otherwise disappear."""
    indices = set()
    count = revision = None
    logs = sorted(Path(root).rglob("judge.jsonl"))
    if not logs or {p.parent for p in logs} != {p.parent for p in Path(root).rglob("shard.json")}:
        raise ValueError("expected the same non-empty set of shard summaries and judge logs")
    for jl in logs:
        sj = jl.with_name("shard.json")
        summary = json.loads(sj.read_text())
        if not isinstance(summary, dict):
            raise ValueError(f"invalid shard summary at {sj}")
        sha = summary.get("sha")
        if not isinstance(sha, str) or not HEX40.fullmatch(sha) or revision not in (None, sha):
            raise ValueError(f"expected a single commit in the compile summaries, found {sha!r}")
        revision = sha
        n, i = summary.get("shards"), summary.get("shard")
        if (type(n) is not int or type(i) is not int or not 0 <= i < n or count not in (None, n)
                or i in indices or n != len(logs)):
            raise ValueError(f"expected {len(logs)} distinct shards, found shard {i} of {n}")
        indices.add(i)
        count = n
        rows = [json.loads(line) for line in jl.read_text().splitlines() if line.strip()]
        if any(not isinstance(row, dict) or not row.get("tu") or row.get("error") for row in rows):
            raise ValueError(f"missing result or compile failure in {jl}")
        if any(type(summary.get(k)) is not int or summary[k] != len(rows) for k in ("files", "compiled")):
            raise ValueError(f"shard {i} reported a different file or compilation count from its {len(rows)} rows")
        if summary.get("compile_errors") != 0 or type(summary.get("compile_errors")) is not int:
            raise ValueError(f"shard {i} did not report zero compile errors")
    return revision


def check_source_set(revision, source):
    """Check the logged translation units against the source tree at the requested revision."""
    raw = subprocess.check_output(["git", "--no-replace-objects", "ls-tree", "-rz", revision, "--", "src"])
    expected = set()
    for entry in raw.rstrip(b"\0").split(b"\0"):
        if entry:
            info, path = entry.split(b"\t", 1)
            if info.split()[1] == b"blob" and path.lower().endswith((b".cpp", b".c")):
                expected.add(path.decode("utf-8"))
    if not expected or expected != set(source.values()):
        raise ValueError(f"judged files differ from the {len(expected)} source files at {revision}")


def source_map(root):
    """{object file name: source path} from the shards' judge.jsonl; raises ValueError when two judged source
    files would compile to the same object name, so no object is credited to the wrong source file."""
    out = {}
    for jl in sorted(Path(root).rglob("judge.jsonl")):
        for line in jl.read_text().splitlines():
            if line.strip():
                tu = json.loads(line)["tu"]
                name = tu.replace("/", "_") + ".obj"
                if out.setdefault(name, tu) != tu:
                    raise ValueError(f"expected one judged source file for {name}; found {out[name]} and {tu}")
    return out


def object_identities(paths, source):
    """[(object name, source path, SHA-256)] sorted by object name; raises ValueError unless every object has
    exactly one judged source path and the names and paths are unique."""
    out = []
    for p in sorted(paths, key=lambda q: Path(q).name):
        name = Path(p).name
        if not source.get(name):
            raise ValueError(f"expected a judged source file for {name}; found none")
        out.append((name, source[name], hashlib.sha256(Path(p).read_bytes()).hexdigest()))
    if len({o for o, _, _ in out}) != len(out) or len({t for _, t, _ in out}) != len(out):
        raise ValueError("expected each object and each source file once")
    return out


def object_set_digest(identities):
    return hashlib.sha256("".join(f"{o}\t{h}\n" for o, _, h in sorted(identities)).encode()).hexdigest()


FORCERS_SCHEMA = coff_audit.SCHEMA
FORCER_RUN_FIELDS = ("run_id", "run_attempt", "nightly_status", "content_sha256")
DIGITS = re.compile(r"[1-9][0-9]{0,19}\Z")


def canonical(value):
    return hashlib.sha256(dumps(value).encode()).hexdigest()


def judged_rows(root):
    """{source path: judge.jsonl row} of every file the shards under `root` judged."""
    out = {}
    for jl in sorted(Path(root).rglob("judge.jsonl")):
        for line in jl.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                out[row["tu"]] = row
    return out


def measured_roster(rows):
    """[[path, blob, header_deps_sha256, compile_profile]] of every judged file, sorted by path; a field the
    compile shard did not record is null."""
    def field(row, key, pattern):
        v = row.get(key)
        return v if isinstance(v, str) and pattern.match(v) else None
    return [[tu, field(rows[tu], "blob", HEX40), field(rows[tu], "header_deps_sha256", HEX64),
             field(rows[tu], "compile_profile", HEX64)] for tu in sorted(rows)]


def read_baseline(path):
    """(SHA-256, exported names) of the retail image at `path`; ValueError unless it is the pinned image."""
    data = Path(path).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if sha != BASELINE_SHA256:
        raise ValueError(f"expected --baseline with SHA-256 {BASELINE_SHA256}; found {sha}")
    return sha, coff_audit.pe_exports(data)


def tree_id(revision, path):
    r = subprocess.run(["git", "--no-replace-objects", "rev-parse", "--verify", "--end-of-options",
                        f"{revision}:{path}"], capture_output=True, text=True)
    value = r.stdout.strip()
    return value if r.returncode == 0 and HEX40.match(value) else None


def revision_sources(revision, paths):
    """{path: text} of `paths` at `revision`, read with one ls-tree and one cat-file batch."""
    raw = subprocess.check_output(["git", "--no-replace-objects", "ls-tree", "-rz", revision, "--", "src"])
    oids = {}
    for entry in raw.rstrip(b"\0").split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            oids[path.decode("utf-8")] = meta.split()[2].decode()
    wanted = [(p, oids[p]) for p in sorted(paths) if p in oids]
    out = subprocess.run(["git", "--no-replace-objects", "cat-file", "--batch"], capture_output=True, check=True,
                         input="".join(oid + "\n" for _, oid in wanted).encode()).stdout
    texts, pos = {}, 0
    for path, oid in wanted:
        nl = out.index(b"\n", pos)
        size = int(out[pos:nl].split()[2])
        texts[path] = out[nl + 1:nl + 1 + size].decode("utf-8", "replace")
        pos = nl + 1 + size + 1
    return texts


def forcer_content(doc):
    return canonical({k: v for k, v in doc.items() if k not in FORCER_RUN_FIELDS})


def forcer_document(objs, root, source, revision, names, baseline, projection_path=None, run_id=None,
                    run_attempt=None, sources=None):
    """emission-forcers.json of one complete build: the audit, bound to the run, roster, objects and inputs."""
    rows = judged_rows(root)
    roster = measured_roster(rows)
    by_object = source
    sha, exports = baseline
    projection = coff_audit.read_projection(projection_path)
    if sources is None:
        sources = revision_sources(revision, [by_object[Path(p).name] for p in objs if Path(p).name in by_object])
    objects = [(Path(p).name, Path(p).read_bytes(), (rows.get(by_object.get(Path(p).name)) or {}).get("compile_profile"))
               for p in sorted(objs, key=lambda q: Path(q).name)]
    result = coff_audit.audit(objects, {o: sources.get(by_object.get(o)) for o, _, _ in objects}, names, exports,
                              projection)
    for row in result["candidates"] + result["dead_noop"] + result["directive_forcers"]:
        row["tu"] = by_object.get(row["object"])
    profiles = [[tu, prof] for tu, _, _, prof in roster]
    inputs = {"src_tree": tree_id(revision, "src"), "include_tree": tree_id(revision, "include"),
              "retail_data_roots_digest": canonical(exports), "retained_ref_projection_digest": projection["digest"],
              "baseline_sha256": sha,
              "compile_profile": canonical(profiles) if all(p for _, p in profiles) else None,
              "census_policy_version": coff_audit.POLICY_VERSION}
    doc = {"schema": FORCERS_SCHEMA, "census_policy_version": coff_audit.POLICY_VERSION, "revision": revision,
           "run_id": run_id, "run_attempt": run_attempt, "nightly_status": None,
           "measured_roster": roster, "measured_roster_digest": canonical(roster),
           "object_set_sha256": object_set_digest(object_identities(objs, source)),
           "comparable_inputs": inputs, "comparable_input_digest": canonical(inputs), **result}
    doc["content_sha256"] = forcer_content(doc)
    return doc


def check_forcers(doc):
    """Refuse an emission-forcers document whose fields are missing or disagree with their own digests."""
    def bad(why):
        raise ValueError(f"expected a consistent emission-forcers document; found {why}")
    if not isinstance(doc, dict) or doc.get("schema") != FORCERS_SCHEMA:
        bad("another schema")
    if doc.get("census_policy_version") != coff_audit.POLICY_VERSION or not HEX40.match(doc.get("revision") or ""):
        bad("another policy or no revision")
    for key in ("measured_roster_digest", "object_set_sha256", "comparable_input_digest", "content_sha256"):
        if not isinstance(doc.get(key), str) or not HEX64.match(doc[key]):
            bad(f"no {key}")
    for key in ("run_id", "run_attempt"):
        if doc.get(key) is not None and not (isinstance(doc[key], str) and DIGITS.match(doc[key])):
            bad(f"a malformed {key}")
    if doc.get("nightly_status") not in (None, "pass", "partial", "fail"):
        bad("an unknown nightly status")
    roster = doc.get("measured_roster")
    if (not isinstance(roster, list) or not roster or canonical(roster) != doc["measured_roster_digest"]
            or [r[0] for r in roster] != sorted({r[0] for r in roster})):
        bad("a roster that differs from its digest")
    if canonical(doc.get("comparable_inputs")) != doc["comparable_input_digest"]:
        bad("comparable inputs that differ from their digest")
    if forcer_content(doc) != doc["content_sha256"]:
        bad("content that differs from its content_sha256")
    rows = doc.get("candidates")
    counts = collections.Counter(r.get("classification") for r in rows) if isinstance(rows, list) else None
    if counts is None or any(k not in coff_audit.CLASSIFICATIONS for k in counts):
        bad("an unknown classification")
    counts[coff_audit.DEAD] += len(doc.get("dead_noop") or [])
    if doc.get("counts") != {k: counts[k] for k in coff_audit.CLASSIFICATIONS}:
        bad("counts that differ from the candidates")
    if doc.get("inventory") != "bound" and counts[coff_audit.REDUNDANT]:
        bad("a redundant candidate in a rebuilt-objects-only inventory")
    return doc


def forcer_binding(doc, data):
    """What OUT.json keeps of the emission-forcers file: its identity and digests, never its candidates."""
    keep = {k: doc[k] for k in ("schema", "revision", "run_id", "run_attempt", "nightly_status", "content_sha256",
                                "comparable_input_digest", "measured_roster_digest", "object_set_sha256", "inventory",
                                "counts")}
    keep["file_sha256"] = hashlib.sha256(data).hexdigest()
    return keep


def dumps(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def sidecar_lines(records, identities, revision, names_sha256):
    """The sidecar: a header line, one line per object (its index, name, source path and SHA-256) and one line per
    needed name, sorted. Objects are referred to by index. Library-only names list their caller count, not callers."""
    if not HEX40.match(revision or "") or not HEX64.match(names_sha256 or ""):
        raise ValueError(f"expected a full commit and a names-file SHA-256; found {revision!r}, {names_sha256!r}")
    index = {o: i for i, (o, _, _) in enumerate(identities)}
    body = [dumps({"o": i, "obj": o, "tu": tu, "sha256": h}) for i, (o, tu, h) in enumerate(identities)]
    for n, rec in sorted(records.items()):
        unknown = [o for o in rec["callers"] + [p["obj"] for p in rec["providers"]] if o not in index]
        if unknown:
            raise ValueError(f"expected every object {n} names to be in the object set; found {unknown[0]}")
        body.append(dumps({
            "s": n, "status": rec["status"], "reason": rec["reason"], "ncallers": len(rec["callers"]),
            "callers": None if rec["status"] == "library" else [index[o] for o in rec["callers"]],
            "providers": [[index[p["obj"]], p["kind"], p["what"], p["size"], p["sel"]] for p in rec["providers"]],
            "chosen": index[rec["chosen"]] if rec["chosen"] else None,
            "held": index[rec["held"]] if rec["held"] else None,
            "library": rec["library"], "via": rec["via"]}))
    by_status = collections.Counter(rec["status"] for rec in records.values())
    header = {"schema": SIDECAR_SCHEMA, "model": MODEL, "revision": revision, "names_sha256": names_sha256,
              "objects": len(identities), "object_set_sha256": object_set_digest(identities),
              "needed": len(records), "by_status": {s: by_status[s] for s in STATUSES},
              "records_sha256": hashlib.sha256(("\n".join(body) + "\n").encode()).hexdigest()}
    header["header_sha256"] = hashlib.sha256(dumps(header).encode()).hexdigest()
    return [dumps(header)] + body


def write_sidecar(path, lines):
    """Write the sidecar whole or not at all (gzip with a fixed header when the path ends in .gz)."""
    data = ("\n".join(lines) + "\n").encode()
    if str(path).endswith(".gz"):
        buf = io.BytesIO()
        with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0) as g:
            g.write(data)
        data = buf.getvalue()
    tmp = Path(str(path) + ".partial")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def read_sidecar(path):
    """A sidecar checked whole: returns {header, objects: [(name, tu, sha256)], symbols: {name: record}}. Raises
    ValueError naming the first defect: unknown schema, a header that does not describe its records, a record
    digest that differs, an object or name listed twice, an index outside the object set, or a record whose
    status, providers and chosen or held provider contradict each other."""
    raw = Path(path).read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    text = raw.decode("utf-8")
    if not text.endswith("\n"):
        raise ValueError("expected a sidecar ending in a newline; found a truncated file")
    lines = text[:-1].split("\n")
    head = json.loads(lines[0])
    if not isinstance(head, dict) or head.get("schema") != SIDECAR_SCHEMA:
        raise ValueError(f"expected schema {SIDECAR_SCHEMA}; found {head.get('schema') if isinstance(head, dict) else head!r}")
    for k, pat in (("revision", HEX40), ("names_sha256", HEX64), ("object_set_sha256", HEX64),
                   ("records_sha256", HEX64)):
        if not isinstance(head.get(k), str) or not pat.match(head[k]):
            raise ValueError(f"expected the header's {k}; found {head.get(k)!r}")
    if hashlib.sha256(("\n".join(lines[1:]) + "\n").encode()).hexdigest() != head["records_sha256"]:
        raise ValueError("expected the records to match the header's records_sha256; found different records")
    nobj, nsym = head.get("objects"), head.get("needed")
    if type(nobj) is not int or nobj <= 0 or type(nsym) is not int or nsym < 0 or len(lines) != 1 + nobj + nsym:
        raise ValueError(f"expected 1 + {nobj} + {nsym} lines; found {len(lines)}")
    objects = []
    for i, line in enumerate(lines[1:1 + nobj]):
        o = json.loads(line)
        if not isinstance(o, dict) or type(o.get("o")) is not int or o.get("o") != i or not isinstance(o.get("obj"), str) \
                or not isinstance(o.get("tu"), str) or not isinstance(o.get("sha256"), str) or not HEX64.match(o["sha256"]):
            raise ValueError(f"expected object {i} with its name, source path and SHA-256; found {line[:120]}")
        objects.append((o["obj"], o["tu"], o["sha256"]))
    if len({o for o, _, _ in objects}) != nobj or len({t for _, t, _ in objects}) != nobj \
            or [o for o, _, _ in objects] != sorted(o for o, _, _ in objects):
        raise ValueError("expected each object and source path once, sorted by object name")
    if object_set_digest(objects) != head["object_set_sha256"]:
        raise ValueError("expected the objects to match the header's object_set_sha256; found a different set")
    symbols, last = {}, None
    for line in lines[1 + nobj:]:
        rec = json.loads(line)
        n = rec.get("s") if isinstance(rec, dict) else None
        if not isinstance(n, str) or (last is not None and n <= last):
            raise ValueError(f"expected each needed name once, sorted; found {n!r} after {last!r}")
        last = n
        check_record(n, rec, nobj)
        symbols[n] = rec
    counts = collections.Counter(rec["status"] for rec in symbols.values())
    if head.get("by_status") != {s: counts[s] for s in STATUSES}:
        raise ValueError(f"expected the header's by_status to count the records; found {head.get('by_status')}")
    metadata = {k: v for k, v in head.items() if k != "header_sha256"}
    if head.get("model") != MODEL or head.get("header_sha256") != hashlib.sha256(dumps(metadata).encode()).hexdigest():
        raise ValueError("sidecar metadata differs from its header_sha256 or model")
    return {"header": head, "objects": objects, "symbols": symbols}


def check_record(n, rec, nobj):
    """Refuse a record whose fields contradict each other, so no provider, alias or proof is credited that the
    census did not find."""
    def bad(why):
        raise ValueError(f"expected a consistent record for {n}; found {why}")
    st, provs, callers = rec.get("status"), rec.get("providers"), rec.get("callers")
    if st not in STATUSES:
        bad(f"status {st!r}")
    if type(rec.get("ncallers")) is not int or rec["ncallers"] < 1:
        bad("no caller")
    if st == "library":
        if callers is not None or not rec.get("library"):
            bad("a library name with callers listed or without the library flag")
    elif not isinstance(callers, list) or len(callers) != rec["ncallers"] or callers != sorted(set(callers)) \
            or not all(type(c) is int and 0 <= c < nobj for c in callers):
        bad("callers that are not distinct sorted object indexes matching ncallers")
    if not isinstance(provs, list) or not all(isinstance(p, list) and len(p) == 5 and type(p[0]) is int
                                              and 0 <= p[0] < nobj for p in provs):
        bad("malformed providers")
    pids = [p[0] for p in provs]
    if pids != sorted(set(pids)):
        bad("a provider listed twice")
    chosen, held = rec.get("chosen"), rec.get("held")
    if (st in ("missing", "library", "alias", "weak_default")) != (not provs):
        bad(f"status {st} with {len(provs)} providers")
    if st in CONFLICTED and len(provs) < 2:
        bad(f"status {st} with fewer than two providers")
    if st == "strong" and (len(provs) != 1 or provs[0][1] not in STRONG_KINDS):
        bad("a strong status without exactly one strong provider")
    if chosen != (pids[0] if len(provs) == 1 and st in RESOLVED else None):
        bad(f"chosen provider {chosen!r}")
    if (held is None) != (len(provs) < 2) or (held is not None and held not in pids):
        bad(f"held provider {held!r}")
    if not isinstance(rec.get("via"), list) or (rec["via"] and st not in ("alias", "weak_default")) \
            or (st == "alias" and not rec["via"]):
        bad("an alternate name on a record that is not an alias or weak default")

    if type(rec.get("library")) is not bool or (not provs and rec["library"] != (st == "library")):
        bad("inconsistent library flag")
    if not n or rec["ncallers"] > nobj or any(type(p) is not int for p in (chosen, held) if p is not None):
        bad("invalid name, caller count or provider index")
    if not all(isinstance(v, str) and v for v in rec["via"]) or rec["via"] != sorted(set(rec["via"])):
        bad("invalid alternate names")
    if provs:
        defs = []
        for obj, k, what, size, sel in provs:
            if (type(size) is not int or size < 0 or k not in (*STRONG_KINDS, "common", "comdat")
                    or (sel is not None and (type(sel) is not int or not 0 <= sel <= 255))
                    or (k in ("strong", "common", "abs") and sel is not None)
                    or (k == "comdat-nodup") != (sel == 1)
                    or (what != k if k in ("common", "abs") else what not in ("data", "code", "bss"))):
                bad("invalid definition")
            defs.append((obj, {"kind": k, "what": what, "size": size, "sel": sel}))
        if (st, rec.get("reason")) != classify(defs):
            bad("status or reason disagrees with providers")
        if len(provs) > 1 and held != next((o for o, d in defs if d["kind"] in STRONG_KINDS), pids[0]):
            bad("held provider differs from the planner")
    elif st == "weak_default":
        if rec.get("reason") != (None if rec["via"] else "no-default"):
            bad("weak default contradicts reason")
    elif rec.get("reason") is not None and not (st == "missing" and rec["reason"] == "weak-default-elsewhere"):
        bad("unexpected reason")


def identity(sc, rec):
    """The source path of the provider a record's revision chose or holds, 'library' for a library name, else None."""
    i = rec["chosen"] if rec["chosen"] is not None else rec["held"]
    if i is not None:
        return sc["objects"][i][1]
    return "library" if rec["status"] == "library" else None


def missing_ranks(sc):
    rows = sorted((n for n, r in sc["symbols"].items() if r["status"] == "missing"),
                  key=lambda n: (-sc["symbols"][n]["ncallers"], n))
    return {n: i + 1 for i, n in enumerate(rows)}


def delta(old, new, allow_names_change=False):
    """Compare two checked sidecars: missing names with their rank (most callers first) in each revision, names whose
    chosen or held provider moved to another source file or to or from a library, and names newly multiply defined
    or ambiguous."""
    oh, nh = old["header"], new["header"]
    if oh["names_sha256"] != nh["names_sha256"] and not allow_names_change:
        raise ValueError("expected both sidecars to use the same library names file; found different names_sha256 "
                         "(pass --allow-names-change to compare anyway)")
    orank, nrank = missing_ranks(old), missing_ranks(new)
    os_, ns = old["symbols"], new["symbols"]

    def first_caller(sc, rec):
        return sc["objects"][rec["callers"][0]][1] if rec.get("callers") else None

    missing = [{"name": n, "rank": nrank[n], "callers": ns[n]["ncallers"], "first_caller": first_caller(new, ns[n]),
                "old_rank": orank.get(n), "old_callers": os_[n]["ncallers"] if n in os_ else None,
                "old_status": os_[n]["status"] if n in os_ else None}
               for n in sorted(nrank, key=nrank.get)]
    newly_missing = [row for row in missing if row["old_status"] != "missing"]
    left_missing = [{"name": n, "old_rank": orank[n], "old_callers": os_[n]["ncallers"],
                 "status": ns[n]["status"] if n in ns else None}
                for n in sorted(orank, key=orank.get) if n not in nrank]
    resolved = [item for item in left_missing if item["status"] in RESOLVED]
    covered = [item for item in left_missing if item["status"] is not None and item["status"] not in RESOLVED]
    dropped = [item for item in left_missing if item["status"] is None]
    moved = []

    def providers(sc, record):
        return [(sc["objects"][i][1], *rest) for i, *rest in record["providers"]]

    for n in sorted(set(os_) & set(ns)):
        a, b = identity(old, os_[n]), identity(new, ns[n])
        if a and b and a != b:
            moved.append({"name": n, "old": a, "new": b, "old_status": os_[n]["status"],
                          "status": ns[n]["status"], "held": ns[n]["held"] is not None})
    conflicts = [{"name": n, "status": r["status"], "reason": r["reason"],
                  "old_status": os_[n]["status"] if n in os_ else None,
                  "providers": [new["objects"][p[0]][1] for p in r["providers"]]}
                 for n, r in sorted(ns.items()) if r["status"] in CONFLICTED
                 and (n not in os_ or os_[n]["status"] != r["status"]
                      or providers(old, os_[n]) != providers(new, r))]
    transitions = collections.Counter(f"{os_[n]['status']}->{ns[n]['status']}" for n in set(os_) & set(ns)
                                      if os_[n]["status"] != ns[n]["status"])

    def side(h):
        cov = h["needed"] - h["by_status"]["missing"]
        return {"revision": h["revision"], "names_sha256": h["names_sha256"], "objects": h["objects"],
                "object_set_sha256": h["object_set_sha256"], "records_sha256": h["records_sha256"],
                "name_coverage": [cov, h["needed"]],
                "resolution": [sum(h["by_status"][s] for s in RESOLVED), h["needed"]], "by_status": h["by_status"]}

    return {"schema": DELTA_SCHEMA, "model": MODEL, "old": side(oh), "new": side(nh),
            "newly_missing": newly_missing,
            "missing": missing, "resolved_since": resolved, "provider_changed": moved, "new_conflicts": conflicts,
            "covered_only": covered, "no_longer_needed": dropped,
            "status_transitions": dict(sorted(transitions.items())),
            "names_entered": len(set(ns) - set(os_)), "names_left": len(set(os_) - set(ns))}


def delta_main(argv):
    ap = argparse.ArgumentParser(prog="link_census.py delta")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--out", help="write the full comparison as JSON")
    ap.add_argument("--top", type=int, default=20, help="rows of each list to print")
    ap.add_argument("--allow-names-change", action="store_true")
    a = ap.parse_args(argv)
    try:
        d = delta(read_sidecar(a.old), read_sidecar(a.new), a.allow_names_change)
    except (ValueError, OSError, KeyError, TypeError, UnicodeDecodeError, gzip.BadGzipFile, EOFError, zlib.error) as e:
        raise SystemExit(f"link census delta: {e}")
    if a.out:
        Path(a.out).write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    o, n = d["old"], d["new"]
    print(f"link census delta {o['revision'][:12]} -> {n['revision'][:12]}: names provided "
          f"{o['name_coverage'][0]}/{o['name_coverage'][1]} -> {n['name_coverage'][0]}/{n['name_coverage'][1]}, "
          f"direct candidates {o['resolution'][0]} -> {n['resolution'][0]}; {len(d['missing'])} missing, "
          f"{len(d['newly_missing'])} newly missing, "
          f"{len(d['resolved_since'])} new direct candidates, {len(d['no_longer_needed'])} no longer needed, "
          f"{len(d['covered_only'])} indirect or conflicted, {len(d['provider_changed'])} provider changes, "
          f"{len(d['new_conflicts'])} new or changed conflicts")
    for r in d["newly_missing"][:a.top]:
        print(f"  newly missing ({r['callers']} callers, was {r['old_status'] or 'not needed'}) {r['name']}")
    for r in d["missing"][:a.top]:
        print(f"  missing #{r['rank']} ({r['callers']} callers, was "
              f"{'#' + str(r['old_rank']) if r['old_rank'] else r['old_status'] or 'not needed'}) {r['name']}")
    for r in d["new_conflicts"][:a.top]:
        print(f"  {r['status']} ({r['reason']}, was {r['old_status'] or 'not needed'}) {r['name']}")
    for r in d["provider_changed"][:a.top]:
        print(f"  provider {r['old']} -> {r['new']}{' (held)' if r['held'] else ''} {r['name']}")
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "delta":
        return delta_main(sys.argv[2:])
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="directory holding the compile shards (judge.jsonl, shard.json, obj/)")
    ap.add_argument("--names", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--map", help="config/map.json of the measured commit: adds the whole-program function figure")
    ap.add_argument("--missing-out", help="write the missing names with their referrer counts as TSV")
    ap.add_argument("--check-source-set", action="store_true", help="also require the complete source tree at --revision")
    ap.add_argument("--revision", help="the commit the shards must have compiled; refuse the run otherwise")
    ap.add_argument("--sidecar", help="also write one record per needed name (JSON lines, gzip when .gz); needs "
                                      "the shards to name one commit")
    ap.add_argument("--baseline", help="the retail image (baseline/game.dat), checked against its pinned SHA-256")
    ap.add_argument("--forcers-out", help="also write the emission-forcer audit (emission-forcers.json); needs "
                                          "--revision and --baseline")
    ap.add_argument("--projection", help="a complete retained reference-base projection for the forcer audit")
    a = ap.parse_args()
    if a.check_source_set and not a.revision:
        ap.error("--check-source-set requires --revision")
    if a.forcers_out and not (a.revision and a.baseline):
        ap.error("--forcers-out requires --revision and --baseline")
    baseline = None
    if a.baseline:
        try:
            baseline = read_baseline(a.baseline)
        except (OSError, ValueError, struct.error, IndexError) as e:
            raise SystemExit(f"link census: expected the pinned retail image as --baseline; {e}")
    if a.revision is not None and not HEX40.match(a.revision):
        raise SystemExit(f"link census: expected --revision to be a full lower-case commit; found {a.revision!r}")
    try:
        revision, why = shard_revision(a.root), None
    except (ValueError, OSError) as e:
        revision, why = None, str(e)
    if a.revision and revision != a.revision:
        raise SystemExit(f"link census: expected the shards to have compiled {a.revision}; found {revision or why}")
    env_sha = os.environ.get("NIGHTLY_SHA") or os.environ.get("GITHUB_SHA", "")
    if (a.sidecar or any(Path(a.root).rglob("shard.json"))) and not revision:
        raise SystemExit(f"link census: expected a complete build of one commit; {why}")
    if env_sha and revision and env_sha != revision:
        raise SystemExit(f"link census: expected the shards to have compiled this run's commit {env_sha}; "
                         f"found {revision}")
    try:
        source = source_map(a.root)
        if a.check_source_set:
            check_source_set(revision, source)
        objs = object_set(a.root)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"link census: {e}")
    if not objs:
        raise SystemExit(f"link census: expected compiled objects in {a.root}; found none")
    names_bytes = Path(a.names).read_bytes()
    names = [l.strip() for l in names_bytes.decode().splitlines() if l.strip() and not l.startswith("#")]
    res = census(objs, names)
    referrers, defined, records = res.pop("_referrers"), res.pop("_defined"), res.pop("_records")
    res["revision"] = revision
    res["names_sha256"] = hashlib.sha256(names_bytes).hexdigest()
    if a.map:
        res["program_functions"] = program_functions(json.loads(Path(a.map).read_text()), defined)
    if a.sidecar:
        try:
            ids = object_identities(objs, source)
            lines = sidecar_lines(records, ids, revision, res["names_sha256"])
            for line in lines[len(ids) + 1:]:
                rec = json.loads(line)
                check_record(rec["s"], rec, len(ids))
        except (ValueError, OSError, KeyError) as e:
            raise SystemExit(f"link census: expected a complete sidecar; {e}")
        res["sidecar"] = {"schema": SIDECAR_SCHEMA, "header_sha256": json.loads(lines[0])["header_sha256"], "records_sha256": json.loads(lines[0])["records_sha256"],
                          "object_set_sha256": json.loads(lines[0])["object_set_sha256"]}
    forcers = None
    if a.forcers_out:
        run_id, attempt = (os.environ.get(k, "") for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))
        try:
            doc = check_forcers(forcer_document(objs, a.root, source, revision, names, baseline, a.projection,
                                                run_id if DIGITS.match(run_id) else None,
                                                attempt if DIGITS.match(attempt) else None))
            forcers = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
            res["emission_forcers"] = forcer_binding(doc, forcers)
        except (ValueError, OSError, KeyError, TypeError, IndexError, struct.error, subprocess.CalledProcessError) as e:
            print(f"::warning::link census: expected an emission-forcer audit of this run's objects; found {e}")
    if a.missing_out:
        import datetime
        day = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        Path(a.missing_out).write_text(missing_table(referrers, source, revision or "unverified", day, res["objects"]))
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    if a.sidecar:
        write_sidecar(a.sidecar, lines)
    if forcers is not None:
        tmp = Path(a.forcers_out + ".partial")
        tmp.write_bytes(forcers)
        os.replace(tmp, a.forcers_out)
        c = res["emission_forcers"]["counts"]
        print(f"emission forcers: {c[coff_audit.REDUNDANT]} redundant candidates, {c[coff_audit.HOLD]} held, "
              f"{c[coff_audit.DEAD]} dead in source ({res['emission_forcers']['inventory']})")
    rs = res["resolution"]["by_status"]
    print(f"link census: {res['objects']} objects; {res['provided']} of {res['needed']} needed names provided, "
          f"{res['missing']} missing, {res['duplicates']} defined twice"
          + (f"; {res['program_functions'][0]} of {res['program_functions'][1]} functions of the original program "
             "defined" if a.map else "")
          + f"; direct candidates {res['resolution']['resolved']} of {res['needed']} ({rs['multiply_defined']} needed "
            f"names multiply defined, {rs['ambiguous']} ambiguous, {rs['alias']} only by alternate name, "
            f"{rs['weak_default']} only by weak default)")


if __name__ == "__main__":
    main()
