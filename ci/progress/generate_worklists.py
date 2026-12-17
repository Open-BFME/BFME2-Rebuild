#!/usr/bin/env python3
"""Write the public worklists from two dated report inputs and a source checkout.

This is the sealed copy the progress workflow runs (ci/progress/bundle.sha256): `ci/progress/worklists.py`
executes it from the trusted checkout with `--root` set to the measured checkout, never the measured checkout's
own `worklist/generate.py`. It writes exactly ten files: the eight views below plus

  names_ready.tsv  member names the retail and clean-room harvesters (ci/progress/harvesters/) agree on, one row
                   per (declaring class, offset) interval after inheritance, collision and alias filtering; the
                   full candidate, collision and no-source report goes to --names-report
  defects.tsv      Priority-0 known defects: TUs with WRONG_REFERENCE, MISNAMED or PARTIAL rows or byte-matched
                   rows not yet proven, ranked by defect bytes then defect rows (vendored and forbidden paths left
                   out)

Every function row is checked against the checkout before it is written: a row
whose function already has a body (in its owning file, in a header that file
includes, or elsewhere under src/ or include/) is left out, and the remaining
rows say what the check found in `body_check`:

  none-found          no body under src/ or include/
  unclear             the qualified name opens something the scanner could not
                      parse as a body; look before you start
  owner-file-missing  the owning file named by the report is no longer in the
                      checkout; find the current owner first

The file views list source files that still have owned functions to finish:
  files.tsv             every unfinished file, closest to finished first
  top250_high_bytes.tsv top 250 unfinished TUs by unmatched bytes descending
  bfme2_unk_top.tsv     top 250 unfinished src/unk/ TUs by unmatched bytes
                        descending, annotated with inferred primary class/prefix

The stand-in list (stand_in_types.tsv) names declarations in ordinary
headers (not Draft, not upstream libraries) whose return or parameter type is
`void *`. Many are a known type erased at a module boundary; some are
legitimate (buffers, allocators, callbacks with user data). Check the callers
before replacing one.

Draft headers are split in two: the ones some file includes (to retire by
promoting them) and the unused ones (layout leads for whoever writes that
class). An unused Draft whose class or file name already exists outside
include/Draft/ is left out: it is a dead copy, not a lead.
"""
import argparse
import bisect
from collections import Counter, defaultdict, namedtuple
import csv
import json
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import harvesters  # noqa: E402  (ci/progress/harvesters, sealed with this file)
from harvesters import debt_inventory, pe_exports  # noqa: E402

DONOR = "reference/CnC_Generals_Zero_Hour/GeneralsMD/Code"
TOP_LIMIT = 250
PLACEHOLDER_NAME = re.compile(
    r"^(?:[Rr]va[0-9A-Fa-f]{6,8}|Gen[0-9A-Fa-f]{6,8}|FUN_[0-9A-Fa-f]+|sub_[0-9A-Fa-f]+|[OG][0-9A-Fa-f]{8}|[Bb]fme[A-Za-z0-9_]*)"
)
SAFE_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
INCLUDE = re.compile(rb'(?m)^[ \t]*#[ \t]*include[ \t]*[<"]([^"\r\n>]+)[">]')
UNWRITTEN_META = re.compile(r"generated (\S+)\s+main=([0-9a-f]{7,40})")
LINK_META = re.compile(r"generated=(\S+) standalone=([0-9a-f]{7,40})")
SRC_EXT = (".h", ".hpp", ".inl", ".cpp", ".c", ".cc", ".cxx")
HDR_EXT = (".h", ".hpp", ".inl")
STRIP = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)
BRACE = re.compile(r"[{};]")
CLS = re.compile(r'.*\b(?:class|struct)\s+(?:__declspec\s*\([^)]*\)\s*)?([A-Za-z_]\w*)[^;{}()]*$', re.S)
FUNC = re.compile(
    r"((?:[A-Za-z_]\w*\s*::\s*)*)(~?[A-Za-z_]\w*)\s*\(([^;{}]*)\)\s*(?:const\s*)?(?:volatile\s*)?"
    r"(?:throw\s*\([^)]*\)\s*)?(?::[^;{}]*)?$")
Def = namedtuple("Def", "path cls line")


