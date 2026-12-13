"""The link base's symbol index: every exit.rsp input's defined and undefined names, as data.

index.json is the format to publish and download. It is plain JSON with a versioned schema, checked field by field
when read, and, when the base carries MANIFEST.sha256, checked against the manifest's SHA-256 first. index.pkl is
the older format: unpickling runs code, so it is read only from a base the user built themselves and only when
NIGHTLY_INDEX_PICKLE=1 says so. Not copied from the hand-run planner; see ci/nightly/PROVENANCE.md.
"""
import hashlib
import json
import os
import re
from pathlib import Path

SCHEMA = "bfme2-link-index"
VERSION = 1
MANIFEST = "MANIFEST.sha256"
_SHA = re.compile(r"[0-9a-f]{64}")


class RefIndexError(ValueError):
    pass


def _fail(expected, found):
    raise RefIndexError(f"expected {expected}; found {found}")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_manifest(path):
    """{relative posix path: sha256} from a sha256sum-format file; refuses malformed or repeated lines."""
    out = {}
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        digest, sep, name = line.partition("  ")
        if not sep or not _SHA.fullmatch(digest) or not name or name.startswith(("/", "*")) or ".." in name.split("/"):
            _fail(f"'<sha256>  <relative path>' on {Path(path).name} line {n}", repr(line[:120]))
        if name in out:
            _fail(f"each path once in {Path(path).name}", f"{name} twice")
        out[name] = digest
    return out


def manifest_lines(root, skip=(MANIFEST, "index.pkl")):
    """The sha256sum lines of every regular file under root, sorted by path; index.pkl is never listed."""
    root = Path(root)
    rels = []
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            if rel in skip:
                continue
            if "\n" in rel or "\\" in rel:
                _fail("file names without newlines or backslashes", repr(rel))
            rels.append(rel)
    return [f"{sha256_file(root / r)}  {r}" for r in sorted(rels)]


# What the link reads from the base besides index.json and the inputs it lists: always, and when present.
REQUIRED = ("build/exit_link/retail.def", "build/exit_link/retail_resources.obj", "reverse/functions.csv",
            "reverse/data_rows.csv")
OPTIONAL = ("build/exit_link/exit.rsp", "build/exit_link/base_repairs.rsp", "build/exit_link/diagnostic_stubs_main.obj",
            "build/exit_link/diagnostic_stubs.obj")


def required_inputs(root):
    """Every file of the base the link reads: index.json, each input index.json lists, REQUIRED, and each of
    OPTIONAL the base holds."""
    root = Path(root)
    try:
        order = json.loads((root / "index.json").read_text(encoding="utf-8")).get("order")
    except (OSError, ValueError, AttributeError) as e:
        _fail(f"{root / 'index.json'} readable, with its list of inputs", f"{type(e).__name__}: {e}")
    if not (isinstance(order, list) and all(isinstance(x, str) for x in order)):
        _fail("index.json's order as a list of paths", type(order).__name__)
    return sorted({"index.json", *order, *REQUIRED, *(r for r in OPTIONAL if (root / r).is_file())})


def verify_manifest(root, only=None):
    """Every file the manifest lists (or just `only`) exists and has its SHA-256, and (unless `only`) the manifest
    lists every file the link reads (required_inputs), so a cut-down manifest is refused. Returns the number
    checked."""
    root = Path(root)
    m = read_manifest(root / MANIFEST)
    names = [only] if only else sorted(m)
    for name in names:
        if name not in m:
            _fail(f"{name} listed in {root / MANIFEST}", "no line for it")
        p = root / name
        if not p.is_file():
            _fail(f"{p} (listed in the manifest)", "no such file")
        got = sha256_file(p)
        if got != m[name]:
            _fail(f"{name} to have SHA-256 {m[name]} as the manifest says", got)
    if not only:
        unlisted = [r for r in required_inputs(root) if r not in m]
        if unlisted:
            _fail(f"{root / MANIFEST} to list every file the link reads", f"{len(unlisted)} not listed, first "
                  f"{unlisted[0]}")
    return len(names)


def _check_def(rel, name, d):
    if not (isinstance(d, list) and len(d) in (4, 5) and isinstance(d[0], bool) and isinstance(d[1], str)
            and isinstance(d[2], int) and isinstance(d[3], str) and (len(d) == 4 or isinstance(d[4], int))):
        _fail(f"{rel} def {name!r} as [comdat, kind, size, section(, number)]", repr(d)[:120])


