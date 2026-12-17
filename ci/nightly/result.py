"""Assemble nightly.json, the job summary and the alarm decisions from the stage outputs.

  python3 -B ci/nightly/result.py SHARDS_DIR STAGE2_DIR OUT_DIR --compile-job RESULT --game-job RESULT --game-live true|false|external [--jobs JOBS.json] [--hybrid-link HYBRID.json]

SHARDS_DIR holds the compile shards' shard.json files, STAGE2_DIR the link-and-play stage2.json (absent when that
stage did not run). RESULT is the GitHub job result (success, failure, cancelled, skipped). JOBS.json is the run's job
list from the GitHub API, used for wall time and machine minutes. Writes OUT_DIR/nightly.json, OUT_DIR/summary.md and
OUT_DIR/alarms.json ({kind: {"failed": true|false, "detail": text}}; a kind that was not measured is left out).
HYBRID.json is hybrid_link.py's record of the public hybrid link (Mode A, no game files); it is published as
`hybrid_link` and shown in the summary, and never changes the night's result or an alarm.

--forcers FORCERS.json is link_census.py's emission-forcer audit of this run. It is kept only when the link census
names it (the same file SHA-256, revision, run and attempt) and its own digests check; it is then written to
OUT_DIR/emission-forcers.json with this night's result as nightly_status, and nightly.json's
link_census.emission_forcers names that file. --odr ODR.json is odr_census.py's census of this commit, written to
OUT_DIR/odr-census.json and summarized as odr_census. A run given either (the compile run's publish) also decides
the nightly-census alarm: failed when the link census, the forcer audit or the ODR census did not measure. The
fold-in measures neither: it keeps the compile run's forcer and ODR records only when they name the very run and
attempt it folds in (NIGHTLY_RUN_ID, NIGHTLY_RUN_ATTEMPT) for the same commit, never by commit alone.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import hybrid_link

SCHEMA = "bfme2-nightly/1"
FORCERS_SCHEMA = "bfme2-emission-forcers/1"
ODR_SCHEMA = "bfme2-odr-census/1"
FORCER_COUNTS = ("REDUNDANT_CANDIDATE", "LOAD_BEARING_HOLD", "DEAD_NOOP")
FORCER_RUN_FIELDS = ("run_id", "run_attempt", "nightly_status", "content_sha256")
HEX64 = re.compile("[0-9a-f]{64}")
RUN = re.compile("[1-9][0-9]{0,19}")
TEST_ORDER = ("udun", "control", "fords", "long", "save")
TEST_TITLES = {"udun": "Udun, seed 1, to frame 1000", "control": "Udun with a deliberate change at frame 500",
               "fords": "Fords of Isen II, seed 2, to frame 1000", "long": "Udun, seed 1, to frame 5000",
               "save": "Save at frame 600, load, play on"}


def compile_summary(shards_dir, sha, expected):
    """Join the shard summaries of this run. Returns the totals with "problem": None, or with the first defect found
    (a missing, foreign, duplicated or extra shard) as an expected/found sentence."""
    infos = [json.loads(p.read_text()) for p in sorted(Path(shards_dir).glob("*/shard.json"))]
    s = {k: sum(int(i.get(k) or 0) for i in infos) for k in ("files", "compiled", "compile_errors", "fully_matching")}
    s.update(shards=len(infos), expected_shards=expected,
             slowest_shard_s=max((i.get("seconds") or 0 for i in infos), default=None),
             fastest_shard_s=min((i.get("seconds") or 0 for i in infos), default=None), problem=None,
             per_shard=[{"shard": i.get("shard"), "files": i.get("files"), "seconds": i.get("seconds"),
                         "batch_median_s": i.get("batch_median_s"), **(i.get("host") or {})}
                        for i in sorted(infos, key=lambda x: (str(type(x.get("shard"))), x.get("shard") or 0))])
    indices = sorted(i.get("shard") for i in infos if isinstance(i.get("shard"), int))
    foreign = sorted({i.get("sha") for i in infos} - {sha}, key=str)
    if not infos:
        s["problem"] = f"expected {expected} compile shard summaries from this run; found none"
    elif foreign:
        s["problem"] = f"expected compile shards of main {sha}; found shards of {foreign[0]}"
    elif any(i.get("shards") != expected for i in infos):
        plans = sorted({str(i.get("shards")) for i in infos})
        s["problem"] = f"expected every shard to belong to a {expected}-shard plan; found plans of {plans}"
    elif indices != list(range(expected)):
        s["problem"] = f"expected shard indices 0 to {expected - 1} once each; found {indices}"
    return s


STAMP = "%Y-%m-%dT%H:%M:%SZ"


def _ts(value):
    return datetime.strptime(value, STAMP) if value else None


def machine_time(jobs):
    """Wall time of the run and runner minutes per runner label, from the GitHub API job list."""
    if not jobs:
        return None
    starts = [_ts(j.get("started_at")) for j in jobs if j.get("started_at")]
    ends = [_ts(j.get("completed_at")) for j in jobs if j.get("completed_at")]
    per_stage = {}
    for j in jobs:
        a, b = _ts(j.get("started_at")), _ts(j.get("completed_at"))
        if a and b and b >= a and j.get("status", "completed") == "completed":
            name = j.get("name") or ""
            stage = ("compile" if name.startswith("Compile") else "link_and_play" if name.startswith("Link")
                     else "hybrid_link" if name.startswith("Hybrid link")
                     else "publish" if name.startswith("Publish") else "other")
            per_stage[stage] = round(per_stage.get(stage, 0) + (b - a).total_seconds() / 60, 1)
    return {"wall_minutes": round((max(ends) - min(starts)).total_seconds() / 60, 1) if starts and ends else None,
            "runner_minutes": per_stage, "jobs": len(jobs)}


def resolution_counts(data, needed, missing):
    """Keep only checked numeric evidence. Multiple COMDAT candidates never prove LINK selection."""
    direct = ("strong", "comdat", "common", "library")
    statuses = direct + ("missing", "multiply_defined", "ambiguous", "alias", "weak_default")
    counts = data.get("by_status") if isinstance(data, dict) else None
    if (not isinstance(counts, dict) or set(counts) != set(statuses)
            or any(type(n) is not int or n < 0 for n in counts.values())
            or counts["missing"] != missing or sum(counts.values()) != needed):
        return None
    total = sum(counts[k] for k in direct)
    if type(data.get("resolved")) is not int or data["resolved"] != total or data.get("pair") != [total, needed]:
        return None
    out = {"by_status": counts, "resolved": total, "pair": [total, needed]}
    for key in ("selection_not_asserted", "object_shadows_library"):
        value = data.get(key)
        if type(value) is not int or not 0 <= value <= needed - missing:
            return None
        out[key] = value
    return out


def read_link(path):
    """The link census of this run, or None when it is absent or not in the expected form."""
    try:
        d = json.loads(Path(path).read_text()) if path else None
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict):
        return None
    keep = {k: d.get(k) for k in ("objects", "needed", "missing", "provided", "duplicates")}
    if not all(type(v) is int and v >= 0 for v in keep.values()) or keep["needed"] <= 0 \
            or keep["provided"] + keep["missing"] != keep["needed"]:
        return None
    if "revision" in d:
        if not isinstance(d["revision"], str) or not re.fullmatch("[0-9a-f]{40}", d["revision"]):
            return None
        keep["revision"] = d["revision"]
        resolution = resolution_counts(d.get("resolution"), keep["needed"], keep["missing"])
        if resolution:
            keep["resolution"] = resolution
        names = d.get("names_sha256")
        if isinstance(names, str) and re.fullmatch("[0-9a-f]{64}", names):
            keep["names_sha256"] = names
        side = d.get("sidecar")
        keys = ("header_sha256", "records_sha256", "object_set_sha256")
        if (isinstance(side, dict) and side.get("schema") == "bfme2-link-sidecar/1"
                and all(isinstance(side.get(k), str) and re.fullmatch("[0-9a-f]{64}", side[k]) for k in keys)):
            keep["sidecar"] = {k: side[k] for k in ("schema", *keys)}
        forcers = forcer_binding(d.get("emission_forcers"), keep["revision"])
        if forcers:
            keep["emission_forcers"] = forcers
    by_kind = d.get("missing_by_kind")
    keep["missing_by_kind"] = {str(k): v for k, v in by_kind.items() if type(v) is int} if isinstance(by_kind, dict) else {}
    dup = d.get("duplicate_names")
    keep["duplicate_names"] = [str(x) for x in dup[:2000]] if isinstance(dup, list) else []
    prog = d.get("program_functions")
    if isinstance(prog, list) and len(prog) == 2 and all(type(v) is int and v >= 0 for v in prog) \
            and prog[1] > 0 and prog[0] <= prog[1]:
        keep["program_functions"] = prog
    return keep


def forcer_binding(b, revision):
    """link_census's description of its emission-forcers file, or None unless every field has its form."""
    keys = ("schema", "revision", "run_id", "run_attempt", "nightly_status", "content_sha256", "comparable_input_digest",
            "measured_roster_digest", "object_set_sha256", "inventory", "counts", "file_sha256")
    if not isinstance(b, dict) or set(b) != set(keys) or b["schema"] != FORCERS_SCHEMA or b["revision"] != revision:
        return None
    if not all(isinstance(b[k], str) and HEX64.fullmatch(b[k]) for k in
               ("content_sha256", "comparable_input_digest", "measured_roster_digest", "object_set_sha256",
                "file_sha256")):
        return None
    if not all(isinstance(b[k], str) and RUN.fullmatch(b[k]) for k in ("run_id", "run_attempt")):
        return None
    counts = b["counts"]
    if (not isinstance(counts, dict) or set(counts) != set(FORCER_COUNTS)
            or not all(type(v) is int and v >= 0 for v in counts.values())
            or b["inventory"] not in ("bound", "rebuilt-objects-only")
            or (b["inventory"] != "bound" and counts["REDUNDANT_CANDIDATE"])
            or b["nightly_status"] not in (None, "pass", "partial", "fail")):
        return None
    return dict(b)


