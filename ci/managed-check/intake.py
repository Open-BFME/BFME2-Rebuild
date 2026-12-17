"""Build a source-only delta against the protected revision or an actionable refusal."""
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import re
import sys
import tempfile

from common import PIN, REPO_ID, digest, drift_rollout, policy, read, validate_binding, write
from compact_extras import write_witnesses
from gitrepo import Change, Git, GitFailure, Refusal, safe_path
from fork_admission import TRUSTED_BATCH_KIND, check_policy, narrow, trusted_batch_eligible, wide_eligible
from pool_compare import projection
from pool_protocol import (DEVICE, MAX_FILE, MAX_FILES, MAX_SOURCE, PART,
                           compiler_source_problem, decode, encode)
from source_includes import _includes, _token_includes

MAX_AFFECTED = 512
_BLOB_BATCH = 2048
_SOURCE_EXTS = frozenset((".c", ".cpp", ".h", ".hpp", ".hh", ".inl", ".inc", ".tbl"))
_TU_EXTS = frozenset((".c", ".cpp"))


class Refused(Exception):
    def __init__(self, rule, location=None):
        super().__init__(rule)
        self.rule = rule
        self.location = location


def blob(git, rev, path):
    return git.run("cat-file", "blob", f"{rev}:{path}").stdout


def tu(path):
    if not path.startswith("src/"):
        return False
    dot = path.rfind(".", path.rfind("/") + 2)
    return dot >= 0 and path[dot:].lower() in _TU_EXTS


def expected_path(path):
    return "expected/" + path[4:] + ".json"


def missing_paths(git, pairs):
    """Check exact revision:path objects, preserving the callers' refusal order."""
    pairs = list(dict.fromkeys(pairs))
    if not pairs:
        return set()
    specs = [f"{rev}:{path}".encode("ascii") for rev, path in pairs]
    if any(b"\n" in spec or b"\0" in spec for spec in specs):
        raise ValueError("Unexpected path in the source plan.")
    data = b"\n".join(specs) + b"\n"
    reply = git.run("cat-file", "--batch-check", "--buffer", data=data).stdout
    if not reply.endswith(b"\n"):
        raise GitFailure("Incomplete object check response.")
    missing = set()
    for pair, spec, line in zip(pairs, specs, reply[:-1].split(b"\n"), strict=True):
        if line == spec + b" missing":
            missing.add(pair)
        elif not re.fullmatch(rb"[0-9a-f]{40} (?:blob|tree|commit|tag) [0-9]+", line):
            raise GitFailure("Unexpected object check response.")
    return missing


def missing_inputs(git, base, head, paths, *, present=None):
    pairs = (
        pair for path in paths
        for pair in ((base, expected_path(path)), (base, path), (head, path))
        if present is None or pair not in present
    )
    return missing_paths(git, pairs)


def literal_includes(content):
    """Return folded include names, with None for an unresolved operand."""
    return _includes(decode(content, MAX_FILE))


def affected(files, changed, *, include_cache=None):
    """Follow reverse include edges on either exact source tree."""
    if include_cache is None:
        include_cache = {}

    def names(content):
        if content not in include_cache:
            include_cache[content] = literal_includes(content)
        return include_cache[content]

    return _closure(files, changed, names)


def _operand_keys(name):
    """Return the normalized reverse-index key(s) for one folded include name."""
    if "/" in name or name in {".", ".."}:
        if ".." in name or "//" in name or "/." in name or name[0] in "/." or name[-1] == "/":
            pieces = name.split("/")
            norm = "/".join(part for part in pieces if part not in {"", ".", ".."})
            if ".." in pieces:
                return (pieces[-1], norm)
            return (norm,)
    return (name,)


def _walk_closure(files, changed, includers, computed):
    seen = set(changed)
    if seen and computed:
        seen.update(computed)
    checked = set()
    todo = deque(seen)
    while todo:
        target = todo.popleft()
        if target not in files:
            continue
        parts = target.lower().split("/") if target.isascii() else target.casefold().split("/")
        for start in range(len(parts)):
            alias = "/".join(parts[start:])
            if alias in checked:
                continue
            checked.add(alias)
            for includer in includers.get(alias, ()):
                if includer not in seen:
                    seen.add(includer)
                    todo.append(includer)
    return {path for path in seen if tu(path)}


