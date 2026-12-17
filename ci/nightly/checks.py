"""The nightly game tests, the checksum comparison and the verdict of each test. Pure functions, tested offline."""
import json
from pathlib import Path
import re

_INT_KEY = re.compile(r"[0-9]+\Z")


def _no_dup_pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate JSON key {k!r}")
        out[k] = v
    return out


def load_record(path):
    """Decode a game record or retail control JSON, refusing duplicate keys (such as duplicate frame keys)."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_no_dup_pairs)
    if not isinstance(doc, dict):
        raise ValueError(f"expected a JSON object, found {type(doc).__name__}")
    return doc

UDUN = r"maps\map mp tournament udun.map"
FORDS = r"maps\map mp fords of isen ii.map"

# Each recorded run is compared with the original program's record of the same map, seed and frames.
TESTS = [
    {"name": "udun", "kind": "record", "tool": "game_smoke.py", "control": "udun-1000.json", "until": 1000,
     "expect_frames": 40, "timeout": 3600,
     "args": ["record", "--map", UDUN, "--seed", "1", "--until-frame", "1000", "--crc-every", "25", "--timeout", "3600"]},
    {"name": "control", "kind": "record", "tool": "game_smoke.py", "control": "udun-1000.json", "until": 1000,
     "expect_frames": 40, "timeout": 3600, "perturb": 500,
     "args": ["record", "--map", UDUN, "--seed", "1", "--until-frame", "1000", "--crc-every", "25", "--timeout", "3600",
              "--perturb-frame", "500"]},
    {"name": "fords", "kind": "record", "tool": "game_smoke.py", "control": "fords-1000.json", "until": 1000,
     "expect_frames": 40, "timeout": 3600,
     "args": ["record", "--map", FORDS, "--seed", "2", "--until-frame", "1000", "--crc-every", "25", "--timeout", "3600"]},
    {"name": "long", "kind": "record", "tool": "game_smoke.py", "control": "udun-5000.json", "until": 5000,
     "expect_frames": 200, "timeout": 6000,
     "args": ["record", "--map", UDUN, "--seed", "1", "--until-frame", "5000", "--crc-every", "25", "--timeout", "6000"]},
    {"name": "save", "kind": "reload", "tool": "game_smoke.py", "control": "reload.json", "timeout": 1500,
     "expect_before": 6, "expect_after": 20,
     "args": ["reload", "--map", UDUN, "--player", "--seed", "1", "--save-frame", "125", "--load-frame", "175",
              "--until-frame", "600", "--crc-every", "25", "--timeout", "1500"]},
]

# game_smoke.py's defaults (Open-BFME-2 local.HARNESS_REV) for the scenario fields no test sets.
HARNESS_DEFAULTS = {"map": UDUN, "seed": 1, "players": 2, "difficulty": "easy", "mode": 2, "crc_every": 25,
                    "save_frame": 125, "load_frame": 175}


def _frame_int(key):
    if type(key) is int and key >= 0:
        return key
    if isinstance(key, str) and _INT_KEY.fullmatch(key):
        return int(key)
    raise ValueError(f"invalid frame number {key!r}")


def _frames(table):
    if table is None:
        return {}
    if isinstance(table, dict):
        items = table.items()
    elif isinstance(table, (list, tuple)):
        items = []
        for entry in table:
            if not isinstance(entry, (list, tuple)) or len(entry) != 2:
                raise ValueError(f"expected [frame, crc] pair, found {entry!r}")
            items.append(entry)
    else:
        raise TypeError(f"expected mapping or pairs of frames, found {type(table).__name__}")
    out = {}
    for k, v in items:
        f = _frame_int(k)
        if f in out:
            raise ValueError(f"duplicate frame {f}")
        out[f] = v
    return out


def _arg(args, flag, default, cast=str):
    return cast(args[args.index(flag) + 1]) if flag in args else default


def expected_scenario(test, perturbed):
    """Every field game_smoke.py's scenario_of writes for this test's arguments, exactly: a record must carry this
    scenario and nothing else to stand for the test."""
    args, d = test["args"], HARNESS_DEFAULTS
    kind = {"record": "determinism", "reload": "reload"}[args[0]]
    s = {"kind": kind, "map": _arg(args, "--map", d["map"]), "seed": _arg(args, "--seed", d["seed"], int),
         "players": _arg(args, "--players", d["players"], int), "player": "--player" in args,
         "ai": "--no-ai" not in args, "difficulty": _arg(args, "--difficulty", d["difficulty"]),
         "fast": "--fast" in args, "mode": _arg(args, "--mode", d["mode"], int),
         "crc_every": _arg(args, "--crc-every", d["crc_every"], int),
         "until_frame": _arg(args, "--until-frame", None, int)}
    if kind == "reload":
        s.update(save_frame=_arg(args, "--save-frame", d["save_frame"], int),
                 load_frame=_arg(args, "--load-frame", d["load_frame"], int))
    s["perturb_frame"] = _arg(args, "--perturb-frame", None, int) if perturbed else None
    return s


def schedule(test):
    """The checksum frames a complete run of this test holds, as game_smoke.py's FrameHook takes them.
    record: {"crcs": every crc_every up to until_frame}. reload: {"crcs_before_load": every crc_every before
    load_frame, "crcs": every crc_every after save_frame up to until_frame}; the first checksum after the load is
    taken at the loaded state's own frame, from save_frame up to the first scheduled one."""
    s = expected_scenario(test, False)
    every, until = s["crc_every"], s["until_frame"]
    if s["kind"] == "determinism":
        return {"crcs": list(range(every, until + 1, every))}
    return {"crcs_before_load": list(range(every, s["load_frame"], every)),
            "crcs": [f for f in range(every, until + 1, every) if f > s["save_frame"]]}