def same_run(record, sha, run_id, attempt):
    """True when a published record names exactly this commit, run and attempt (never the commit alone)."""
    return (isinstance(record, dict) and record.get("revision") == sha and bool(run_id) and bool(attempt)
            and record.get("run_id") == str(run_id) and record.get("run_attempt") == str(attempt))


def carried_link(previous, sha, run_id=None, attempt=None):
    """The link census the compile run published for the same commit, when this run measured none. Its
    emission-forcer record comes along only when it names the run and attempt folded in and was published."""
    if not isinstance(previous, dict) or previous.get("sha") != sha:
        return None
    lc = previous.get("link_census")
    if not isinstance(lc, dict):
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({k: v for k, v in lc.items() if k != "refused"}, f)
    try:
        link = read_link(f.name)
    finally:
        os.unlink(f.name)
    forcers = (link or {}).get("emission_forcers")
    if forcers and not (same_run(forcers, sha, run_id, attempt) and str(previous.get("run_id")) == str(run_id)
                        and forcers["nightly_status"] is not None):
        link.pop("emission_forcers")
    return link


def forcer_content(doc):
    content = {k: v for k, v in doc.items() if k not in FORCER_RUN_FIELDS}
    return hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_forcers(path, binding):
    """(document, None) for link_census's emission-forcers file when it is the very file `binding` names and its own
    content digest checks, else (None, reason)."""
    if not binding:
        return None, "the link census names no emission-forcer audit of this run"
    try:
        data = Path(path).read_bytes() if path else None
    except OSError:
        data = None
    if data is None:
        return None, "expected the emission-forcer audit link_census.py wrote; found none"
    if hashlib.sha256(data).hexdigest() != binding["file_sha256"]:
        return None, "expected the emission-forcer audit the link census names; found a different file"
    try:
        doc = json.loads(data)
    except ValueError:
        return None, "expected an emission-forcer audit in JSON; found something else"
    names = ("schema", "revision", "run_id", "run_attempt", "content_sha256", "comparable_input_digest",
             "measured_roster_digest", "object_set_sha256", "inventory", "counts")
    if (not isinstance(doc, dict) or forcer_content(doc) != doc.get("content_sha256")
            or any(doc.get(k) != binding[k] for k in names)):
        return None, "expected the emission-forcer audit to match its own digest and the link census; found it differs"
    return doc, None