def _closure(files, changed, names):
    # Index operands, not every possible suffix of every file. Only a
    # reached target needs its aliases, including all case-folded suffixes.
    includers = defaultdict(set)
    computed = set()
    for path, content in files.items():
        for name in names(content):
            if name is None:
                # Unchanged protected files can have computed includes. Any
                # changed file could be their target, including via a header.
                computed.add(path)
                continue
            for key in _operand_keys(name):
                includers[key].add(path)
    return _walk_closure(files, changed, includers, computed)


def _closure_pair(old, new, changed, names):
    """Walk old and, when readers or membership differ, update incrementally for new."""
    includers = defaultdict(set)
    computed = set()
    for path, content in old.items():
        for name in names(content):
            if name is None:
                computed.add(path)
                continue
            for key in _operand_keys(name):
                includers[key].add(path)
    result = _walk_closure(old, changed, includers, computed)
    # A changed reader is already a seed. Its own include list cannot
    # add it again. Rewalk whenever membership or any other reader differs.
    if old.keys() == new.keys() and not any(old[p] != obj and p not in changed for p, obj in new.items()):
        return result
    removed = [path for path, obj in old.items() if new.get(path) != obj]
    added = [(path, obj) for path, obj in new.items() if old.get(path) != obj]
    for path in removed:
        computed.discard(path)
        for name in names(old[path]):
            if name is not None:
                for key in _operand_keys(name):
                    bucket = includers.get(key)
                    if bucket:
                        bucket.discard(path)
    for path, obj in added:
        for name in names(obj):
            if name is None:
                computed.add(path)
                continue
            for key in _operand_keys(name):
                includers[key].add(path)
    return result | _walk_closure(new, changed, includers, computed)


def _source_path_checker():
    """Cache validated ASCII path components, matching pool_protocol.source_path."""
    part_cache = {}
    dir_cache = {}

    def valid_part(part):
        ok = part_cache.get(part)
        if ok is None:
            ok = bool(PART.fullmatch(part)) and not part.endswith(".") and not DEVICE.match(part)
            part_cache[part] = ok
        return ok

    def valid_dir(directory):
        ok = dir_cache.get(directory)
        if ok is None:
            ok = all(valid_part(part) for part in directory.split("/"))
            dir_cache[directory] = ok
        return ok

    def check(path):
        if not path.startswith(("src/", "include/")):
            return False
        slash = path.rfind("/")
        dot = path.rfind(".", slash + 2)
        if dot < 0 or path[dot:].lower() not in _SOURCE_EXTS:
            return False
        return valid_part(path[slash + 1:]) and valid_dir(path[:slash])

    return check


def _fetch_missing_sizes(git, missing, sizes):
    if not missing:
        return
    data = b"\n".join(missing) + b"\n"
    reply = git.run("cat-file", "--batch-check", "--buffer", data=data).stdout
    if not reply.endswith(b"\n") or reply.count(b"\n") != len(missing):
        raise GitFailure("Incomplete source size response.")
    for oid, line in zip(missing, reply[:-1].split(b"\n"), strict=True):
        if line == oid + b" missing":
            # Like a nonnumeric ls-tree size, defer to projection().
            continue
        prefix = oid + b" blob "
        if not line.startswith(prefix) or not line[len(prefix):].isdigit():
            raise GitFailure("Unexpected source size response.")
        sizes[oid] = line[len(prefix):]