def _frame_table(rec, key):
    try:
        return _frames(rec.get(key)), None
    except (TypeError, ValueError) as e:
        return None, f"{key} as frame -> checksum, found {type(e).__name__}: {str(e)[:80]}"


def _reload_first_crc(want, rec, frames, sched):
    """Validate reload's load.first_crc binding: [frame, crc] with save_frame <= frame < first scheduled frame,
    matching crcs[frame]. Returns (first_frame_or_None, problems)."""
    load = rec.get("load")
    first = load.get("first_crc") if isinstance(load, dict) else None
    if not isinstance(first, (list, tuple)) or len(first) != 2:
        return None, [f"load.first_crc [frame, crc], found {first!r}"]
    f, crc = first
    upper = min(sched, default=want["until_frame"] + 1)
    if type(f) is not int or not (want["save_frame"] <= f < upper):
        return None, [f"load.first_crc frame in {want['save_frame']}..{upper - 1}, found {f!r}"]
    if f not in frames:
        return None, [f"crcs to hold loaded-state frame {f} from load.first_crc, found it missing"]
    if frames[f] != crc:
        return None, [f"crcs[{f}] {crc!r} matching load.first_crc, found {frames[f]!r}"]
    return f, []


def identity_problems(test, rec, perturbed):
    """What makes a record not this test's own: its scenario (every field, exactly), checksum frames the test never
    takes (arbitrary or made-up frame numbers), and the deliberate change (exactly at the test's perturb frame for
    the control, none otherwise). Empty when it is this test's record."""
    p = []
    sc = rec.get("scenario")
    want = expected_scenario(test, perturbed)
    if not isinstance(sc, dict):
        return [f"scenario {want!r}, found {sc!r}"]
    for k in sorted(set(want) | set(sc)):
        if k not in want:
            p.append(f"scenario without {k}, found {k}={sc[k]!r}")
        elif sc.get(k, KeyError) != want[k] or type(sc.get(k)) is not type(want[k]):
            p.append(f"scenario {k} {want[k]!r}, found {sc.get(k, 'nothing')!r}")
    every, until = want["crc_every"], want["until_frame"]
    for key, sched in schedule(test).items():
        frames, err = _frame_table(rec, key)
        if err:
            p.append(err)
            continue
        allowed = set(sched)
        if key == "crcs" and want["kind"] == "reload":
            first, first_err = _reload_first_crc(want, rec, frames, sched)
            if first is not None:
                allowed.add(first)
            elif first_err:
                p.extend(first_err)
        extra = sorted(f for f in frames if f not in allowed and not (f > until and f % every == 0))
        if extra:
            p.append(f"{key} only at the frames the test takes ({sched[0]}..{sched[-1]} every {every}), found "
                     f"{len(extra)} other frame(s), first {extra[0]}")
    pert = rec.get("perturbed")
    if perturbed:
        frame = pert.get("frame") if isinstance(pert, dict) else None
        if frame != test["perturb"] or type(frame) is not int:
            p.append(f"the run changed deliberately at frame {test['perturb']}, found {frame!r}")
    elif pert:
        p.append(f"no deliberate change in the run, found {pert!r}")
    return p


