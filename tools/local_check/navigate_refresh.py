"""A private, navigation-only overlay on a pinned navigator search database.

The caller already holds a read transaction on the original file. All writes
are to TEMP, on that same connection. Never commit, run executescript (which
can commit implicitly), or reopen the base by pathname during this operation.
"""
from collections import defaultdict, deque
import json
from pathlib import Path
import re
import sqlite3

from navigator_index import (MAX_SOURCE_FILE, VERSION, document, header_declarations,
                             impact_rows, include_targets, is_tu,
                             literal_includes_bytes, read_blobs, require, source_sites,
                             _header_inventory)
from tools.gates.git_objects import Git


OBJECT_ID = re.compile(r"[a-f0-9]{40}(?:[a-f0-9]{24})?")


MAX_TUS = 8
MAX_HEADERS = 16
TU_EXTS = (".cpp", ".c")
HEADER_EXTS = (".h", ".hpp", ".hh", ".inl", ".inc", ".tbl")
INDEXED_EXTS = TU_EXTS + HEADER_EXTS
SENSITIVE_PREFIXES = ("config/", "worklist/", "reference/", "baseline/", "expected/")
_TU_PATH = re.compile(r"src/(?:[A-Za-z0-9_+.-]+/)*[A-Za-z0-9_+.-]+\.(?i:c|cpp)")
_HEADER_PATH = re.compile(r"(?:src|include)/(?:[A-Za-z0-9_+.-]+/)*[A-Za-z0-9_+.-]+\.(?i:h|hpp|hh|inl|inc|tbl)")
_RESERVED_DEVICE = re.compile(r"(?i:con|aux|nul|prn|com[1-9]|lpt[1-9])")


def _safe_parts(path):
    return all(part and part not in {".", ".."} and not part.endswith(".") and part.lower() != ".git"
               and not _RESERVED_DEVICE.fullmatch(part.split(".")[0])
               for part in path.split("/"))


def _check_tu(tu):
    require(isinstance(tu, str) and _TU_PATH.fullmatch(tu) and _safe_parts(tu), f"unsafe TU path {tu!r}")


def _check_header(path):
    require(isinstance(path, str) and _HEADER_PATH.fullmatch(path) and _safe_parts(path),
            f"unsafe header path {path!r}")


def _filename(path):
    return Path(path).name.casefold()


def _path_suffixes(path):
    pieces = path.casefold().split("/")
    return tuple("/".join(pieces[i:]) for i in range(len(pieces)))


def _record(db, sql):
    rows = db.execute(sql).fetchmany(2)
    require(len(rows) == 1 and isinstance(rows[0][0], str), "expected one index metadata record")
    return document(rows[0][0].encode())


def _inputs(git, meta, base, head):
    require(all(isinstance(oid, str) and OBJECT_ID.fullmatch(oid) for oid in (base, head)),
            "refresh requires full commit IDs")
    require(base != head, "refresh requires a different commit")
    require(type(meta.get("schema")) is int and meta["schema"] == VERSION and meta.get("revision") == base
            and meta.get("hosted_verified") is False and "navigation_only" not in meta,
            f"expected the original schema {VERSION} index at --refresh-from")
    # Resolve both objects as commits and bind the diff to their immutable trees.
    ids = git.run("rev-parse", base + "^{commit}", head + "^{commit}",
                  base + "^{tree}", head + "^{tree}").decode("ascii").splitlines()
    require(len(ids) == 4 and ids[:2] == [base, head] and ids[2] == meta.get("tree")
            and OBJECT_ID.fullmatch(ids[3]), "commit or indexed tree mismatch")
    tu_changes, header_changes, non_indexed = [], [], 0
    for change in git.diff(ids[2], ids[3]):
        path = change.path
        if path.startswith(("src/", "include/")):
            low = path.lower()
            if path.startswith("src/") and low.endswith(TU_EXTS):
                require(change.old and change.new and change.old.regular and change.new.regular
                        and change.old.oid != change.new.oid,
                        f"refresh requires edits to existing regular source/header files: {path}")
                _check_tu(path)
                tu_changes.append(change)
                require(len(tu_changes) <= MAX_TUS, f"refresh supports at most {MAX_TUS} changed TUs")
            elif low.endswith(HEADER_EXTS):
                if change.old is None:
                    require(change.new and change.new.regular,
                            f"refresh requires regular added header files: {path}")
                    _check_header(path)
                else:
                    require(change.new and change.old.regular and change.new.regular
                            and change.old.oid != change.new.oid,
                            f"refresh requires edits to existing regular source/header files: {path}")
                header_changes.append(change)
                require(len(header_changes) <= MAX_HEADERS,
                        f"refresh supports at most {MAX_HEADERS} changed headers")
            else:
                require(False, f"refresh requires a full build for {path}")
        elif path.startswith(SENSITIVE_PREFIXES):
            require(False, f"refresh requires a full build for {path}")
        else:
            non_indexed += 1
    require(tu_changes or header_changes or non_indexed, "refresh requires at least one changed file")
    return ids[2], ids[3], tu_changes, header_changes