def _tree_entries(git, rev, paths):
    # ls-tree -l opens even unchanged objects to determine their sizes. On a
    # large second tree, list every entry again but size only new object IDs.
    sizes = {oid: size for _, oid, size in paths.values() if oid} if len(paths) >= _BLOB_BATCH else {}
    flags = () if sizes else ("-l",)
    raw = git.run("ls-tree", "-r", "-t", *flags, "-z", "--full-tree", rev,
                  "--", "src", "include", ".gitattributes").stdout
    if raw and not raw.endswith(b"\0"):
        raise GitFailure("Incomplete source tree response.")
    entries = []
    missing = {}
    for entry in raw.split(b"\0")[:-1]:
        meta, name = entry.split(b"\t", 1)
        if not sizes:
            mode, kind, oid, size = meta.split()
            yield mode, kind, oid, size, name
            continue
        mode, kind, oid = meta.split()
        if kind == b"blob" and oid not in sizes:
            missing[oid] = None
        entries.append((mode, kind, oid, name))
    _fetch_missing_sizes(git, missing, sizes)
    for mode, kind, oid, name in entries:
        yield mode, kind, oid, sizes.get(oid, b"-"), name


def _plain_tree(git, rev, paths):
    """Recognize trees whose compiler projection consists of unmodified blobs.

    Defer unusual entries, collisions and any uncertain limit to projection()
    itself, including its normal diagnostics. Account for *all* archive
    members, even files that do not go to the compiler.
    """
    check_source = _source_path_checker()
    sources, folded, objects, roots = {}, set(), set(), set()
    total = 0
    # Upper bound for Git's tar framing: global header and final record,
    # then a header, a possible pax path record and block rounding per entry.
    archive_bound = 32 * 1024
    for mode, kind, oid, size, name in _tree_entries(git, rev, paths):
        if (not name or not name.isascii() or len(name) > 220
                or (name[-1] in (115, 83) and name.rpartition(b"/")[2].lower() == b".gitattributes")):
            return None
        cached = paths.get(name)
        if cached is None:
            path = name.decode("ascii")
            path = path if check_source(path) else None
            paths[name] = (path, None, None)
        else:
            path = cached[0]
        archive_bound += 2048
        if kind == b"tree":
            if path is not None:
                return None
            if name == b"src" or name == b"include":
                roots.add(name)
            paths[name + b"/"] = (None, None, None)
            continue
        if kind != b"blob" or (mode != b"100644" and mode != b"100755") or not size.isdigit():
            return None
        paths[name] = (path, oid, size)
        size = int(size)
        archive_bound += size
        if path is None:
            continue
        total += size
        key = path.lower()
        if size > MAX_FILE or total > MAX_SOURCE or len(sources) >= MAX_FILES or key in folded:
            return None
        folded.add(key)
        if key.startswith("src/") and (key.endswith(".cpp") or key.endswith(".c")):
            obj = key.replace("/", "_")
            if obj in objects:
                return None
            objects.add(obj)
        sources[path] = (oid, size)
    if len(roots) != 2 or archive_bound > MAX_SOURCE + 12 * 1024**2:
        return None
    return sources


def _plain_config(git):
    # A configured attribute tree can supply filters from outside either
    # measured tree. Let Git apply the archive rules in that case.
    if git.run("config", "--get", "attr.tree", check=False).returncode != 1:
        return False
    crlf = git.run("config", "--get", "core.autocrlf", check=False)
    return crlf.returncode in (0, 1) and (crlf.returncode == 1 or crlf.stdout.strip().lower() == b"false")


def _attrs_ok(git, paths):
    with tempfile.TemporaryDirectory() as tmp:
        attrs = git.run("check-attr", "--cached", "-z", "--stdin", "--all", check=False,
                        data=b"\0".join(paths) + b"\0", env={"GIT_INDEX_FILE": str(Path(tmp) / "index")})
    return not attrs.returncode and not attrs.stdout and not attrs.stderr


class SessionIncludes:
    """Keep one immutable base listing plus the last pair's parsed include operands."""

    def __init__(self):
        self.blobs = {}
        self._base = None

    def base_listing(self, git, rev, paths):
        # Only the local session opts in. Git.run disables object replacement.
        if type(git) is not Git or not re.fullmatch(r"[0-9a-f]{40}", rev):
            return _plain_tree(git, rev, paths)
        key = (git.path, rev)
        if self._base is not None and self._base[0] == key:
            paths.update(self._base[1])
            return self._base[2]
        sources = _plain_tree(git, rev, paths)
        if sources is not None:
            self._base = key, paths.copy(), sources
        return sources