def completeness_problems(test, rec):
    """What makes a record of this test incomplete: an outcome other than pass, or any frame the test takes
    missing. Empty when the run finished every frame."""
    p = []
    if rec.get("outcome") != "pass":
        p.append(f"outcome 'pass', found {rec.get('outcome')!r}")
    want = expected_scenario(test, False)
    for key, sched in schedule(test).items():
        frames, err = _frame_table(rec, key)
        if err:
            p.append(err)
            continue
        if key == "crcs" and want["kind"] == "reload":
            _, first_err = _reload_first_crc(want, rec, frames, sched)
            p.extend(first_err)
        missing = sorted(set(sched) - set(frames))
        if missing:
            p.append(f"{key} at all {len(sched)} frames {sched[0]}..{sched[-1]}, found {len(sched) - len(missing)} "
                     f"(first missing {missing[0]})")
    return p


def record_name(test, retail, perturbed):
    """The file game_smoke.py writes in its build/game/: <scenario>_<image>.json (its finish())."""
    stem = {"record": "record", "reload": "reload"}[test["kind"]] + ("_perturbed" if perturbed else "")
    return f"{stem}_{'retail' if retail else 'real'}.json"


def crc_compare(control, run, until=None):
    """Frames both records hold (up to `until`), how many are equal, the first that differs, the last frame run."""
    c, h = _frames(control.get("crcs")), _frames(run.get("crcs"))
    if until is not None:
        c = {f: v for f, v in c.items() if f <= until}
    frames = sorted(set(c) & set(h))
    first = next((f for f in frames if c[f] != h[f]), None)
    pert = run.get("perturbed")
    return {"frames_compared": len(frames), "frames_equal": sum(c[f] == h[f] for f in frames),
            "first_divergent_frame": first, "last_frame": max(h, default=None), "control_frames": len(c),
            "perturbed_frame": pert.get("frame") if isinstance(pert, dict) else None}


def reload_compare(control, run, until=None):
    def cmp(a, b, cap=None):
        a, b = _frames(a), _frames(b)
        if cap is not None:
            a = {f: v for f, v in a.items() if f <= cap}
            b = {f: v for f, v in b.items() if f <= cap}
        fr = sorted(set(a) & set(b))
        return {"frames_compared": len(fr), "frames_equal": sum(a[f] == b[f] for f in fr),
                "first_divergent_frame": next((f for f in fr if a[f] != b[f]), None)}
    return {"outcome": run.get("outcome"), "after_load": cmp(control.get("crcs"), run.get("crcs"), until),
            "before_load": cmp(control.get("crcs_before_load"), run.get("crcs_before_load"))}


def judge_test(test, found, rc, done=None):
    """status: pass | differs | crash | control-blind. `detail` says what was expected and what was found.

    A run whose frames all held still fails as a crash when the game did not exit cleanly: no exit record, or an
    exit code other than 0 (a crash in shutdown or in static destructors happens after the last checksum)."""
    verdict = _judge_frames(test, found, rc, done)
    if verdict["status"] not in ("pass",):
        return verdict
    if not done or "rc" not in done:
        return dict(verdict, status="crash", detail="expected an exit record from the game run; found none, so a "
                                                    "crash at shutdown cannot be ruled out")
    if done["rc"] != 0:
        return dict(verdict, status="crash", detail=f"expected the game to exit with code 0; found {done['rc']} "
                                                    f"after: {verdict['detail']}")
    return verdict