class Index:
    """Includes, class names and function bodies of every source file and header in the checkout."""

    def __init__(self, root, files):
        self.files = set(files)
        self.includes, self.stripped, self.classes = {}, {}, {}
        self.defs = defaultdict(list)
        for path in files:
            if not path.lower().endswith(SRC_EXT):
                continue
            text = (root / path).read_bytes().decode("latin-1")
            self.includes[path] = [m.decode("latin-1") for m in INCLUDE.findall(text.encode("latin-1"))]
            stripped, defs, classes, newlines = scan(text)
            self.stripped[path] = stripped
            self.classes[path] = classes
            for cls_q, fn, enclosing, pos in defs:
                self.defs[fn].append(Def(path, cls_q or enclosing, bisect.bisect_right(newlines, pos) + 1))

    def resolve(self, owner, target):
        target = target.replace("\\", "/")
        for candidate in (target, "include/" + target, posixpath.join(posixpath.dirname(owner), target)):
            candidate = posixpath.normpath(candidate)
            if candidate in self.files:
                return candidate
        return None

    def header_closure(self, owner):
        seen, stack = set(), [owner]
        while stack:
            current = stack.pop()
            for target in self.includes.get(current, []):
                found = self.resolve(current, target)
                if found and found.lower().endswith(HDR_EXT) and found not in seen:
                    seen.add(found)
                    stack.append(found)
        return seen

    def body_check(self, owner, cls, fn):
        """Return 'written', 'none-found', 'unclear' or 'owner-file-missing'."""
        if fn is None:
            return "unclear"
        bodies = [d for d in self.defs.get(fn, []) if d.cls == cls]
        if bodies:
            return "written"
        if owner not in self.files:
            return "owner-file-missing"
        if cls:
            opening = re.compile(r"\b" + re.escape(cls) + r"\s*::\s*" + re.escape(fn) + r"\s*\([^;]*$", re.M)
            if any(opening.search(self.stripped.get(p, "")) for p in [owner, *self.header_closure(owner)]):
                return "unclear"
        return "none-found"


def scan(text):
    """Strip comments and literals, then walk braces to find function bodies and class bodies."""
    s = STRIP.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    newlines = [m.start() for m in re.finditer("\n", text)]
    defs, classes, stack, last = [], [], [], 0
    for m in BRACE.finditer(s):
        p, c = m.start(), s[m.start()]
        if c in ";}":
            if c == "}" and stack:
                stack.pop()
            last = p + 1
            continue
        chunk, last = s[last:p], p + 1
        kind, name = "other", None
        cm = CLS.match(chunk)
        if cm and not re.search(r"\benum\b", chunk):
            kind, name = "class", cm.group(1)
            classes.append(name)
        else:
            fm = FUNC.search(chunk)
            if fm:
                quals = re.findall(r"[A-Za-z_]\w*", fm.group(1))
                enclosing = next((n for k, n in reversed(stack) if k == "class"), None)
                defs.append((quals[-1] if quals else None, fm.group(2), enclosing, p))
                kind, name = "func", fm.group(2)
        stack.append((kind, name))
    return s, defs, classes, newlines


def split_name(name):
    name = re.sub(r"<[^<>]*>", "", name).strip()
    if "::" in name:
        parts = name.split("::")
        return parts[-2].strip(), parts[-1].strip()
    return None, name


def demangle(symbol):
    """MSVC-decorated name to (class or None, function); None when the form is not handled."""
    def scopes(s):
        out = []
        for piece in s.split("@"):
            if piece == "":
                break
            out.append(piece)
        return out
    if symbol.startswith(("__imp_", "?$", "??$")):
        return None
    if symbol.startswith(("??0", "??1")):
        parts = scopes(symbol[3:])
        if not parts:
            return None
        return (parts[0], parts[0]) if symbol[2] == "0" else (parts[0], "~" + parts[0])
    if symbol.startswith("??"):
        return None
    if symbol.startswith("?"):
        parts = scopes(symbol[1:])
        if not parts:
            return None
        return (parts[1] if len(parts) > 1 else None, parts[0])
    name = symbol[1:] if symbol.startswith("_") else symbol
    return None, name.split("@")[0]


def _has_control(text):
    return any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in text)