def _resolve_includes(includes, lookup):
    targets, ambiguous = set(), set()
    for name in includes:
        if name is None:
            targets.add("*")
            continue
        group = include_targets(name, lookup)
        targets.update(group)
        if len(group) > 1:
            ambiguous.update(group)
    return targets, ambiguous


def _verify_and_diff_includes(db, path, old_body, new_body, lookup_base, lookup_head):
    """Fail closed on computed includes or DB drift; return delta when literal edges changed."""
    old_inc = literal_includes_bytes(old_body)
    new_inc = literal_includes_bytes(new_body)
    require(None not in old_inc and None not in new_inc,
            f"computed includes require a full build: {path}")
    old_targets, old_amb = _resolve_includes(old_inc, lookup_base)
    for table, expected in (("includes", old_targets), ("ambiguous_includes", old_amb)):
        actual = {r[0] for r in db.execute(f"SELECT target FROM main.{table} WHERE path=?", (path,))}
        require(actual == expected, f"indexed includes disagree with source: {path}")
    if new_inc == old_inc and lookup_head is lookup_base:
        return None
    new_targets, new_amb = _resolve_includes(new_inc, lookup_head)
    if new_targets == old_targets and new_amb == old_amb:
        return None
    return path, old_targets, new_targets, new_amb


def _unit(db, change, blobs, lookup_base, lookup_head):
    path = change.path
    row = db.execute("""SELECT sha FROM main.sources JOIN main.source_paths USING(path)
                        WHERE path=? AND suffix=? AND is_tu=1""", (path, path.casefold())).fetchone()
    require(row and row[0] == change.old.oid and is_tu(path), f"stale or missing source: {path}")
    old, new = blobs[change.old.oid], blobs[change.new.oid]
    for body in (old, new):
        require(b"\0" not in body, f"binary TU: {path}")
        body.decode("utf-8-sig")
    inc_delta = _verify_and_diff_includes(db, path, old, new, lookup_base, lookup_head)
    before, _ = source_sites(path, old, anchors_only=True)
    after, mentions = source_sites(path, new)
    require(len(dict(before)) == len(before)
            and [rva for rva, _ in before] == [rva for rva, _ in after],
            f"changed or duplicate FUNCTION anchors: {path}")
    indexed = db.execute("SELECT rva,line FROM main.functions WHERE tu=? AND line IS NOT NULL", (path,))
    require(dict(indexed) == dict(before), f"indexed anchors disagree with source: {path}")
    db.execute("INSERT INTO changed VALUES (?,?,?)", (path, _filename(path), change.new.oid))
    db.executemany("INSERT INTO moved VALUES (?,?)", after)
    db.executemany("INSERT OR IGNORE INTO new_mentions VALUES (?,?,?)", mentions)
    return inc_delta