def from_json(doc):
    """The planner's index dict from a parsed index.json, every field checked; secs keys become ints and alt pairs
    tuples again, exactly as coffsym.obj_symbols returns them."""
    if not isinstance(doc, dict):
        _fail("a JSON object", type(doc).__name__)
    if doc.get("schema") != SCHEMA or doc.get("version") != VERSION:
        _fail(f"schema {SCHEMA!r} version {VERSION}", f"{doc.get('schema')!r} version {doc.get('version')!r}")
    order, objects = doc.get("order"), doc.get("objects")
    if not (isinstance(order, list) and all(isinstance(x, str) for x in order)):
        _fail("order as a list of paths", type(order).__name__)
    if not isinstance(objects, dict):
        _fail("objects as an object", type(objects).__name__)
    if len(set(order)) != len(order) or set(order) != set(objects):
        _fail("order and objects to name the same inputs once each",
              f"{len(order)} in order ({len(set(order))} distinct), {len(objects)} objects")
    allowed = {"defs", "undefs", "weak", "refs", "secs", "alt", "include", "lib", "error"}
    out = {}
    for rel in order:
        o = objects[rel]
        if not isinstance(o, dict) or not {"defs", "undefs", "weak"} <= set(o) or set(o) - allowed:
            _fail(f"{rel} with defs, undefs, weak and only known fields", sorted(o) if isinstance(o, dict) else o)
        if not isinstance(o["defs"], dict):
            _fail(f"{rel} defs as an object", type(o["defs"]).__name__)
        for n, d in o["defs"].items():
            _check_def(rel, n, d)
        for k in ("undefs", "include"):
            if k in o and not (isinstance(o[k], list) and all(isinstance(x, str) for x in o[k])):
                _fail(f"{rel} {k} as a list of names", repr(o[k])[:120])
        if not (isinstance(o["weak"], dict) and all(isinstance(v, str) for v in o["weak"].values())):
            _fail(f"{rel} weak as name -> name", repr(o["weak"])[:120])
        o = dict(o)
        if "refs" in o:
            if not (isinstance(o["refs"], dict) and all(isinstance(v, list) and all(isinstance(i, int) for i in v)
                                                        for v in o["refs"].values())):
                _fail(f"{rel} refs as name -> section numbers", repr(o["refs"])[:120])
        if "secs" in o:
            secs = {}
            for k, v in (o["secs"] if isinstance(o["secs"], dict) else {None: None}).items():
                if not (isinstance(k, str) and k.isdigit() and isinstance(v, list) and len(v) == 4
                        and isinstance(v[0], bool) and isinstance(v[1], int) and isinstance(v[2], int)
                        and (v[3] is None or isinstance(v[3], str))):
                    _fail(f"{rel} secs as number -> [comdat, selection, associated, leader]", repr(o["secs"])[:120])
                secs[int(k)] = v
            o["secs"] = secs
        if "alt" in o:
            if not (isinstance(o["alt"], list) and all(isinstance(p, list) and len(p) == 2
                                                       and all(isinstance(x, str) for x in p) for p in o["alt"])):
                _fail(f"{rel} alt as [name, name] pairs", repr(o["alt"])[:120])
            o["alt"] = [tuple(p) for p in o["alt"]]
        if "lib" in o and o["lib"] is not True:
            _fail(f"{rel} lib true when present", repr(o["lib"]))
        if "error" in o and not isinstance(o["error"], str):
            _fail(f"{rel} error as text", repr(o["error"])[:120])
        out[rel] = o
    return {"order": list(order), "objects": out}


def to_json(idx):
    """index.json's text for a planner index dict: deterministic (input order kept, ASCII, no spaces)."""
    objects = {}
    for rel in idx["order"]:
        o = dict(idx["objects"][rel])
        if "secs" in o:
            o["secs"] = {str(k): list(v) for k, v in sorted(o["secs"].items())}
        if "alt" in o:
            o["alt"] = [list(p) for p in o["alt"]]
        objects[rel] = o
    doc = {"schema": SCHEMA, "version": VERSION, "order": list(idx["order"]), "objects": objects}
    return json.dumps(doc, ensure_ascii=True, separators=(",", ":")) + "\n"


def load(base, log=print):
    """The index of the link base at `base`: index.json (verified against MANIFEST.sha256 when the base has one),
    else index.pkl only with NIGHTLY_INDEX_PICKLE=1."""
    base = Path(base)
    js = base / "index.json"
    if js.is_file():
        if (base / MANIFEST).is_file():
            verify_manifest(base, only="index.json")
        return from_json(json.loads(js.read_text(encoding="utf-8")))
    pk = base / "index.pkl"
    if pk.is_file():
        if os.environ.get("NIGHTLY_INDEX_PICKLE") != "1":
            _fail(f"{js}, or NIGHTLY_INDEX_PICKLE=1 to read the legacy {pk} of a base you built yourself "
                  "(unpickling runs code: never use a downloaded index.pkl)", "only index.pkl")
        log(f"warning: reading the legacy pickle index {pk}; convert it with ci/nightly/local.py build-index")
        import pickle
        return pickle.loads(pk.read_bytes())
    _fail(f"{js} in the link base", "no index.json and no index.pkl")


def build(base, coffsym):
    """The index of a link base built from its own objects (no pickle): every exit.rsp input in link order, read
    with coffsym (the nightly image's indexer). Libraries list the names their archive symbol table defines."""
    base = Path(base)
    order, objects = [], {}
    for line in (base / "build/exit_link/exit.rsp").read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        m = re.fullmatch(r'(?:/DEF:)?"([^"]+)"', line, re.I)
        if not m:
            continue
        rel = m.group(1).replace("\\", "/")
        if rel in objects:
            continue
        p = base / rel
        if rel.lower().endswith(".lib"):
            o = {"lib": True, "defs": {n: [False, "lib", 0, ""] for n in sorted(coffsym.archive_symbols(p))},
                 "undefs": [], "weak": {}}
        else:
            try:
                o = coffsym.obj_symbols(p)
            except Exception as e:  # noqa: BLE001  (recorded in the index, as the image's indexer does)
                o = {"error": repr(e), "defs": {}, "undefs": [], "weak": {}}
        order.append(rel)
        objects[rel] = o
    if not order:
        _fail(f"input lines in {base / 'build/exit_link/exit.rsp'}", "none")
    return {"order": order, "objects": objects}