def extract_symbol_scope(symbol):
    """Return a qualified C++ class/namespace scope from an MSVC decorated name, or None."""
    if not symbol or symbol.startswith("__imp_") or _has_control(symbol) or "@@" not in symbol:
        return None
    head = symbol.split("@@", 1)[0]
    if head.startswith("??"):
        rest = head[2:]
        if rest.startswith(("_7", "_8", "_G", "_E", "_V", "_U")):
            rest = rest[2:]
        elif rest and rest[0] in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            rest = rest[1:]
        else:
            return None
        scopes = []
        for piece in rest.split("@"):
            if piece == "":
                break
            if piece.startswith("?$"):
                piece = piece[2:]
                if not SAFE_IDENT.match(piece):
                    return None
                scopes.append(piece)
                break
            if piece.startswith(("?", "$")) or not SAFE_IDENT.match(piece):
                return None
            scopes.append(piece)
        return "::".join(reversed(scopes)) if scopes else None
    if head.startswith("?"):
        rest = head[1:]
        if rest.startswith("$"):
            return None
        scopes = []
        for piece in rest.split("@"):
            if piece == "":
                break
            scopes.append(piece)
        if len(scopes) >= 2:
            cls_chain = []
            for piece in scopes[1:]:
                if piece.startswith("?$"):
                    piece = piece[2:]
                    if not SAFE_IDENT.match(piece):
                        return None
                    cls_chain.append(piece)
                    break
                if piece.startswith(("?", "$")):
                    break
                if not SAFE_IDENT.match(piece):
                    return None
                cls_chain.append(piece)
            if cls_chain:
                return "::".join(reversed(cls_chain))
    return None


def infer_primary_class(tu_rows):
    """Infer the primary non-placeholder class/namespace or C prefix for a TU from its ledger rows."""
    candidates, cpp_scopes = Counter(), set()
    for row in tu_rows:
        weight = max(int(row.get("size") or 0), 1)
        names = [row.get("name") or ""] + list(row.get("accepted_names") or [])
        found_cls = None
        for sym in names:
            scope = extract_symbol_scope(sym)
            if scope:
                leaf = scope.split("::")[-1]
                if leaf and not PLACEHOLDER_NAME.match(leaf):
                    found_cls = scope
                    break
        if found_cls:
            candidates[found_cls] += weight
            cpp_scopes.add(found_cls)
            continue
        for sym in names:
            if sym.startswith("_") and not sym.startswith("__") and not _has_control(sym):
                bare = sym[1:].split("@")[0]
                if bare and SAFE_IDENT.match(bare) and not PLACEHOLDER_NAME.match(bare):
                    if "_" in bare:
                        prefix = bare.split("_", 1)[0]
                        if len(prefix) >= 2 and SAFE_IDENT.match(prefix) and not PLACEHOLDER_NAME.match(prefix):
                            candidates[prefix + "_*"] += weight
                            break
                    candidates[bare] += weight
                    break
    if candidates:
        return min(candidates.items(), key=lambda item: (-item[1], item[0] not in cpp_scopes, item[0]))[0]
    return "unidentified"


def snapshot(path, pattern):
    lines = path.read_text(encoding="utf-8").splitlines()
    meta = next((m for line in lines if (m := pattern.search(line))), None)
    if meta is None:
        raise ValueError(f"Input lacks measurement date and revision: {path.name}")
    rows = csv.DictReader((line for line in lines if line and not line.startswith("#")), delimiter="\t")
    return meta.groups(), list(rows)


def write(path, meta, columns, rows, note=""):
    with path.open("w", newline="", encoding="utf-8") as stream:
        stream.write(f"# measured_utc={meta[0]} revision={meta[1]}{note}\n")
        csv_writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        csv_writer.writerow(columns)
        csv_writer.writerows(rows)


def checked_line(lines, line, qualified_name, kind):
    # The report may have been generated from a different checkout of the
    # released source. Keep the file and name and re-anchor the line.
    qualified = r"\s*::\s*".join(re.escape(part) for part in qualified_name.split("::"))
    token = qualified if kind == "def" else re.escape(qualified_name.rsplit("::", 1)[-1])
    pattern = re.compile(r"(?<![\w])" + token + r"\s*\(")
    locations = [
        index for index, source in enumerate(lines, 1)
        if not source.lstrip().startswith(("//", "/*", "*")) and pattern.search(source)
    ]
    if line in locations:
        return line
    nearest = sorted(locations, key=lambda item: (abs(item-line), item))
    if nearest and (len(nearest)==1 or abs(nearest[0]-line)<abs(nearest[1]-line)):
        return nearest[0]
    return ""