def _index_header_body(db, path, oid, new, new_text, inventory_fn, next_decl_id, *, old_decl_ids=()):
    decls, gate_decls, opaque_count, opaque_cands = header_declarations(path, new_text, inventory_fn)
    decl_rows = []
    key_rows = []
    for line, qualified, kind in decls:
        decl_id = next_decl_id
        next_decl_id += 1
        decl_rows.append((decl_id, path, line, qualified, kind))
        parts = qualified.casefold().split("::")
        for i in range(len(parts)):
            key_rows.append(("::".join(parts[i:]), decl_id))

    _, mentions = source_sites(path, new)
    db.execute("INSERT INTO changed VALUES (?,?,?)", (path, _filename(path), oid))
    db.execute("INSERT INTO changed_headers VALUES (?)", (path,))
    if old_decl_ids:
        db.executemany("INSERT INTO old_decl_ids VALUES (?)", ((row_id,) for row_id in old_decl_ids))
    if decl_rows:
        db.executemany("INSERT INTO new_declarations VALUES (?,?,?,?,?)", decl_rows)
    if key_rows:
        db.executemany("INSERT OR IGNORE INTO new_decl_keys VALUES (?,?)", key_rows)
    if mentions:
        db.executemany("INSERT OR IGNORE INTO new_mentions VALUES (?,?,?)", mentions)
    return (gate_decls, opaque_count, opaque_cands), next_decl_id


def _header(db, change, blobs, lookup_base, lookup_head, inventory_fn, next_decl_id):
    path = change.path
    row = db.execute("""SELECT sha FROM main.sources JOIN main.source_paths USING(path)
                        WHERE path=? AND suffix=? AND is_tu=0""", (path, path.casefold())).fetchone()
    require(row and row[0] == change.old.oid and not is_tu(path), f"stale or missing header: {path}")
    require(db.execute("SELECT 1 FROM main.functions WHERE tu=? LIMIT 1", (path,)).fetchone() is None,
            f"unexpected function owner for header: {path}")
    old, new = blobs[change.old.oid], blobs[change.new.oid]
    for body in (old, new):
        require(b"\0" not in body, f"binary header: {path}")
    old_text = old.decode("utf-8-sig").replace("\r\n", "\n")
    new_text = new.decode("utf-8-sig").replace("\r\n", "\n")
    inc_delta = _verify_and_diff_includes(db, path, old, new, lookup_base, lookup_head)

    old_decls, old_gate_decls, old_opaque, old_opaque_cands = header_declarations(path, old_text, inventory_fn)
    main_rows = db.execute(
        "SELECT rowid, line, name, kind FROM main.declarations WHERE path=?", (path,)).fetchall()
    require(sorted((r[1], r[2], r[3]) for r in main_rows) == old_decls,
            f"indexed declarations disagree with source: {path}")

    (new_gate_decls, new_opaque, new_opaque_cands), next_decl_id = _index_header_body(
        db, path, change.new.oid, new, new_text, inventory_fn, next_decl_id,
        old_decl_ids=(r[0] for r in main_rows))
    decl_delta = new_gate_decls - old_gate_decls
    opaque_delta = new_opaque - old_opaque
    opaque_cand_delta = new_opaque_cands - old_opaque_cands
    return inc_delta, decl_delta, opaque_delta, opaque_cand_delta, next_decl_id


def _added_header(db, change, blobs, lookup_head, inventory_fn, next_decl_id):
    path = change.path
    require(not is_tu(path), f"added TU requires a full build: {path}")
    require(db.execute("SELECT 1 FROM main.sources WHERE path=?", (path,)).fetchone() is None,
            f"added header already indexed: {path}")
    require(db.execute("SELECT 1 FROM main.functions WHERE tu=? LIMIT 1", (path,)).fetchone() is None,
            f"unexpected function owner for header: {path}")
    require(db.execute("SELECT 1 FROM main.declarations WHERE path=? LIMIT 1", (path,)).fetchone() is None,
            f"indexed declarations disagree with source: {path}")
    for table in ("includes", "ambiguous_includes"):
        require(db.execute(f"SELECT 1 FROM main.{table} WHERE path=? LIMIT 1", (path,)).fetchone() is None
                and db.execute(f"SELECT 1 FROM main.{table} WHERE target=? LIMIT 1", (path,)).fetchone() is None,
                f"indexed includes disagree with source: {path}")
    require(db.execute("SELECT 1 FROM main.impact WHERE target=?", (path,)).fetchone() is None,
            f"added header already in impact: {path}")
    new = blobs[change.new.oid]
    require(b"\0" not in new, f"binary header: {path}")
    new_text = new.decode("utf-8-sig").replace("\r\n", "\n")
    new_inc = literal_includes_bytes(new)
    require(None not in new_inc, f"computed includes require a full build: {path}")
    new_targets, new_amb = _resolve_includes(new_inc, lookup_head)
    inc_delta = (path, set(), new_targets, new_amb) if (new_targets or new_amb) else None

    (new_gate_decls, new_opaque, new_opaque_cands), next_decl_id = _index_header_body(
        db, path, change.new.oid, new, new_text, inventory_fn, next_decl_id)
    return inc_delta, new_gate_decls, new_opaque, new_opaque_cands, next_decl_id