def finish_forcers(doc, status):
    """The file to publish: the audit with this night's result as nightly_status."""
    return (json.dumps(dict(doc, nightly_status=status), indent=1, sort_keys=True) + "\n").encode()


def read_odr(path, sha):
    """(summary, bytes, None) for odr_census.py's census of commit `sha`, else (None, None, reason)."""
    try:
        data = Path(path).read_bytes() if path else None
        doc = json.loads(data) if data is not None else None
    except (OSError, ValueError):
        doc, data = None, b""
    if data is None:
        return None, None, "expected this commit's ODR census; found none"
    rows = doc.get("collisions") if isinstance(doc, dict) else None
    if (not isinstance(doc, dict) or doc.get("schema") != ODR_SCHEMA or doc.get("revision") != sha
            or not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get("name"), str) for r in rows)
            or type(doc.get("files")) is not int or type(doc.get("definitions")) is not int or doc["files"] <= 0):
        return None, None, "expected an ODR census of this commit in its published form; found another"
    summary = {"schema": ODR_SCHEMA, "revision": sha, "files": doc["files"], "definitions": doc["definitions"],
               "collisions": len(rows), "names": sorted(r["name"] for r in rows)[:200],
               "file_sha256": hashlib.sha256(data).hexdigest()}
    return summary, data, None