def unwritten(args, index, checked):
    meta, rows = snapshot(args.unwritten, UNWRITTEN_META)
    donor_root = args.root / DONOR
    names = {}
    for file in sorted(donor_root.rglob("*")):
        if file.is_file():
            name = file.relative_to(donor_root).as_posix()
            names.setdefault(name.casefold(), []).append(name)
    public_rows, dropped = [], 0
    lines_by_file = {}
    for row in rows:
        cls, fn = split_name(row["class::method"])
        status = index.body_check(row["file"], cls, fn)
        if status == "written":
            dropped += 1
            continue
        target, kind = row["zh_file:line,kind"].rsplit(",", 1)
        file, line = target.rsplit(":", 1)
        if not line.isdecimal():
            raise ValueError(f"Invalid reference line: {target}")
        donor_paths = names.get(file.casefold(), [])
        if file in donor_paths:
            actual = file
        elif len(donor_paths) == 1:
            actual = donor_paths[0]
        else:
            raise ValueError(f"Missing or ambiguous checked-in reference path: {file}")
        if actual not in lines_by_file:
            lines_by_file[actual] = (donor_root / actual).read_bytes().decode("latin-1").splitlines()
        anchor = checked_line(lines_by_file[actual], int(line), row["class::method"], kind)
        public_rows.append((row["rva"], row["class::method"], row["file"], int(row["size"]),
                            f"{DONOR}/{actual}", anchor, row["class::method"], kind,
                            int(row["referrers"] or 0), row["writable"], status))
    write(args.output / "unwritten_with_zero_hour_counterpart.tsv", meta,
          ["rva", "function", "owner_file", "size_bytes", "zero_hour_file", "zero_hour_line",
           "zero_hour_function", "reference_kind", "link_referrers", "ready_at_snapshot", "body_check"],
          public_rows, f" body_checked_against={checked} left_out_written={dropped}")
    return {row[2] for row in public_rows}


def link_ranked(args, index, checked):
    meta, rows = snapshot(args.ranked, LINK_META)
    columns = ["referrers", "state", "rva", "file", "symbol", "first_referrer"]
    rows.sort(key=lambda row: (-int(row["referrers"]), row["rva"], row["symbol"]))
    kept, dropped, retained_waiting = [], 0, Counter()
    for row in rows:
        parsed = demangle(row["symbol"])
        status = "unclear" if parsed is None else index.body_check(row["file"], *parsed)
        if status == "written":
            dropped += 1
            continue
        retained_waiting[int(row["rva"], 16)] += int(row["referrers"] or 0)
        kept.append([row[key] for key in columns] + [status])
    write(args.output / "link_ranked.tsv", meta, columns + ["body_check"], kept,
          f" body_checked_against={checked} left_out_written={dropped}")
    return retained_waiting


def draft_headers(args, index, files, meta):
    drafts = {f for f in files if f.startswith("include/Draft/") and PurePosixPath(f).suffix.lower() in HDR_EXT}
    counts = Counter()
    for file in files:
        if not file.lower().endswith(SRC_EXT):
            continue
        used = set()
        for target in index.includes.get(file, []):
            target = target.replace("\\", "/")
            for path in (target, "include/" + target, (PurePosixPath(file).parent / target).as_posix()):
                if path in drafts:
                    used.add(path)
                    break
        counts.update(used)
    outside_stem, outside_class = defaultdict(list), defaultdict(list)
    for file in files:
        if file.lower().endswith(HDR_EXT) and not file.startswith("include/Draft/"):
            outside_stem[PurePosixPath(file).stem].append(file)
            for name in index.classes.get(file, []):
                outside_class[name].append(file)
    in_use = sorted((d for d in drafts if counts[d]), key=lambda name: (-counts[name], name))
    leads, dead = [], 0
    for draft in sorted(d for d in drafts if not counts[d]):
        classes = index.classes.get(draft, [])
        if outside_stem.get(PurePosixPath(draft).stem) or any(outside_class.get(c) for c in classes):
            dead += 1
            continue
        leads.append((draft, ",".join(sorted(set(classes))) or "none-parsed"))
    write(args.output / "draft_headers_in_use.tsv", meta, ["header", "direct_including_files"],
          ((name, counts[name]) for name in in_use))
    write(args.output / "draft_headers_unused.tsv", meta, ["header", "classes_defined"], leads,
          f" left_out_duplicates={dead}")