def _plain_pair(git, base, head, *, session=None):
    """Validate both source trees and Git attributes, overlapping independent Git calls."""
    paths = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        config_fut = pool.submit(_plain_config, git)
        old = _plain_tree(git, base, paths) if session is None else session.base_listing(git, base, paths)
        if old is None:
            config_fut.result()
            return None, None
        sizes = {oid: size for _, oid, size in paths.values() if oid} if len(paths) >= _BLOB_BATCH else {}
        if not sizes:
            new = _plain_tree(git, head, paths)
            if new is None or not config_fut.result() or not _attrs_ok(git, paths):
                return None, None
            return old, new
        head_raw = git.run("ls-tree", "-r", "-t", "-z", "--full-tree", head,
                           "--", "src", "include", ".gitattributes").stdout
        if head_raw and not head_raw.endswith(b"\0"):
            raise GitFailure("Incomplete source tree response.")
        check_source = _source_path_checker()
        entries, missing = [], {}
        for entry in head_raw.split(b"\0")[:-1]:
            meta, name = entry.split(b"\t", 1)
            if (not name or not name.isascii() or len(name) > 220
                    or (name[-1] in (115, 83) and name.rpartition(b"/")[2].lower() == b".gitattributes")):
                config_fut.result()
                return None, None
            if name not in paths:
                path = name.decode("ascii")
                paths[name] = (path if check_source(path) else None, None, None)
            mode, kind, oid = meta.split()
            if kind == b"tree":
                paths[name + b"/"] = (None, None, None)
            elif kind == b"blob" and oid not in sizes:
                missing[oid] = None
            entries.append((mode, kind, oid, name))
        if not config_fut.result():
            return None, None
        attr_fut = pool.submit(_attrs_ok, git, paths)
        _fetch_missing_sizes(git, missing, sizes)
        new, folded, objects, roots = {}, set(), set(), set()
        total, archive_bound = 0, 32 * 1024
        for mode, kind, oid, name in entries:
            path = paths[name][0]
            archive_bound += 2048
            if kind == b"tree":
                if path is not None:
                    new = None
                    break
                if name == b"src" or name == b"include":
                    roots.add(name)
                continue
            size = sizes.get(oid, b"-")
            if kind != b"blob" or (mode != b"100644" and mode != b"100755") or not size.isdigit():
                new = None
                break
            sz = int(size)
            archive_bound += sz
            if path is None:
                continue
            total += sz
            key = path.lower()
            if sz > MAX_FILE or total > MAX_SOURCE or len(new) >= MAX_FILES or key in folded:
                new = None
                break
            folded.add(key)
            if key.startswith("src/") and (key.endswith(".cpp") or key.endswith(".c")):
                obj = key.replace("/", "_")
                if obj in objects:
                    new = None
                    break
                objects.add(obj)
            new[path] = (oid, sz)
        if new is not None and (len(roots) != 2 or archive_bound > MAX_SOURCE + 12 * 1024**2):
            new = None
        if not attr_fut.result() or new is None:
            return None, None
        return old, new


def _blob_workers():
    return min(6, max(2, os.cpu_count() or 2))