def _verified_base_sources(db, git, base_tree, added_suffixes, lookup_base):
    base_sources = {
        path: entry for path, entry in git.tree(base_tree, "src", "include")
        if path.startswith(("src/", "include/")) and path.lower().endswith(INDEXED_EXTS)
    }
    for path, entry in base_sources.items():
        require(entry.regular, f"expected regular tracked file: {path}")
    db_sources = {r[0]: (r[1], r[2]) for r in db.execute("SELECT path, filename, sha FROM main.sources")}
    expected_sources = {path: (_filename(path), entry.oid) for path, entry in base_sources.items()}
    require(db_sources == expected_sources, "indexed sources disagree with base tree")
    expected_aliases = defaultdict(set)
    for path in base_sources:
        for suffix in _path_suffixes(path):
            if suffix in added_suffixes:
                expected_aliases[suffix].add(path)
    for suffix in added_suffixes:
        require(lookup_base(suffix) == expected_aliases.get(suffix, set()),
                f"indexed source_paths disagree with base tree: {suffix}")
    return base_sources


def _unchanged_include_deltas(db, git, base_sources, edited_paths, added_suffixes, lookup_base, lookup_head):
    unchanged = [(path, entry.oid) for path, entry in base_sources.items() if path not in edited_paths]
    if not unchanged:
        return []
    unique_oids = list(dict.fromkeys(oid for _, oid in unchanged))
    affected_oids = {}
    for oid, (_, data) in zip(unique_oids, read_blobs(git, unique_oids, MAX_SOURCE_FILE), strict=True):
        require(data is not None, "oversize Git blob")
        incs = literal_includes_bytes(data)
        if any(name is not None and include_targets(name, added_suffixes.get) for name in incs):
            affected_oids[oid] = incs
    if not affected_oids:
        return []
    deltas = []
    for path, oid in unchanged:
        incs = affected_oids.get(oid)
        if incs is None:
            continue
        old_targets, old_amb = _resolve_includes(incs, lookup_base)
        for table, expected in (("includes", old_targets), ("ambiguous_includes", old_amb)):
            actual = {r[0] for r in db.execute(f"SELECT target FROM main.{table} WHERE path=?", (path,))}
            require(actual == expected, f"indexed includes disagree with source: {path}")
        new_targets, new_amb = _resolve_includes(incs, lookup_head)
        if new_targets != old_targets or new_amb != old_amb:
            deltas.append((path, old_targets, new_targets, new_amb))
    return deltas