def per_file(args, index, files, unwritten_owners=(), donor_rel_paths=(), retained_waiting=None):
    ledger = json.loads((args.root / "config/map.json").read_text(encoding="utf-8"))
    objects = {o["object_id"]: o for o in ledger["objects"]}
    present = set(files)
    verdicts, revision = {}, "none"
    if args.verdicts:
        state = json.loads(args.verdicts.read_text(encoding="utf-8"))
        verdicts, revision = state.get("tus", {}), state.get("sha", "unknown")
    waiting = Counter()
    if args.ranked:
        for row in snapshot(args.ranked, LINK_META)[1]:
            waiting[int(row["rva"], 16)] += int(row["referrers"] or 0)
    unk_waiting = waiting if retained_waiting is None else retained_waiting
    owned, todo, todo_bytes, todo_wait, todo_wait_retained, tried = (
        Counter(), Counter(), Counter(), Counter(), Counter(), Counter(),
    )
    total_bytes, largest_unmatched, unproven_matched_bytes = Counter(), Counter(), Counter()
    unk_rows_by_tu = defaultdict(list)
    proven_by_tu = {
        tu: set(unit["proven"]) for tu, unit in verdicts.items() if "proven" in unit
    }
    for row in ledger["rows"]:
        if row.get("role") != "owned":
            continue
        tu = (objects.get(row.get("object")) or {}).get("tu")
        if tu not in present:
            continue
        rva = int(row["rva"], 16)
        rva_key = hex(rva)
        size = int(row.get("size") or 0)
        owned[tu] += 1
        total_bytes[tu] += size
        if tu.startswith("src/unk/"):
            unk_rows_by_tu[tu].append(row)
        verdict = verdicts.get(tu, {}).get("rows", {}).get(rva_key, ["MISSING"])[0]
        if verdict != "MATCH":
            todo[tu] += 1
            todo_bytes[tu] += size
            todo_wait[tu] += waiting.get(rva, 0)
            todo_wait_retained[tu] += unk_waiting.get(rva, 0)
            if size > largest_unmatched[tu]:
                largest_unmatched[tu] = size
            if verdict not in ("MISSING",):
                tried[tu] += 1  # a body exists (PARTIAL, WRONG_REFERENCE, MISNAMED) and still does not match
        elif tu in proven_by_tu and rva_key not in proven_by_tu[tu]:
            unproven_matched_bytes[tu] += size
    real = defaultdict(bool)
    draft = defaultdict(bool)
    for file in files:
        if not file.lower().endswith(HDR_EXT):
            continue
        names = {PurePosixPath(file).stem.lower(), *(c.lower() for c in index.classes.get(file, []))}
        for name in names:
            if file.startswith("include/Draft/"):
                draft[name] = True
            else:
                real[name] = True
    own_classes = defaultdict(set)
    for defs in index.defs.values():
        for d in defs:
            if d.cls:
                own_classes[d.path].add(d.cls.lower())
    rows = []
    for tu, count in todo.items():
        stem = PurePosixPath(tu).stem.lower()
        names = {stem, *own_classes.get(tu, ())}
        if tu.startswith("src/unk/"):
            header = "address-named"
        else:
            header = ("real" if any(real[n] for n in names) else "draft" if any(draft[n] for n in names)
                      else "none")
        rows.append((tu, owned[tu], count, todo_bytes[tu], todo_wait[tu], header, tried[tu]))
    # Files whose remaining functions were all written and still do not match are hard, not nearly done:
    # they follow the files that still have unwritten functions in the same group.
    rows.sort(key=lambda r: (r[5] == "address-named", r[6] == r[2], r[2], -r[4], r[3], r[0]))
    finished = sum(1 for tu in owned if not todo[tu])
    try:
        date = subprocess.check_output(["git", "-C", str(args.root), "show", "-s", "--format=%cI", revision],
                                       stderr=subprocess.DEVNULL).decode().strip()
        date = datetime.fromisoformat(date).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    except (subprocess.CalledProcessError, ValueError):
        date = "unknown"
    meta = (date, revision[:10])
    write(args.output / "files.tsv", meta,
          ["file", "owned_functions", "not_yet_matched", "bytes_not_yet_matched", "link_referrers_waiting",
           "class_header", "tried_not_matching"], rows, f" finished_files={finished}")

    zh_owners = set(unwritten_owners)
    donor_set = set(donor_rel_paths)

    def has_zh(tu):
        if tu in zh_owners:
            return True
        if tu.startswith("src/Code/"):
            return tu[len("src/Code/"):].lower() in donor_set
        return False

    def matched_pct(tu):
        tot = total_bytes[tu]
        if tot <= 0:
            return "0.0"
        return f"{100.0 * (tot - todo_bytes[tu]) / tot:.1f}"

    def proven_gap(tu):
        return todo_bytes[tu] + unproven_matched_bytes[tu]

    # Top 250 unmatched TUs strictly ranked by unmatched bytes descending
    # (tie-breakers: proven gap descending, named before unk, path ascending).
    ranked_all = sorted(
        todo.keys(),
        key=lambda tu: (-todo_bytes[tu], -proven_gap(tu), tu.startswith("src/unk/"), tu),
    )
    top_all = ranked_all[:TOP_LIMIT]
    top_all_rows = [
        (
            rank,
            tu,
            todo_bytes[tu],
            total_bytes[tu],
            matched_pct(tu),
            todo[tu] - tried[tu],
            largest_unmatched[tu],
            "yes" if has_zh(tu) else "no",
            "unk" if tu.startswith("src/unk/") else "named",
        )
        for rank, tu in enumerate(top_all, 1)
    ]
    write(
        args.output / "top250_high_bytes.tsv",
        meta,
        ["rank", "tu", "unmatched_bytes", "total_bytes", "matched_pct",
         "unwritten_funcs", "largest_func_bytes", "has_zh_counterpart", "category"],
        top_all_rows,
        f" total_unmatched_tus={len(ranked_all)}"
        f" top_unmatched_bytes={sum(todo_bytes[tu] for tu in top_all)}"
        f" total_unmatched_bytes={sum(todo_bytes.values())}",
    )

    # Top 250 BFME2-only src/unk/ TUs strictly ranked by unmatched bytes descending,
    # annotated with inferred primary class/namespace/prefix from config/map.json.
    ranked_unk = [tu for tu in ranked_all if tu.startswith("src/unk/")]
    top_unk = ranked_unk[:TOP_LIMIT]
    top_unk_rows = [
        (
            rank,
            tu,
            infer_primary_class(unk_rows_by_tu[tu]),
            todo_bytes[tu],
            total_bytes[tu],
            matched_pct(tu),
            todo[tu] - tried[tu],
            largest_unmatched[tu],
            todo_wait_retained[tu],
            "yes" if has_zh(tu) else "no",
        )
        for rank, tu in enumerate(top_unk, 1)
    ]
    write(
        args.output / "bfme2_unk_top.tsv",
        meta,
        ["rank", "tu", "inferred_class", "unmatched_bytes", "total_bytes", "matched_pct",
         "unwritten_funcs", "largest_func_bytes", "link_referrers_waiting", "has_zh_counterpart"],
        top_unk_rows,
        f" total_unk_unmatched_tus={len(ranked_unk)}"
        f" top_unk_unmatched_bytes={sum(todo_bytes[tu] for tu in top_unk)}"
        f" total_unk_unmatched_bytes={sum(todo_bytes[tu] for tu in ranked_unk)}",
    )