def carried_odr(previous, sha, run_id):
    """The ODR census the compile run published for this commit, kept only for the very run folded in."""
    if not isinstance(previous, dict) or previous.get("sha") != sha or not run_id \
            or str(previous.get("run_id")) != str(run_id):
        return None
    odr = previous.get("odr_census")
    keys = {"schema", "revision", "files", "definitions", "collisions", "names", "file_sha256", "run_id"}
    if (not isinstance(odr, dict) or set(odr) != keys or odr["schema"] != ODR_SCHEMA or odr["revision"] != sha
            or odr["run_id"] != str(run_id) or not HEX64.fullmatch(str(odr["file_sha256"]))):
        return None
    return dict(odr)


def hybrid_fields(record, meta):
    """The public hybrid link of this commit: this run's record, else the one the nightly branch already shows for
    the same commit (the fold-in republishes a commit the compile run linked), else not measured. Only a record in
    the published form is shown (hybrid_link.check_record), so a "linked" one always carries its counts."""
    sha = meta["sha"]
    given = record is not None
    record = hybrid_link.check_record(record)
    if record and record["sha"] == sha:
        return record
    previous = meta.get("previous") if isinstance(meta.get("previous"), dict) else {}
    carried = hybrid_link.check_record(previous.get("hybrid_link"))
    if carried and carried["sha"] == sha and carried["status"] != "not measured":
        return carried
    why = ("expected a hybrid link of this commit; found one of another commit" if record
           else "expected a hybrid link record in the published form; found a malformed one" if given
           else "this run published no hybrid link record")
    return hybrid_link.report(None, sha, why)


GAME_FIELDS = ("files_substituted", "functions", "starts", "menu", "skirmish", "simulation_equal", "equal_frames",
               "save_load", "control_caught", "result", "headline", "image_sha256")


def game_record(n):
    """game/latest.json: the last game run's numbers and identities, written only by a run that played."""
    if n["stages"]["link_and_play"] in ("not live", "runs separately") or n.get("games_skipped") or not n["tests"]:
        return None
    rec = {k: n.get(k) for k in GAME_FIELDS}
    rec.update(schema="bfme2-nightly-game/1", sha=n["sha"], date=n.get("date"), public_run_id=n.get("run_id"),
               run_url=n.get("run_url"), tests={k: {f: v.get(f) for f in ("status", "frames_compared", "frames_equal",
                                                                         "first_divergent_frame")}
                                               for k, v in n["tests"].items()})
    return rec


def link_pair(link, headline="referenced"):
    """The card's Linking pair: names our written code refers to ("referenced"), or the original program's
    functions ("program"); None when not measured or refused."""
    if not link or link.get("refused"):
        return None
    if headline == "program":
        return link.get("program_functions")
    return [link["provided"], link["needed"]]


def check_link(link, compile_info):
    """A census over any other object count than one per source file would miscount what is needed: refuse it."""
    if not link:
        return link
    files = (compile_info or {}).get("files")
    compiled = (compile_info or {}).get("compiled")
    if type(files) is not int or files <= 0 or link["objects"] != files or compiled != files:
        return dict(link, refused=f"expected one object for each of {files} source files; found {link['objects']}")
    return link


def linking_fields(link, meta):
    """The card's Linking figure. Measured this run: its pair, linking_measured.this_run true. Not measured or refused
    this run: the last good pair the nightly branch already shows, with the commit, date and run that measured it,
    linking_measured.this_run false and the reason, so a failed run never erases a good published figure."""
    headline = meta.get("linking_headline", "referenced")
    unit = "functions" if headline == "program" else "names"
    pair = link_pair(link, headline)
    out = {"link_census": link, "linking_headline": headline, "linking_unit": unit}
    if pair:
        return dict(out, provided_required_symbols=pair, linking_measured={
            "this_run": True, "sha": meta["sha"], "date": meta.get("date"), "run_url": meta.get("run_url")})
    why = (link or {}).get("refused") or "this run measured no linking figure"
    prev = meta.get("previous") if isinstance(meta.get("previous"), dict) else {}
    old = prev.get("provided_required_symbols")
    ok = (isinstance(old, list) and len(old) == 2 and all(type(v) is int for v in old) and 0 <= old[0] <= old[1]
          and old[1] > 0 and prev.get("linking_unit", "names") == unit)
    if not ok:
        return dict(out, provided_required_symbols=None, linking_measured={"this_run": False, "reason": why})
    source = prev.get("linking_measured") if isinstance(prev.get("linking_measured"), dict) else {}
    if not source.get("sha"):
        source = {"sha": prev.get("sha"), "date": prev.get("date"), "run_url": prev.get("run_url")}
    return dict(out, provided_required_symbols=old, linking_measured={
        "this_run": False, "reason": why, "sha": source.get("sha"), "date": source.get("date"),
        "run_url": source.get("run_url")})