def _update_includes_and_impact(db, include_deltas, added_paths=()):
    """Update includes, ambiguous_includes, and exact transitive impact in TEMP."""
    added = set(added_paths)
    changed_paths = {path for path, _, _, _ in include_deltas}
    seeds = set(added)
    if include_deltas:
        db.execute("CREATE TEMP TABLE changed_inc(path TEXT PRIMARY KEY) WITHOUT ROWID")
        db.execute("CREATE TEMP TABLE new_includes(target TEXT, path TEXT, PRIMARY KEY(target,path)) WITHOUT ROWID")
        db.execute("CREATE INDEX temp.new_by_includer ON new_includes(path,target)")
        db.execute("""CREATE TEMP TABLE new_ambiguous_includes(target TEXT, path TEXT,
                      PRIMARY KEY(target,path)) WITHOUT ROWID""")
        db.execute("CREATE INDEX temp.new_amb_by_includer ON new_ambiguous_includes(path,target)")
        db.executemany("INSERT INTO changed_inc VALUES (?)", ((p,) for p in changed_paths))

        inc_rows = []
        amb_rows = []
        for path, old_targets, new_targets, new_amb in include_deltas:
            seeds.update(old_targets ^ new_targets)
            for target in new_targets:
                inc_rows.append((target, path))
            for target in new_amb:
                amb_rows.append((target, path))
        if inc_rows:
            db.executemany("INSERT INTO new_includes VALUES (?,?)", sorted(inc_rows))
        if amb_rows:
            db.executemany("INSERT INTO new_ambiguous_includes VALUES (?,?)", sorted(amb_rows))

        db.execute("""CREATE TEMP VIEW includes AS
                      SELECT target,path FROM main.includes WHERE path NOT IN (SELECT path FROM changed_inc)
                      UNION ALL SELECT target,path FROM new_includes""")
        db.execute("""CREATE TEMP VIEW ambiguous_includes AS
                      SELECT target,path FROM main.ambiguous_includes WHERE path NOT IN (SELECT path FROM changed_inc)
                      UNION ALL SELECT target,path FROM new_ambiguous_includes""")

    db.execute("CREATE TEMP TABLE new_impact(target TEXT PRIMARY KEY, count INTEGER, units TEXT) WITHOUT ROWID")
    if not include_deltas and db.execute("SELECT 1 FROM main.includes WHERE target='*' LIMIT 1").fetchone() is None:
        if added:
            db.executemany("INSERT INTO new_impact VALUES (?,?,?)", ((p, 0, "[]") for p in sorted(added)))
    else:
        # Reconstruct exact transitive impact for every target reachable from changed edges.
        old_forward = defaultdict(set)
        new_forward = defaultdict(set)
        new_reverse = defaultdict(set)
        for target, includer in db.execute("SELECT target, path FROM main.includes"):
            old_forward[includer].add(target)
            if includer not in changed_paths:
                new_forward[includer].add(target)
                new_reverse[target].add(includer)
        for path, _, new_targets, _ in include_deltas:
            for target in new_targets:
                new_forward[path].add(target)
                new_reverse[target].add(path)

        affected = set(seeds)
        queue = deque(seeds)
        while queue:
            node = queue.popleft()
            for nxt in old_forward.get(node, set()) | new_forward.get(node, set()):
                if nxt not in affected:
                    affected.add(nxt)
                    queue.append(nxt)

        all_paths = [r[0] for r in db.execute("SELECT path FROM main.sources")] + sorted(added)
        # A path reaching a computed include can affect every unit's scope.
        targets = None if "*" in affected else affected
        db.executemany("INSERT INTO new_impact VALUES (?,?,?)", impact_rows(new_reverse, all_paths, is_tu, targets))

    db.execute("""CREATE TEMP VIEW impact AS
                  SELECT target,count,units FROM main.impact WHERE target NOT IN (SELECT target FROM new_impact)
                  UNION ALL SELECT target,count,units FROM new_impact""")


def _metadata(db, git, original, head, tree, tu_changes, header_changes, added_headers,
              decl_delta, opaque_delta, opaque_cand_delta, base_sources=None):
    # Carry only fields derived from unchanged inputs. In particular, even
    # untouched TUs have no measurements or object inventory at this commit.
    keep = ("schema", "map_sha256", "rows", "assigned", "header_inventory", "donor_hints")
    require(all(key in original for key in keep) and isinstance(original["map_sha256"], str)
            and re.fullmatch("[0-9a-f]{64}", original["map_sha256"]), "incomplete index metadata")
    meta = {key: original[key] for key in keep}
    if header_changes:
        hi = original["header_inventory"]
        require(isinstance(hi, dict) and all(
            type(hi.get(k)) is int for k in ("headers", "declarations", "opaque_regions", "opaque_candidates")
        ), "incomplete header inventory metadata")
        if base_sources is not None:
            base_header_count = sum(1 for p in base_sources if not p.lower().endswith(TU_EXTS))
            require(hi["headers"] == base_header_count, "inconsistent header inventory counts")
        updated_headers = hi["headers"] + len(added_headers)
        updated_decls = hi["declarations"] + decl_delta
        updated_opaque = hi["opaque_regions"] + opaque_delta
        updated_opaque_cands = hi["opaque_candidates"] + opaque_cand_delta
        require(updated_headers >= 0 and updated_decls >= 0 and updated_opaque >= 0
                and 0 <= updated_opaque_cands <= updated_opaque,
                "inconsistent header inventory counts")
        meta["header_inventory"] = dict(hi, headers=updated_headers, declarations=updated_decls,
                                        opaque_regions=updated_opaque,
                                        opaque_candidates=updated_opaque_cands)
    meta.update(revision=head, tree=tree, refreshed_from=original["revision"], navigation_only=True,
                changed_tus=[item.path for item in tu_changes], checker=None, measured=0, hosted_verified=False)
    if header_changes:
        meta["changed_headers"] = [item.path for item in header_changes]
    if added_headers:
        meta["added_headers"] = [item.path for item in added_headers]
    if "references" in original:
        from reference_index import RETAIL_SHA256
        refs = _record(db, "SELECT metrics FROM main.ref_meta")
        require(refs == original["references"] and refs.get("revision") == original["revision"]
                and refs.get("tree") == original["tree"] and refs.get("retail_sha256") == RETAIL_SHA256
                and refs.get("retail_blob") == git.ledger_oid(original["tree"], "baseline/game.dat"),
                "static references disagree with the indexed snapshot")
        # The whole-tree diff proves the retail image, map and symbols identical.
        # lookup() reads coverage independently, so give it the same provenance.
        meta["references"] = dict(refs, revision=head, tree=tree, reused_from=original["revision"])
        db.execute("CREATE TEMP TABLE ref_meta(metrics TEXT)")
        db.execute("INSERT INTO temp.ref_meta VALUES (?)", (json.dumps(meta["references"]),))
    db.execute("CREATE TEMP TABLE metadata(record TEXT)")
    db.execute("INSERT INTO temp.metadata VALUES (?)", (json.dumps(meta),))
    return meta