DEFECT_STATES = ("WRONG_REFERENCE", "MISNAMED", "PARTIAL")
DEFECT_COLUMNS = ["rank", "tu", "defect_bytes", "defect_rows", "wrong_reference", "misnamed", "partial",
                  "unproven_match", "unproven_match_bytes", "partial_min_pct", "forcer_holds", "category"]
NAMES_COLUMNS = list(harvesters.COLUMNS)


def owned_rows(root, files):
    """[(tu, rva, size, decorated name)] of every owned ledger row whose source file is in the checkout."""
    ledger = json.loads((root / "config/map.json").read_text(encoding="utf-8"))
    objects = {o["object_id"]: o.get("tu") for o in ledger["objects"]}
    present = set(files)
    out = []
    for row in ledger["rows"]:
        tu = objects.get(row.get("object"))
        if row.get("role") == "owned" and tu in present and re.fullmatch(r"0x[0-9A-Fa-f]{1,8}", row.get("rva", "")):
            out.append((tu, int(row["rva"], 16), int(row.get("size") or 0), row.get("name") or ""))
    return out


def load_verdicts(path):
    if not path:
        return {}, "none"
    state = json.loads(Path(path).read_text(encoding="utf-8"))
    return state.get("tus", {}), state.get("sha", "unknown")


def forcer_holds(path, revision):
    """({tu: held forcer candidates}, label) from emission-forcers.json when it describes REVISION."""
    if not path or not Path(path).is_file():
        return None, "unavailable"
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError:
        return None, "unavailable"
    rev = doc.get("revision") if isinstance(doc, dict) else None
    if not isinstance(rev, str) or not re.fullmatch(r"[0-9a-f]{40}", rev):
        return None, "unavailable"
    if rev != revision:
        return None, f"historical({rev[:12]})"
    holds = Counter()
    for row in doc.get("candidates") or []:
        if isinstance(row, dict) and row.get("classification") == "LOAD_BEARING_HOLD" and isinstance(row.get("tu"), str):
            holds[row["tu"]] += 1
    return holds, "bound"