def check_rows(tests):
    def st(name):
        return (tests.get(name) or {}).get("status")
    udun = tests.get("udun") or {}
    reached = bool(udun.get("frames_compared"))
    rows = {}
    if not tests:
        return {k: "not run" for k in ("starts", "menu", "maps", "save_load", "control")}
    rows["starts"] = "pass" if reached else "fail"
    rows["menu"] = "pass" if reached else "fail"
    maps = [st(n) for n in ("udun", "fords", "long")]
    rows["maps"] = "pass" if all(m == "pass" for m in maps) else ("not run" if all(m is None for m in maps) else "fail")
    rows["save_load"] = {None: "not run", "pass": "pass"}.get(st("save"), "fail")
    rows["control"] = {None: "not run", "pass": "pass"}.get(st("control"), "fail")
    return rows


def build(compile_info, stage2, meta):
    compile_ok = meta["compile_job"] == "success" and compile_info is not None and compile_info.get("problem") is None
    s2 = stage2 or {}
    tests = s2.get("tests") or {}
    frames_compared = sum((t.get("frames_compared") or 0) for n, t in tests.items() if n != "control")
    frames_equal = sum((t.get("frames_equal") or 0) for n, t in tests.items() if n != "control")
    first = {n: t.get("first_divergent_frame") for n, t in tests.items()
             if n != "control" and t.get("first_divergent_frame") is not None}
    statuses = [t.get("status") for t in tests.values()]
    linked = bool((s2.get("link") or {}).get("image"))
    size_ok = (s2.get("size_check") or {}).get("blocking") == 0 if s2.get("size_check") else False
    live = bool(meta.get("game_live"))
    if not compile_ok:
        result = "fail"
    elif not live:
        result = "partial"
    elif stage2 is None or s2.get("stopped") or meta["game_job"] != "success":
        result = "fail"
    elif s2.get("games_skipped") and linked and size_ok:
        result = "partial"
    elif all(s == "pass" for s in statuses) and len(tests) == len(TEST_ORDER) and linked and size_ok:
        result = "pass"
    else:
        result = "fail"
    rows = check_rows(tests)
    flag = {"pass": True, "fail": False}
    record_tests = [tests[n].get("status") for n in ("udun", "fords", "long", "save") if n in tests]
    if not record_tests:
        sim_equal = None
    elif any(s == "differs" for s in record_tests):
        sim_equal = False
    else:
        sim_equal = True if all(s == "pass" for s in record_tests) and len(record_tests) == 4 else None
    ctl = (tests.get("control") or {}).get("status")
    ci = compile_info or {}
    link = check_link(meta.get("link"), compile_info)
    if link and "revision" in link and link["revision"] != meta["sha"]:
        link = {"refused": "the compiled objects belong to a different commit"}
    compiled = f"{ci.get('compiled', 0)} of {ci.get('files', 0)} files compile, {ci.get('fully_matching', 0)} match completely"
    if result == "partial" and live:
        headline = (f"links and checks: {(s2.get('plan') or {}).get('files')} rebuilt files, 0 unresolved, "
                    f"0 blocking size findings; games not played this run")
    elif result == "partial":
        headline = (f"compiles ({compiled}); game run follows separately" if meta.get("game_external")
                    else f"compiles ({compiled}); game run not live yet")
    elif result == "pass":
        headline = (f"plays identically: {(s2.get('plan') or {}).get('files')} rebuilt files, "
                    f"{frames_equal} of {frames_compared} checksum frames equal, control caught")
    elif not compile_ok:
        headline = "compile stage failed: " + (ci.get("problem") or f"the compile jobs ended with {meta['compile_job']}")
    else:
        bad = [f"{t['name']} {t.get('status')}" for t in tests.values() if t.get("status") != "pass"]
        headline = "game run failed: " + (s2.get("stopped") or ", ".join(bad) or f"stage ended with {meta['game_job']}")
    return {
        "headline": headline,
        "schema": SCHEMA, "sha": meta["sha"], "date": meta.get("date"),
        "starts": flag.get(rows["starts"]), "menu": flag.get(rows["menu"]), "skirmish": flag.get(rows["maps"]),
        "save_load": flag.get(rows["save_load"]), "simulation_equal": sim_equal, "equal_frames": frames_equal if tests else None,
        "control_caught": None if ctl is None else ctl == "pass",
        **linking_fields(link, meta),
        "hybrid_link": hybrid_fields(meta.get("hybrid_link"), meta),
        "commit": meta["sha"], "run_id": meta.get("run_id"), "run_url": meta.get("run_url"),
        "event": meta.get("event"), "result": result, "compile_ok": compile_ok,
        "games_skipped": bool(s2.get("games_skipped")),
        "stages": {"compile": meta["compile_job"], "link_and_play": meta["game_job"] if live else
                   ("runs separately" if meta.get("game_external") else "not live")},
        "compile": compile_info,
        "files_substituted": (s2.get("plan") or {}).get("files"),
        "functions": (s2.get("plan") or {}).get("functions"),
        "plan": s2.get("plan"), "link": s2.get("link"), "size_check": s2.get("size_check"),
        "image_sha256": s2.get("image_sha256"), "image_manifest_sha256": s2.get("image_manifest_sha256"),
        "checks": rows,
        "tests": {n: tests[n] for n in TEST_ORDER if n in tests},
        "frames": {"compared": frames_compared, "equal": frames_equal, "first_divergent": first},
        "stopped": s2.get("stopped"),
        "timings": {"link_and_play": s2.get("timings"), "compile_slowest_shard_s": (compile_info or {}).get("slowest_shard_s"),
                    "run": meta.get("machine")},
    }