def _judge_frames(test, found, rc, done=None):
    done = done or {}
    base = {"name": test["name"], "game_exit": done.get("rc", rc)}
    if test["kind"] == "reload":
        if not found:
            return dict(base, status="crash", detail="expected a save/load record; found none (the game did not finish)")
        a, b = found["after_load"], found["before_load"]
        out = dict(base, outcome=found["outcome"], after_load=a, before_load=b)
        if found["outcome"] != "pass" and a["frames_compared"] == 0:
            return dict(out, status="crash", detail=f"expected outcome pass; found {found['outcome']!r} with no frames after the load")
        minimum = {"before the save": test.get("expect_before", 1), "after the load": test.get("expect_after", 1)}
        for label, part in (("before the save", b), ("after the load", a)):
            if part["frames_compared"] < minimum[label]:
                return dict(out, status="crash", detail=f"expected at least {minimum[label]} checksum frames {label}; "
                                                        f"found {part['frames_compared']}")
            if part["first_divergent_frame"] is not None:
                return dict(out, status="differs", first_divergent_frame=part["first_divergent_frame"],
                            detail=f"expected every frame {label} equal; first differing frame {part['first_divergent_frame']}")
        if found["outcome"] != "pass":
            return dict(out, status="crash", detail=f"expected outcome pass; found {found['outcome']!r}")
        return dict(out, status="pass", detail=f"after the load {a['frames_equal']}/{a['frames_compared']} equal, "
                                              f"before {b['frames_equal']}/{b['frames_compared']}")
    if not found:
        return dict(base, status="crash", detail="expected a checksum record; found none (the game did not start or crashed)")
    out = dict(base, frames_compared=found["frames_compared"], frames_equal=found["frames_equal"],
               first_divergent_frame=found["first_divergent_frame"], last_frame=found["last_frame"])
    first, want = found["first_divergent_frame"], test["expect_frames"]
    if "perturb" in test:
        if found["frames_compared"] < want:
            return dict(out, status="crash", detail=f"expected the changed run to hold all {want} frames; found "
                                                     f"{found['frames_compared']} (last frame reached {found['last_frame']})")
        if found.get("perturbed_frame") != test["perturb"]:
            return dict(out, status="control-blind",
                        detail=f"expected the run changed deliberately at frame {test['perturb']}; found the change "
                               f"at {found.get('perturbed_frame')!r}, so the comparison cannot be trusted")
        if first == test["perturb"]:          # every frame before it is present and equal
            return dict(out, status="pass", detail=f"the deliberately changed run was caught at frame {first}")
        if first is None:
            return dict(out, status="control-blind",
                        detail=f"expected the changed run to differ at frame {test['perturb']}; found no difference "
                               f"in {found['frames_compared']} frames, so the comparison cannot be trusted")
        return dict(out, status="control-blind",
                    detail=f"expected the changed run to differ first at frame {test['perturb']}; found frame {first}")
    if first is not None:
        return dict(out, status="differs", detail=f"expected {want} equal frames; first differing frame {first} "
                                                   f"({found['frames_equal']}/{found['frames_compared']} equal)")
    if found["frames_compared"] < want:
        return dict(out, status="crash", detail=f"expected {want} compared frames; found {found['frames_compared']} "
                                                 f"(last frame reached {found['last_frame']})")
    return dict(out, status="pass", detail=f"{found['frames_equal']}/{found['frames_compared']} frames equal")


def merge_shards(shards_dir, sha, files):
    """Join the compile shards; refuse a missing, foreign, duplicated or incomplete shard."""
    infos, results = [], {}
    for d in sorted(Path(shards_dir).iterdir()):
        if not (d / "shard.json").is_file():
            continue
        info = json.loads((d / "shard.json").read_text())
        if info["sha"] != sha:
            raise ValueError(f"expected compile shards of {sha}; found one of {info['sha']}")
        infos.append(info)
        for line in (d / "judge.jsonl").read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                if r["tu"] in results:
                    raise ValueError(f"expected each file in one shard; found {r['tu']} twice")
                results[r["tu"]] = r
    n = {i["shards"] for i in infos}
    if len(n) != 1 or sorted(i["shard"] for i in infos) != list(range(n.pop())):
        raise ValueError(f"expected every compile shard once; found shards {sorted(i['shard'] for i in infos)}")
    missing = sorted(set(files) - set(results))
    if missing or set(results) - set(files):
        raise ValueError(f"expected a judge result for each of {len(files)} source files; found {len(results)} "
                         f"(missing {len(missing)}, first {missing[:1]})")
    summary = {k: sum(i[k] for i in infos) for k in ("files", "compiled", "compile_errors", "fully_matching")}
    summary["shards"] = len(infos)
    summary["slowest_shard_s"] = max(i["seconds"] for i in infos)
    return [results[t] for t in sorted(results)], summary