def _guard(action, table, column, database, source):
    """Fail closed if a later query accidentally reaches past the overlay."""
    if action == sqlite3.SQLITE_READ and database == "main":
        if (table in {"metadata", "prepared", "ref_meta"} or table.startswith("link_")
                or table == "functions" and column in {"status", "percent", "proven", "verified"}):
            return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def refresh(db, repo, base, head):
    original = _record(db, "SELECT record FROM main.metadata")
    include_deltas = []
    decl_delta = opaque_delta = opaque_cand_delta = 0
    base_sources = None
    with Git(repo) as git:
        base_tree, tree, tu_changes, header_changes = _inputs(git, original, base, head)
        added_headers = [ch for ch in header_changes if ch.old is None]
        edited_headers = [ch for ch in header_changes if ch.old is not None]
        db.execute("CREATE TEMP TABLE changed(path TEXT PRIMARY KEY, filename TEXT, sha TEXT) WITHOUT ROWID")
        db.execute("CREATE INDEX temp.changed_by_file ON changed(filename, path)")
        db.execute("CREATE TEMP TABLE moved(rva INTEGER PRIMARY KEY, line INTEGER)")
        db.execute("""CREATE TEMP TABLE new_mentions(word TEXT, path TEXT, line INTEGER,
                      PRIMARY KEY(word,path,line)) WITHOUT ROWID""")
        indexed_changes = tu_changes + header_changes
        if indexed_changes:
            oids = dict.fromkeys(oid for ch in indexed_changes
                                 for oid in ((ch.old.oid, ch.new.oid) if ch.old else (ch.new.oid,)))
            blobs = {}
            for oid, (_, data) in zip(oids, read_blobs(git, oids, MAX_SOURCE_FILE), strict=True):
                require(data is not None, "oversize Git blob")
                blobs[oid] = data
            suffix_cache = {}

            def lookup_base(key):
                found = suffix_cache.get(key)
                if found is None:
                    found = {r[0] for r in db.execute(
                        "SELECT path FROM main.source_paths WHERE suffix=?", (key,))}
                    suffix_cache[key] = found
                return found

            if added_headers:
                added_suffixes = defaultdict(set)
                added_source_path_rows = []
                for ch in added_headers:
                    for suffix in _path_suffixes(ch.path):
                        added_suffixes[suffix].add(ch.path)
                        added_source_path_rows.append((suffix, ch.path, 0))
                base_sources = _verified_base_sources(db, git, base_tree, added_suffixes, lookup_base)

                def lookup_head(key):
                    extra = added_suffixes.get(key)
                    found = lookup_base(key)
                    return found | extra if extra else found

                db.execute("""CREATE TEMP TABLE added_source_paths(suffix TEXT, path TEXT, is_tu INTEGER,
                              PRIMARY KEY(suffix,path)) WITHOUT ROWID""")
                db.execute("CREATE INDEX temp.added_unit_paths ON added_source_paths(suffix,path) WHERE is_tu=1")
                db.executemany("INSERT INTO added_source_paths VALUES (?,?,?)", sorted(added_source_path_rows))
            else:
                added_suffixes = None
                lookup_head = lookup_base

            for change in tu_changes:
                delta = _unit(db, change, blobs, lookup_base, lookup_head)
                if delta is not None:
                    include_deltas.append(delta)

            if header_changes:
                inventory_fn = _header_inventory()
                db.execute("CREATE TEMP TABLE changed_headers(path TEXT PRIMARY KEY) WITHOUT ROWID")
                db.execute("CREATE TEMP TABLE old_decl_ids(id INTEGER PRIMARY KEY)")
                db.execute("""CREATE TEMP TABLE new_declarations(
                              id INTEGER PRIMARY KEY, path TEXT, line INTEGER, name TEXT, kind TEXT)""")
                db.execute("CREATE INDEX temp.new_by_declaration ON new_declarations(path,line,name,kind)")
                db.execute("""CREATE TEMP TABLE new_decl_keys(word TEXT, subject INTEGER,
                              PRIMARY KEY(word,subject)) WITHOUT ROWID""")
                next_decl_id = db.execute("SELECT coalesce(max(rowid), 0) FROM main.declarations").fetchone()[0] + 1
                for change in header_changes:
                    if change.old is None:
                        delta, d_delta, o_delta, oc_delta, next_decl_id = _added_header(
                            db, change, blobs, lookup_head, inventory_fn, next_decl_id)
                    else:
                        delta, d_delta, o_delta, oc_delta, next_decl_id = _header(
                            db, change, blobs, lookup_base, lookup_head, inventory_fn, next_decl_id)
                    decl_delta += d_delta
                    opaque_delta += o_delta
                    opaque_cand_delta += oc_delta
                    if delta is not None:
                        include_deltas.append(delta)

            if added_headers:
                edited_paths = {ch.path for ch in tu_changes} | {ch.path for ch in edited_headers}
                include_deltas.extend(
                    _unchanged_include_deltas(db, git, base_sources, edited_paths,
                                              added_suffixes, lookup_base, lookup_head))

            if include_deltas or added_headers:
                _update_includes_and_impact(db, include_deltas, added_paths=[ch.path for ch in added_headers])

        meta = _metadata(db, git, original, head, tree, tu_changes, header_changes, added_headers,
                         decl_delta, opaque_delta, opaque_cand_delta, base_sources)

    # Keep primary-key, by_tu and word lookups indexed. A path exclusion is
    # needed even when a changed file has no remaining mentions at all.
    db.execute("""CREATE TEMP VIEW functions AS
                  SELECT f.rva,f.role,f.name,f.size,f.owner,f.tu,coalesce(m.line,f.line) AS line,
                         f.tier,f.confidence,f.evidence,NULL AS status,NULL AS percent,
                         NULL AS proven,NULL AS verified
                  FROM main.functions f LEFT JOIN moved m ON m.rva=f.rva""")
    db.execute("""CREATE TEMP VIEW sources AS
                  SELECT path,filename,sha FROM main.sources WHERE path NOT IN (SELECT path FROM changed)
                  UNION ALL SELECT path,filename,sha FROM changed""")
    if added_headers:
        db.execute("""CREATE TEMP VIEW source_paths AS
                      SELECT suffix,path,is_tu FROM main.source_paths
                      UNION ALL SELECT suffix,path,is_tu FROM added_source_paths""")
    db.execute("""CREATE TEMP VIEW mentions AS
                  SELECT word,path,line FROM main.mentions WHERE path NOT IN (SELECT path FROM changed)
                  UNION ALL SELECT word,path,line FROM new_mentions""")
    if header_changes:
        db.execute("""CREATE TEMP VIEW declarations AS
                      SELECT rowid AS rowid,path,line,name,kind FROM main.declarations
                      WHERE path NOT IN (SELECT path FROM changed_headers)
                      UNION ALL SELECT id AS rowid,path,line,name,kind FROM new_declarations""")
    db.set_authorizer(_guard)
    return meta