def defects(args, rows, verdicts, meta):
    """defects.tsv: Priority-0 TUs ranked by defect bytes, then defect rows."""
    policy = debt_inventory.Policy.from_config()
    holds, label = forcer_holds(args.forcers, meta[1])
    per = defaultdict(lambda: {"bytes": 0, "rows": 0, "WRONG_REFERENCE": 0, "MISNAMED": 0, "PARTIAL": 0,
                               "unproven": 0, "unproven_bytes": 0, "min_pct": None})
    legacy = 0
    for tu, rva, size, _name in rows:
        if not tu.startswith("src/") or policy.vendored_path(tu) or policy.forbidden_path(tu):
            continue
        unit = verdicts.get(tu, {})
        verdict = unit.get("rows", {}).get(hex(rva), ["MISSING"])
        state = verdict[0]
        item = per[tu]
        if state in DEFECT_STATES:
            item[state] += 1
            item["rows"] += 1
            item["bytes"] += size
            if state == "PARTIAL" and len(verdict) > 1 and isinstance(verdict[1], (int, float)):
                item["min_pct"] = verdict[1] if item["min_pct"] is None else min(item["min_pct"], verdict[1])
        elif state == "MATCH":
            if "proven" not in unit:
                legacy += 1
            elif hex(rva) not in unit["proven"]:
                item["unproven"] += 1
                item["unproven_bytes"] += size
                item["rows"] += 1
                item["bytes"] += size
    ranked = sorted((tu for tu, item in per.items() if item["rows"]),
                    key=lambda tu: (-per[tu]["bytes"], -per[tu]["rows"], tu))
    out = []
    for rank, tu in enumerate(ranked, 1):
        item = per[tu]
        out.append((rank, tu, item["bytes"], item["rows"], item["WRONG_REFERENCE"], item["MISNAMED"],
                    item["PARTIAL"], item["unproven"], item["unproven_bytes"],
                    "" if item["min_pct"] is None else f"{item['min_pct']:.1f}",
                    holds.get(tu, 0) if holds is not None else "",
                    "unk" if tu.startswith("src/unk/") else "named"))
    totals = Counter()
    for tu in ranked:
        for key in DEFECT_STATES + ("unproven",):
            totals[key] += per[tu][key]
    write(args.output / "defects.tsv", meta, DEFECT_COLUMNS, out,
          f" defect_tus={len(ranked)} defect_bytes={sum(per[tu]['bytes'] for tu in ranked)}"
          f" wrong_reference={totals['WRONG_REFERENCE']} misnamed={totals['MISNAMED']} partial={totals['PARTIAL']}"
          f" unproven_match={totals['unproven']} unproven_unmeasured={legacy} forcers={label}")


def names_ready(args, rows, verdicts, meta):
    """names_ready.tsv and the full harvester report (--names-report)."""
    baseline = args.baseline or (args.root / "baseline/game.dat")
    image = pe_exports.Image.open(baseline) if Path(baseline).is_file() else None
    matched = [(tu, name) for tu, rva, _size, name in rows
               if verdicts.get(tu, {}).get("rows", {}).get(hex(rva), ["MISSING"])[0] == "MATCH"]
    files = debt_inventory.git_tree_files(args.root, args.revision)
    ready, report = harvesters.harvest(files, args.root, image, matched)
    write(args.output / "names_ready.tsv", meta, NAMES_COLUMNS, ready,
          f" ready={len(ready)} candidates={report['candidates']} already_applied={len(report['already_applied'])}"
          f" conflicts={len(report['conflicts'])} unknown_no_source={report['unknown_no_source']['members']}"
          f" baseline={'pinned' if image is not None else 'absent'}")
    if args.names_report:
        Path(args.names_report).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")


SKIP = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|^[ \t]*#[^\n]*(?:\\\n[^\n]*)*', re.M)
DECL = re.compile(r'(?<![\w.])(?P<type>[A-Za-z_~][\w:\s*&<>,]*?)\s*(?<=[\s*&])(?P<name>[A-Za-z_~]\w*)\s*\((?P<params>[^;{}]*?)\)\s*(?:const\s*)?(?:=\s*0\s*)?(?=[;{])')
VOIDP = re.compile(r'\bvoid\s*(?:(?:const|volatile)\s*)?\*')
NOT_A_STAND_IN = re.compile(r'alloc|free|copy|mem|buffer|data|raw|lock|operator|new|delete|read|write|callback|user|param|handle|ptr|pointer|address', re.I)
BLOCKED = {'if', 'else', 'for', 'while', 'return', 'switch', 'case', 'catch', 'sizeof', 'typedef', 'using', 'delete', 'new',
           'void', 'int', 'char', 'short', 'long', 'float', 'double', 'bool', 'signed', 'unsigned', 'const',
           'volatile', 'Bool', 'Int', 'UnsignedInt', 'Real'}