def _partition_blobs(blobs, workers):
    keys = list(blobs)
    if not keys:
        return []
    if len(keys) <= _BLOB_BATCH:
        return [keys]
    if _BLOB_BATCH < 64:
        return [keys[i:i + _BLOB_BATCH] for i in range(0, len(keys), _BLOB_BATCH)]
    # Keep packfile locality with contiguous slices while dynamically balancing
    # per-object lookup cost and byte volume across one wave of workers.
    overhead = 2048
    remaining_weight = sum(size + overhead for _, size in keys)
    remaining_chunks = max(workers, (len(keys) + _BLOB_BATCH - 1) // _BLOB_BATCH)
    groups, current, current_weight = [], [], 0
    for index, obj in enumerate(keys):
        remaining_items = len(keys) - index
        if current and (
            len(current) >= _BLOB_BATCH
            or (remaining_chunks > 1
                and current_weight >= remaining_weight / remaining_chunks
                and remaining_items <= (remaining_chunks - 1) * _BLOB_BATCH)
        ):
            groups.append(current)
            remaining_weight -= current_weight
            remaining_chunks -= 1
            current, current_weight = [], 0
        current.append(obj)
        current_weight += obj[1] + overhead
    if current:
        groups.append(current)
    return groups


def _fetch_blob_batch_raw(git, blobs):
    """Fetch one buffered cat-file --batch reply, validating request framing."""
    data = b"\n".join(oid for oid, _ in blobs) + b"\n"
    if data.count(b"\n") != len(blobs) or b"\0" in data:
        raise GitFailure("Unexpected source blob request.")
    return blobs, git.run("cat-file", "--batch", "--buffer", data=data).stdout


def _unpack_blob_batch(blobs, raw, *, as_bytes=False):
    """Validate one buffered response and return ordered views or byte slices."""
    view = None if as_bytes else memoryview(raw)
    offset, contents = 0, []
    for oid, size in blobs:
        header = oid + b" blob " + str(size).encode("ascii") + b"\n"
        start = offset + len(header)
        end = start + size
        if not raw.startswith(header, offset) or raw[end:end + 1] != b"\n":
            raise GitFailure("Unexpected source blob response.")
        contents.append(raw[start:end] if as_bytes else view[start:end])
        offset = end + 1
    if offset != len(raw):
        raise GitFailure("Trailing source blob response.")
    return contents


def _read_blob_batch(git, blobs):
    """Validate one buffered response. Git.run drains both pipes."""
    _, raw = _fetch_blob_batch_raw(git, blobs)
    return _unpack_blob_batch(blobs, raw, as_bytes=False)


def _read_blobs(git, blobs):
    """Yield views for the requested (object ID, size) pairs in order."""
    if not blobs:
        return
    if len(blobs) <= _BLOB_BATCH:
        yield from _read_blob_batch(git, blobs)
        return

    # Overlap Git's object inflation and pipe I/O with scanning. Each process
    # owns its entire request/reply, and map preserves the original order.
    keys = list(blobs)
    groups = (keys[i:i + _BLOB_BATCH] for i in range(0, len(keys), _BLOB_BATCH))
    with ThreadPoolExecutor(max_workers=_blob_workers()) as pool:
        for batch in pool.map(lambda group: _read_blob_batch(git, group), groups):
            yield from batch


def _iter_blob_batches(git, blobs):
    """Yield (group, contents) as parallel cat-file batches finish."""
    workers = _blob_workers()
    groups = _partition_blobs(blobs, workers)
    if not groups:
        return
    if len(groups) == 1:
        group, raw = _fetch_blob_batch_raw(git, groups[0])
        yield group, _unpack_blob_batch(group, raw, as_bytes=True)
        return
    with ThreadPoolExecutor(max_workers=min(workers, len(groups))) as pool:
        futures = [pool.submit(_fetch_blob_batch_raw, git, group) for group in groups]
        for future in as_completed(futures):
            group, raw = future.result()
            yield group, _unpack_blob_batch(group, raw, as_bytes=True)


def _blob_includes(git, blobs):
    """Read each distinct, size-checked object once across the pair."""
    names = {}
    for group, contents in _iter_blob_batches(git, blobs):
        for obj, data in zip(group, contents, strict=True):
            names[obj] = _includes(data)
    return names


def affected_revisions(git, base, head, changed, *, include_cache=None, present=None):
    """Compute scope afresh. A local session can retain parsed immutable blobs."""
    changed = set(changed)
    if isinstance(include_cache, SessionIncludes):
        old, new = _plain_pair(git, base, head, session=include_cache)
        include_cache = include_cache.blobs
    else:
        old, new = _plain_pair(git, base, head)
    if new is None:
        cache = {}
        return (affected(projection(git, base)[0], changed, include_cache=cache)
                | affected(projection(git, head)[0], changed, include_cache=cache))

    blobs = dict.fromkeys((*old.values(), *new.values()))
    if include_cache is None:
        names = _blob_includes(git, blobs)
    else:
        # Recheck mutable projection conditions and discover the head anew.
        # No archive fallback or affected set is ever cached.
        missing = {key: None for key in blobs if key not in include_cache}
        parsed = _blob_includes(git, missing) if missing else {}
        names = {key: parsed[key] if key in parsed else include_cache[key] for key in blobs}
        include_cache.clear()
        include_cache.update(names)
    result = _closure_pair(old, new, changed, names.__getitem__)
    if present is not None:
        present.update((base, path) for path in result if path in old)
        present.update((head, path) for path in result if path in new)
    return result


def refusal_rule(reason):
    if reason.startswith("Protected path:"):
        return "protected-path"
    if "conflict" in reason.lower():
        return "conflict"
    if "no measurable source changes" in reason or "no remaining source change" in reason:
        return "empty"
    for fragment, rule in (
        ("60 changed paths", "source-file-count"),
        ("1 MiB per file", "source-byte-count"),
        ("source naming rules", "source-name"),
        ("regular C/C++", "source-file-type"),
        ("UTF-8", "source-encoding"),
        ("collides", "source-case"),
        ("identity", "source-attribution"),
        ("one merge base", "conflict"),
        ("additional paths", "conflict"),
    ):
        if fragment in reason:
            return rule
    return "source-intake"


def candidate(git, event):
    base, head = (event[key] for key in ("base", "head"))
    try:
        prepared = git.prepare(base, head, event["number"], event["login"], event["uid"])
    except Refusal as rejected:
        raise Refused(refusal_rule(str(rejected))) from None
    changes = []
    missing = missing_paths(git, ((base, expected_path(c.path)) for c in prepared.changes if tu(c.path)))
    for change in prepared.changes:
        path, mode, oid = change.path, change.mode, change.oid
        if tu(path):
            if (base, expected_path(path)) in missing:
                raise Refused("new_tu")
            if mode == "000000":
                raise Refused("deletion")
        data = blob(git, prepared.commit, path) if mode != "000000" else None
        if data is not None:
            issue = compiler_source_problem(data)
            if issue:
                rule, line = issue
                raise Refused(rule, f"{path}:{line}")
        changes.append({"path": path, "mode": mode, "oid": oid,
                        "blob": encode(data) if data is not None else None})
    changed = sorted(row["path"] for row in changes)
    present = set()
    paths = affected_revisions(git, base, prepared.commit, changed, present=present)
    if not paths:
        raise Refused("no-includers")
    if len(paths) > MAX_AFFECTED:
        raise Refused("wide-cap")
    if missing_inputs(git, base, prepared.commit, paths, present=present):
        raise Refused("new_tu")
    return {"version": 1, "repo": REPO_ID, "number": event["number"], "base": base, "head": head,
            "tree": prepared.tree, **PIN, "policy": policy(),
            "changed_paths": changed, "request_paths": sorted(paths),
            "changes": changes}


def reconstruct(git, plan):
    validate_binding(plan)
    changes, total = [], 0
    for row in plan["changes"]:
        path, mode, oid = (row[k] for k in ("path", "mode", "oid"))
        if not safe_path(path) or mode not in {"000000", "100644"}:
            raise ValueError("The compiler payload contains an unsupported source path.")
        if mode == "000000":
            if oid != "0" * 40 or row["blob"] is not None:
                raise ValueError("The compiler payload contains an invalid deleted path.")
        else:
            data = decode(row["blob"], 1024**2)
            total += len(data)
            if (len(data) > 1024**2 or total > 8 * 1024**2 or compiler_source_problem(data)
                    or git.value("hash-object", "-w", "--stdin", data=data) != oid):
                raise ValueError("The compiler payload failed its source validation.")
        changes.append(Change(path, mode, oid))
    changed = sorted({change.path for change in changes})
    if len(changed) != len(changes) or not 0 < len(changed) <= 60 or changed != plan["changed_paths"]:
        raise ValueError("The compiler payload has an inconsistent path list.")
    tree = git.tree_with(plan["base"], changes)
    if tree != plan["tree"]:
        raise ValueError("The rebuilt tree differs from the admitted tree.")
    git.case_check(tree, changes)
    # This synthetic commit exists only in this job. Only its validated tree is measured.
    return git.commit(tree, plan["base"], "Apply admitted source tree\n", "bfme-boat", 1)


def policy_scopes(paths, drift_fields):
    """The translation units each drift policy governs on a pull request: all of them, or none."""
    request = list(paths)
    return {"identity_strict_tus": request if drift_fields["drift_policy"] in ("class-A", "class-C") else [],
            "trusted_attested_tus": request if drift_fields["drift_policy"] == "attested" else [],
            "class_b_tus": request if drift_fields["cleanup_class"] == "class-B" else []}


def main(work, out):
    work, out = Path(work), Path(out)
    out.mkdir(mode=0o700, exist_ok=True)
    # A missing, unknown or malformed rollout variable is a hard error at this boundary, never a default.
    rollout = drift_rollout(os.environ)
    event = read(work / "event.json", 4096)
    # The drift policy and cleanup class come only from the bound authority (github_io.py bind); never a default.
    drift_fields = check_policy(event)
    if drift_fields["drift_policy"] == "merge-group":
        raise ValueError("A pull request admission cannot carry the merge-group drift policy.")
    git = Git(work / "source.git")
    try:
        plan = candidate(git, event)
    except Refused as rejected:
        write(out / "decision.json", {key: event[key] for key in ("number", "head", "base")}
              | {"version": 1, "repo": REPO_ID, "kind": "gate", "rules": [rejected.rule]}
              | ({"location": rejected.location} if rejected.location else {}) | rollout)
        return
    is_batch_auto = bool(event.get("automatic_batch_allowed")) and trusted_batch_eligible(plan)
    is_narrow = (not is_batch_auto) and narrow(plan)
    is_wide_auto = (not is_batch_auto) and (not is_narrow) and wide_eligible(plan) and bool(event.get("automatic_wide_allowed"))
    auto_eligible = is_batch_auto or is_narrow or is_wide_auto
    automatic = event.get("automatic_author") if auto_eligible else None
    if not event["approved"] and automatic is None:
        kind = "awaiting-automatic" if auto_eligible and event.get("automatic_pending") else "awaiting-approval"
        write(out / "decision.json", {key: event[key] for key in ("number", "head", "base")}
              | {"version": 1, "repo": REPO_ID, "kind": kind} | rollout)
        return
    route = "compile" if len(plan["request_paths"]) <= 8 else "wide"
    from provider_state import for_plan, pre_resolve_witnesses
    providers = for_plan(git, plan["base"], plan["request_paths"], plan["changed_paths"])
    # Saved providers are expanded once into a bound artifact (an empty set is written too); the plan carries its
    # digest, size and count, and the rollout, before plan_hash.
    rows = pre_resolve_witnesses(git, plan["base"], providers.get("select_any"))
    plan["select_any_witnesses"] = write_witnesses(out, plan["base"], rows)
    # The rollout, drift policy, cleanup class and the translation units each policy governs, before plan_hash.
    plan.update(rollout)
    plan.update(drift_fields)
    plan.update(policy_scopes(plan["request_paths"], drift_fields))
    write(out / "plan.json", plan)
    extra_auto = {}
    if automatic is not None:
        extra_auto["automatic_author"] = automatic
        if is_batch_auto:
            extra_auto["automatic_kind"] = TRUSTED_BATCH_KIND
        elif is_wide_auto:
            extra_auto["automatic_kind"] = "wide"
    # The decision mirrors all four source-free policy fields (fork_admission.POLICY_FIELDS).
    write(out / "decision.json", {key: plan[key] for key in ("number", "head", "base", "tree")}
          | {"version": 1, "repo": REPO_ID, "kind": route, "plan": digest((out / "plan.json").read_bytes())}
          | rollout | drift_fields | extra_auto)
    out_route = route
    if automatic is not None:
        out_route = "automatic-wide" if route == "wide" else "automatic"
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write("route=" + out_route + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])