def alarms(n):
    """{kind: {failed, detail}} for every kind this night measured."""
    out = {}
    s2_ran = n["stages"]["link_and_play"] not in ("not live", "runs separately")
    build_failed = not n["compile_ok"] or (s2_ran and (n["link"] is None or not n["link"].get("image")
                                                       or (n["size_check"] or {}).get("blocking", 1) != 0))
    problem = (n["compile"] or {}).get("problem")
    if n["stages"]["compile"] != "success":
        detail = "expected the compile stage to succeed; found " + n["stages"]["compile"]
    elif problem:
        detail = problem
    else:
        detail = n.get("stopped") or ""
    if build_failed and not detail and s2_ran and n["stages"]["link_and_play"] != "success":
        detail = "the link-and-play stage ended with " + n["stages"]["link_and_play"]
    if build_failed or n["stages"]["link_and_play"] != "runs separately":
        out["nightly-build"] = {"failed": build_failed, "detail": detail or "built and checked"}
    census = n.get("census_problems")
    if isinstance(census, list):
        out["nightly-census"] = {"failed": bool(census), "detail": "; ".join(census) or
                                 "the link census, the emission-forcer audit and the ODR census measured"}
    if s2_ran and not build_failed and not n.get("games_skipped"):
        tests = n["tests"]
        crash = [t for t in tests.values() if t.get("status") == "crash"]
        differs = [t for t in tests.values() if t.get("status") == "differs"]
        out["nightly-crash"] = {"failed": bool(crash) or len(tests) == 0,
                                "detail": "; ".join(f"{t['name']}: {t['detail']}" for t in crash) or
                                          ("expected game tests; found none" if not tests else "no crash")}
        out["nightly-differs"] = {"failed": bool(differs),
                                  "detail": "; ".join(f"{t['name']}: {t['detail']}" for t in differs) or "all frames equal"}
        ctl = tests.get("control")
        if ctl is not None:
            out["nightly-control"] = {"failed": ctl.get("status") != "pass", "detail": ctl.get("detail", "")}
    return out