# A type word as the name is a function-pointer variable such as 'extern void (__cdecl *name)(...)'.
INI_FIELD_PARSE = re.compile(r'^\s*INI\s*\*\s*\w*\s*,\s*void\s*\*\s*\w*\s*,\s*void\s*\*\s*\w*\s*,\s*const\s+void\s*\*\s*\w*\s*$')


def stand_ins(args, files, meta):
    rows = []
    for file in files:
        if not file.startswith("include/") or file.startswith(("include/Draft/", "include/upstream/")):
            continue
        if not file.lower().endswith(HDR_EXT):
            continue
        raw = (args.root / file).read_bytes().decode("latin-1")
        text = SKIP.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), raw)
        for m in DECL.finditer(text):
            name = m.group("name")
            if name in BLOCKED or NOT_A_STAND_IN.search(name):
                continue
            if INI_FIELD_PARSE.match(m.group("params")):
                continue  # the engine's fixed INI field-parser signature: instance and store are generic by design
            where = [w for w, part in (("return", m.group("type")), ("parameter", m.group("params"))) if VOIDP.search(part)]
            if not where:
                continue
            rows.append((file, text.count("\n", 0, m.start("name")) + 1, name, "+".join(where)))
    rows.sort()
    write(args.output / "stand_in_types.tsv", meta, ["header", "line", "function", "void_pointer_in"], rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="checked-out source and reference tree")
    parser.add_argument("--revision", default="HEAD", help="source revision checked out under --root")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--unwritten", type=Path, help="dated correspondence report, including the header row")
    parser.add_argument("--ranked", type=Path, help="dated standalone link report")
    parser.add_argument("--verdicts", type=Path, help="dated checker state (per-file row verdicts)")
    parser.add_argument("--forcers", type=Path, help="emission-forcers.json of the nightly (optional)")
    parser.add_argument("--baseline", type=Path, help="retail image (default ROOT/baseline/game.dat when present)")
    parser.add_argument("--names-report", type=Path, help="write the full harvester report (JSON) here")
    args = parser.parse_args()
    args.output = args.output or args.root / "worklist"
    args.output.mkdir(parents=True, exist_ok=True)
    for path in ("src", "include"):
        subprocess.run(["git", "-C", str(args.root), "diff", "--quiet", args.revision, "--", path], check=True)
    git = ["git", "-C", str(args.root)]
    date, revision = subprocess.check_output([*git, "show", "-s", "--format=%cI %H", args.revision]).decode().split()
    date = datetime.fromisoformat(date).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    files = subprocess.check_output([*git, "ls-tree", "-r", "-z", "--name-only", args.revision, "--", "src", "include"]
                                    ).decode("utf-8", "surrogateescape").strip("\0").split("\0")
    donor_raw = subprocess.check_output(
        [*git, "ls-tree", "-r", "-z", "--name-only", args.revision, "--", DONOR]
    ).decode("utf-8", "surrogateescape").strip("\0")
    donor_prefix = DONOR + "/"
    donor_rel_paths = {
        p[len(donor_prefix):].lower()
        for p in donor_raw.split("\0")
        if p.startswith(donor_prefix)
    } if donor_raw else set()
    index = Index(args.root, files)
    checked = revision[:10]
    old = args.output / "draft_headers.tsv"
    if old.exists():
        old.unlink()
    draft_headers(args, index, files, (date, revision))
    stand_ins(args, files, (date, revision))
    unwritten_owners = set()
    if args.unwritten:
        unwritten_owners = unwritten(args, index, checked)
    retained_waiting = None
    if args.ranked:
        retained_waiting = link_ranked(args, index, checked)
    if args.verdicts:
        per_file(args, index, files, unwritten_owners, donor_rel_paths, retained_waiting)
    rows = owned_rows(args.root, files)
    verdicts, _ = load_verdicts(args.verdicts)
    defects(args, rows, verdicts, (date, revision))
    names_ready(args, rows, verdicts, (date, revision))

if __name__ == "__main__":
    main()