def summary(n):
    L = [f"# Nightly build of main {n['commit'][:10]}: **{n['result'].upper()}**", ""]
    L.append("The nightly job compiles every source file, substitutes each file whose functions all match the "
             "original into the original program's link, links that image, plays it and compares the game state "
             "with the original program's recording, frame by frame.")
    L.append("")
    c = n["compile"] or {}
    L.append("| Stage | Result |")
    L.append("| --- | --- |")
    L.append(f"| Compile | {n['stages']['compile']}: {c.get('compiled', '?')} of {c.get('files', '?')} files compiled, "
             f"{c.get('fully_matching', '?')} match completely |")
    lc = n.get("link_census") or {}
    if lc and not lc.get("refused"):
        prog = lc.get("program_functions")
        L.append(f"| Linking | {lc['provided']:,} of {lc['needed']:,} names our written code refers to are provided "
                 f"({100 * lc['provided'] / lc['needed']:.1f}%); {lc['missing']:,} missing, {lc['duplicates']:,} defined twice |")
        if "resolution" in lc:
            r = lc["resolution"]
            counts = r["by_status"]
            L.append(f"| Static providers | {r['resolved']:,} of {lc['needed']:,} names have direct candidates with "
                     f"consistent metadata. {counts['multiply_defined']:,} have conflicting definitions and "
                     f"{counts['ambiguous']:,} are ambiguous. {r['selection_not_asserted']:,} have multiple "
                     "candidates. Actual linker selection remains untested here. |")
        if prog:
            L.append(f"| Whole program | {prog[0]:,} of {prog[1]:,} functions of the original program are defined "
                     f"({100 * prog[0] / prog[1]:.1f}%) |")
    else:
        why = lc.get("refused")
        L.append(f"| Linking | not measured this run{': ' + why if why else ''} |")
        lm, pair = n.get("linking_measured") or {}, n.get("provided_required_symbols")
        if pair and not lm.get("this_run"):
            L.append(f"| Linking shown | {pair[0]:,} of {pair[1]:,} from the earlier run of {lm.get('date')} "
                     f"(commit {str(lm.get('sha'))[:10]}); the newest run did not measure it |")
    hl = n.get("hybrid_link") or {}
    if hl.get("status") == "linked":
        L.append(f"| Hybrid link (public inputs) | image linked: {hl['files_substituted']} of {hl['candidate_files']} "
                 f"matching files substituted ({hl['functions']} functions), 0 unresolved, 0 duplicate names, "
                 "0 blocking size findings |")
    elif hl.get("status") == "refused":
        L.append(f"| Hybrid link (public inputs) | **refused**: {hl.get('reason')} (image "
                 f"{'written' if hl.get('image') else 'not written'}, {hl.get('unresolved', '?')} unresolved, "
                 f"{hl.get('duplicates', '?')} duplicate names, {hl.get('size_check_blocking', '?')} blocking size "
                 "findings) |")
    else:
        L.append(f"| Hybrid link (public inputs) | not measured this run: {hl.get('reason') or 'no record'} |")
    ef = lc.get("emission_forcers") if lc and not lc.get("refused") else None
    if ef:
        c = ef["counts"]
        L.append(f"| Emission forcers | {c['REDUNDANT_CANDIDATE']} redundant candidates, {c['LOAD_BEARING_HOLD']} "
                 f"held, {c['DEAD_NOOP']} dead in source ({ef['inventory']}) |")
    odr = n.get("odr_census")
    if odr:
        L.append(f"| One-definition census | {odr['collisions']} names defined differently in two files "
                 f"({odr['files']:,} files, {odr['definitions']:,} definitions) |")
    if n["stages"]["link_and_play"] == "not live":
        L.append("| Link and play | not live yet: the private game image for this stage is not configured |")
    elif n["stages"]["link_and_play"] == "runs separately":
        L.append("| Link and play | runs later in the private game run, which replaces this result |")
    else:
        lk = n["link"] or {}
        L.append(f"| Plan | {n['files_substituted']} files and {n['functions']} functions substituted |")
        L.append(f"| Link | {'image written' if lk.get('image') else 'no image'}, {lk.get('unresolved', '?')} unresolved, "
                 f"{lk.get('duplicates', '?')} duplicate names |")
        sc = n["size_check"] or {}
        L.append(f"| Size check | {sc.get('blocking', 'not run')} blocking findings |")
        for name in TEST_ORDER:
            t = n["tests"].get(name)
            L.append(f"| {TEST_TITLES[name]} | {t['status'] + ': ' + t['detail'] if t else 'not run'} |")
    L.append("")
    if n.get("stopped"):
        L += [f"Stopped: {n['stopped']}", ""]
    if c.get("per_shard"):
        L.append(f"Compile shards took {round((c.get('fastest_shard_s') or 0) / 60, 1)} to "
                 f"{round((c.get('slowest_shard_s') or 0) / 60, 1)} min; median batch of 8 files "
                 f"{min(s.get('batch_median_s') or 0 for s in c['per_shard'])} to "
                 f"{max(s.get('batch_median_s') or 0 for s in c['per_shard'])} s across machines.")
    run = (n["timings"] or {}).get("run") or {}
    if run:
        L.append(f"Wall time {run.get('wall_minutes')} min; runner minutes by stage {json.dumps(run.get('runner_minutes'))}.")
    return "\n".join(L) + "\n"


def censuses(n, a, meta, out, run, attempt):
    """Write this run's emission-forcer and ODR files beside nightly.json (removing any older ones) and record them
    in n; on the compile run's publish, also the problems that decide the nightly-census alarm."""
    for stale in ("emission-forcers.json", "odr-census.json"):
        (out / stale).unlink(missing_ok=True)
    lc = n["link_census"] if isinstance(n.get("link_census"), dict) else None
    if a.forcers is None and a.odr is None:
        if lc and "emission_forcers" in lc and not same_run(lc["emission_forcers"], meta["sha"], run, attempt):
            lc.pop("emission_forcers")
        odr = carried_odr(meta.get("previous"), meta["sha"], run) if a.game_live == "true" else None
        if odr:
            n["odr_census"] = odr
        return
    problems = []
    if not lc or lc.get("refused"):
        problems.append("the link census did not measure this run" + (f": {lc['refused']}" if lc else ""))
    binding = lc.get("emission_forcers") if lc and not lc.get("refused") else None
    if binding and not same_run(binding, meta["sha"], run, attempt):
        binding = None
    doc, why = read_forcers(a.forcers, binding)
    if doc is None:
        if lc:
            lc.pop("emission_forcers", None)
        problems.append(why)
    else:
        data = finish_forcers(doc, n["result"])
        (out / "emission-forcers.json").write_bytes(data)
        lc["emission_forcers"].update(nightly_status=n["result"], file_sha256=hashlib.sha256(data).hexdigest())
    odr, odr_data, why = read_odr(a.odr, meta["sha"])
    if odr is None:
        problems.append(why)
    else:
        (out / "odr-census.json").write_bytes(odr_data)
        n["odr_census"] = dict(odr, run_id=str(run))
    n["census_problems"] = problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shards")
    ap.add_argument("stage2")
    ap.add_argument("out")
    ap.add_argument("--compile-job", required=True)
    ap.add_argument("--game-job", required=True)
    ap.add_argument("--jobs")
    ap.add_argument("--shards-expected", type=int, required=True)
    ap.add_argument("--link", help="link_census.py output; absent or unreadable means linking was not measured")
    ap.add_argument("--game-live", choices=["true", "false", "external"], required=True)
    ap.add_argument("--previous", help="the nightly branch's current latest.json (its link census is reused for the same commit)")
    ap.add_argument("--hybrid-link", help="hybrid_link.py's record; absent or unreadable means not measured")
    ap.add_argument("--linking-headline", choices=["referenced", "program"], default="referenced",
                    help="which pair the card's Linking field carries")
    ap.add_argument("--forcers", help="link_census.py's emission-forcers.json of this run")
    ap.add_argument("--odr", help="odr_census.py's census of this commit")
    a = ap.parse_args()
    s2p = Path(a.stage2) / "stage2.json"
    stage2 = json.loads(s2p.read_text()) if s2p.is_file() else None
    jobs = json.loads(Path(a.jobs).read_text()).get("jobs") if a.jobs and Path(a.jobs).is_file() else None
    server = os.environ.get("GITHUB_SERVER_URL", "")
    repo = os.environ.get("NIGHTLY_REPOSITORY") or os.environ.get("GITHUB_REPOSITORY", "")
    run = os.environ.get("NIGHTLY_RUN_ID") or os.environ.get("GITHUB_RUN_ID", "")
    meta = {"sha": os.environ.get("NIGHTLY_SHA") or os.environ.get("GITHUB_SHA", ""), "run_id": run, "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "event": os.environ.get("GITHUB_EVENT_NAME"),
            "run_url": f"{server}/{repo}/actions/runs/{run}" if run else None,
            "compile_job": a.compile_job, "game_job": a.game_job, "game_live": a.game_live == "true", "game_external": a.game_live == "external",
            "machine": machine_time(jobs), "link": read_link(a.link), "linking_headline": a.linking_headline,
            "hybrid_link": hybrid_link.read_report(a.hybrid_link)}
    if a.previous and Path(a.previous).is_file():
        try:
            meta["previous"] = json.loads(Path(a.previous).read_text())
        except ValueError:
            meta["previous"] = None
    attempt = os.environ.get("NIGHTLY_RUN_ATTEMPT") or os.environ.get("GITHUB_RUN_ATTEMPT", "")
    if meta["link"] is None and meta.get("previous") and a.game_live == "true":
        # the fold-in publishes the game result for a commit the compile run already measured: reuse that census
        meta["link"] = carried_link(meta["previous"], meta["sha"], run, attempt)
    n = build(compile_summary(a.shards, meta["sha"], a.shards_expected), stage2, meta)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    censuses(n, a, meta, out, run, attempt)
    (out / "nightly.json").write_text(json.dumps(n, indent=1, sort_keys=True) + "\n")
    game = game_record(n)
    if game:
        (out / "game.json").write_text(json.dumps(game, indent=1, sort_keys=True) + "\n")
    (out / "summary.md").write_text(summary(n))
    (out / "alarms.json").write_text(json.dumps(alarms(n), indent=1, sort_keys=True) + "\n")
    print(summary(n))


if __name__ == "__main__":
    main()
