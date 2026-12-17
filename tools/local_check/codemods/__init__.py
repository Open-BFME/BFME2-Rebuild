"""Deterministic Class A maintainer codemods (local tools; never part of a sealed bundle).

Each codemod reads the rows `tools/gates/debt_inventory.py` already reports, keeps only the rows it can rewrite
with certainty, and replaces one exact token span per site. A rewrite never changes the number of lines in a file,
never touches comments, and never reads `baseline/game.dat`; the whole-object COFF identity check
(`tools/local_check/precheck.py --cleanup`) is the only proof that a batch is byte-neutral.

Shared here: tree loading, the include closure, raw-offset mapping for lexer tokens, span application, the
batch selection and the common command line (`--repo --rev --files --batch-size --dry-run --apply --verify
--json`). Python standard library only.
"""

import argparse
from collections import Counter
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LOCAL_CHECK = HERE.parent
REPO_ROOT = LOCAL_CHECK.parents[1]
GATES = REPO_ROOT / "tools" / "gates"
for _path in (str(GATES), str(LOCAL_CHECK)):
    if _path not in sys.path:
        sys.path.insert(0, _path)
sys.dont_write_bytecode = True

import debt_inventory  # noqa: E402
from cpp import include_sites, matching  # noqa: E402

MAX_BATCH_FILES = 50
PILOT_BATCH_FILES = 1


# ---------------------------------------------------------------------------------------------------------------
# Sites and reports


@dataclass(frozen=True)
class Site:
    """One rewrite: replace TEXT[start:stop] (raw offsets in the file as stored, CRLF included) with NEW."""
    path: str
    line: int
    start: int
    stop: int
    old: str
    new: str
    detail: str = ""


@dataclass
class Plan:
    """What a codemod found over a tree: every inventory row it read, the sites it can rewrite and why it
    refused the rest."""
    codemod: str
    lexical_hits: int = 0
    sites: list = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)
    skipped_rows: list = field(default_factory=list)

    def skip(self, reason, row=None):
        self.skipped[reason] += 1
        if row is not None:
            self.skipped_rows.append({"path": row.path, "line": row.line, "detail": row.detail, "reason": reason})

    @property
    def eligible_sites(self):
        return len(self.sites)

    def files(self):
        return sorted({s.path for s in self.sites})


def select(plan, targets=None, batch_size=PILOT_BATCH_FILES):
    """The sites to apply: those in TARGETS (`path` or `path:line`) when given, then the first BATCH_SIZE files in
    path order. Returns (sites, refused reason or None)."""
    sites = list(plan.sites)
    if targets:
        wanted_paths, wanted_lines = set(), set()
        for target in targets:
            path, _, line = target.replace("\\", "/").partition(":")
            if line:
                if not line.isdigit():
                    return [], f"bad target {target!r} (use PATH or PATH:LINE)"
                wanted_lines.add((path, int(line)))
            else:
                wanted_paths.add(path)
        sites = [s for s in sites if s.path in wanted_paths or (s.path, s.line) in wanted_lines]
    if batch_size is not None:
        if batch_size < 1:
            return [], "--batch-size must be at least 1"
        if batch_size > MAX_BATCH_FILES:
            return [], f"--batch-size {batch_size} exceeds the {MAX_BATCH_FILES}-file trusted-batch limit"
        keep = set(sorted({s.path for s in sites})[:batch_size])
        sites = [s for s in sites if s.path in keep]
    if not sites:
        return [], "no eligible site in the selection: 0/0 is never a measured pass"
    return sites, None


def affected_tus(files, changed):
    """Translation units that compile a changed file: every changed `src/` source plus each source whose include
    closure reaches a changed file. (precheck.py computes the authoritative set with Boat's intake rules.)"""
    changed = set(changed)
    out = {p for p in changed if debt_inventory.kind_of(p) == "source"}
    closure = IncludeClosure(files)
    # A source can include a changed source only by naming it; a changed header needs the full scan.
    names = {posixpath.basename(p) for p in changed} if changed <= out else None
    for path, text in files.items():
        if debt_inventory.kind_of(path) != "source" or path in out:
            continue
        if names is not None and not any(n in text for n in names):
            continue
        if changed & closure.reach(path):
            out.add(path)
    return sorted(out)


def report(plan, sites, files, *, applied=0, verify=None, refused=None, mode="dry-run"):
    changed = sorted({s.path for s in sites})
    data = {
        "codemod": plan.codemod,
        "mode": mode,
        "lexical_hits": plan.lexical_hits,
        "eligible_sites": plan.eligible_sites,
        "eligible_files": len(plan.files()),
        "selected_sites": len(sites),
        "selected_files": changed,
        "applied_sites": applied,
        "skipped_reasons": dict(sorted(plan.skipped.items(), key=lambda kv: (-kv[1], kv[0]))),
        "affected_tus": affected_tus(files, changed) if changed else [],
        "sites": [asdict(s) for s in sites],
        "refused": refused,
    }
    if verify is not None:
        data["verify"] = verify
    return data


# ---------------------------------------------------------------------------------------------------------------
# Text, tokens and spans


def lex(text):
    return debt_inventory.lex(text)


class Spans:
    """Maps lexer offsets (LF-normalized logical text) of SOURCE to offsets in RAW, the file as stored. A file with
    line splices or trigraphs has no such mapping (its logical columns are not physical columns)."""

    def __init__(self, raw, source):
        self.raw = raw
        self.source = source
        self.ok = source.logical == raw.replace("\r\n", "\n")
        self.starts = [0] + [m.end() for m in re.finditer("\n", raw)] if self.ok else []

    def offset(self, logical):
        if not self.ok:
            return None
        line = self.source.line(logical)
        column = logical - (self.source.breaks[line - 2] if line >= 2 else 0)
        return self.starts[line - 1] + column

    def tokens(self, first, last):
        """Raw (start, stop) covering tokens FIRST..LAST inclusive (indices into source.tokens), or None."""
        start = self.offset(self.source.tokens[first].offset)
        stop = self.offset(self.source.tokens[last].stop)
        if start is None or stop is None:
            return None
        return start, stop


def directive_tokens(source):
    inside = set()
    for start, end in source.directives():
        inside.update(range(start, end))
    return inside


def apply_sites(text, sites):
    """TEXT with every site replaced (sites must not overlap). Raises ValueError on overlap, stale spans or any
    change in the number of lines."""
    out = text
    last = None
    for site in sorted(sites, key=lambda s: s.start, reverse=True):
        if last is not None and site.stop > last:
            raise ValueError(f"overlapping sites in {site.path}")
        if out[site.start:site.stop] != site.old:
            raise ValueError(f"stale site {site.path}:{site.line}: expected {site.old!r}")
        if "\n" in site.old or "\n" in site.new:
            raise ValueError(f"site {site.path}:{site.line} spans lines")
        out = out[:site.start] + site.new + out[site.stop:]
        last = site.start
    if out.count("\n") != text.count("\n"):
        raise ValueError("a rewrite changed the number of lines")
    return out


def rewrite(files, sites):
    """{path: new text} for every file a site touches."""
    by_path = {}
    for site in sites:
        by_path.setdefault(site.path, []).append(site)
    return {path: apply_sites(files[path], group) for path, group in sorted(by_path.items())}


# ---------------------------------------------------------------------------------------------------------------
# Include closure


class IncludeClosure:
    """Literal `#include` reachability over a {path: text} tree (lexical, conditional includes counted)."""

    def __init__(self, files):
        self.files = files
        self.present = set(files)
        self._direct = {}
        self._reach = {}

    def direct(self, path):
        """[(physical line, resolved path)] for PATH's literal includes that resolve inside the tree."""
        if path not in self._direct:
            text = self.files.get(path)
            found = []
            if text is not None:
                for line, spelling, quoted in include_sites(lex(text)):
                    target = debt_inventory.resolve_include(path, spelling, quoted, self.present)
                    if target:
                        found.append((line, target))
            self._direct[path] = found
        return self._direct[path]

    def reach(self, path, before_line=None):
        """Every file reachable from PATH (PATH excluded). With BEFORE_LINE, only through PATH's own include
        directives above that line."""
        if before_line is None and path in self._reach:
            return self._reach[path]
        seen = set()
        frontier = [t for line, t in self.direct(path) if before_line is None or line < before_line]
        while frontier:
            current = frontier.pop()
            if current in seen or current == path:
                continue
            seen.add(current)
            frontier.extend(t for _, t in self.direct(current))
        if before_line is None:
            self._reach[path] = seen
        return seen


# ---------------------------------------------------------------------------------------------------------------
# Trees, inventory and verification


def tree_files(repo, rev):
    return debt_inventory.git_tree_files(repo, rev)


def tree_inventory(repo, rev):
    """The shared inventory of REV (cached by tree OID outside the checkout)."""
    _, inv = debt_inventory.cached_inventory(repo, rev)
    return inv


def line_frozen(path, text):
    return bool(debt_inventory.line_frozen_rows(path, lex(text)))


def git(repo, *args, env=None, data=None):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env, input=data)
    if done.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout.decode("utf-8", "replace").strip()


def commit_rewrite(repo, rev, new_files, message):
    """A commit of REV with NEW_FILES replaced, built through a temporary index (the working tree is untouched)."""
    base = git(repo, "rev-parse", "--verify", rev + "^{commit}")
    with tempfile.TemporaryDirectory(prefix="bfme2-codemod-") as scratch:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index"),
               "GIT_AUTHOR_NAME": "codemod", "GIT_AUTHOR_EMAIL": "codemod@localhost",
               "GIT_COMMITTER_NAME": "codemod", "GIT_COMMITTER_EMAIL": "codemod@localhost"}
        git(repo, "read-tree", base, env=env)
        for path, text in sorted(new_files.items()):
            mode = git(repo, "ls-tree", base, "--", path).split()[0]
            blob = git(repo, "hash-object", "-w", "--stdin", data=text.encode("utf-8"))
            git(repo, "update-index", "--cacheinfo", f"{mode},{blob},{path}", env=env)
        tree = git(repo, "write-tree", env=env)
        return git(repo, "commit-tree", tree, "-p", base, "-m", message, env=env)


def verify(repo, rev, new_files, codemod, *, backend="host", run=subprocess.run):
    """Run `precheck.py --cleanup --trusted-batch-preview` on REV versus REV plus NEW_FILES. Returns the precheck
    exit code, its JSON verdict's cleanup identity and rules, and the printed report."""
    head = commit_rewrite(repo, rev, new_files, f"{codemod} preview")
    precheck = Path(repo) / "tools" / "local_check" / "precheck.py"
    with tempfile.TemporaryDirectory(prefix="bfme2-codemod-verify-") as scratch:
        out = Path(scratch) / "precheck.json"
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        done = run([sys.executable, "-B", str(precheck), "--base", rev, "--head", head, "--backend", backend,
                    "--cleanup", "--trusted-batch-preview", "--json", str(out)],
                   capture_output=True, text=True, env=env, cwd=str(repo))
        data = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
    cleanup = data.get("cleanup") or {}
    identity = cleanup.get("identity") or {}
    return {
        "head": head,
        "exit": done.returncode,
        "certified": done.returncode == 0 and identity.get("status") == "identical" and identity.get("total", 0) >= 1,
        "rules": data.get("rules", []),
        "affected": data.get("affected", []),
        "identity": identity,
        "partial_regressions": cleanup.get("partial_regressions", []),
        "output": (done.stdout or "")[-6000:] + (done.stderr or "")[-2000:],
    }


def verify_lines(result):
    identity = result.get("identity") or {}
    lines = []
    for tu, unit in sorted((identity.get("units") or {}).items()):
        state = "IDENTICAL" if unit.get("identical") else "DRIFT"
        lines.append(f"  {state:<9} {tu} (sections {unit['sections'][0]}/{unit['sections'][1]}, "
                     f"symbols {unit['symbols'][0]}/{unit['symbols'][1]})")
    lines.append(f"COFF identity: {identity.get('identical', 0)}/{identity.get('total', 0)} units identical; "
                 f"precheck exit {result['exit']}; rules {', '.join(result['rules']) or 'none'}")
    lines.append("VERIFIED" if result["certified"] else "NOT VERIFIED")
    return lines


# ---------------------------------------------------------------------------------------------------------------
# Command line


def parser(description):
    p = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", type=Path, default=REPO_ROOT, help="repository (default: this checkout)")
    p.add_argument("--rev", default="HEAD", help="revision whose tree is read (default HEAD)")
    p.add_argument("--files", nargs="+", metavar="PATH[:LINE]",
                   help="restrict to these files (or single lines); a single-TU pilot names one")
    p.add_argument("--batch-size", type=int, default=PILOT_BATCH_FILES,
                   help=f"files per run (default {PILOT_BATCH_FILES}: a pilot; trusted-batch runs use 30-{MAX_BATCH_FILES})")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="report only (the default)")
    mode.add_argument("--apply", action="store_true", help="write the rewrites into --repo's working tree")
    p.add_argument("--verify", action="store_true",
                   help="certify with precheck.py --cleanup --trusted-batch-preview (full-COFF identity)")
    p.add_argument("--backend", default="host", choices=("host", "wsl", "docker"), help="judge backend for --verify")
    p.add_argument("--pilot-verified", action="store_true",
                   help="acknowledge that a single-TU pilot of this codemod has landed (required above one file)")
    p.add_argument("--json", type=Path, help="write the report as JSON")
    p.add_argument("--list", action="store_true", help="print every selected site")
    return p


def check_worktree(repo, rev, paths, files):
    """Refuse to --apply over a working-tree file that differs from REV's blob."""
    dirty = []
    for path in paths:
        target = Path(repo) / path
        try:
            text = target.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            dirty.append(path)
            continue
        if text != files[path]:
            dirty.append(path)
    return dirty


def main(codemod_name, build_plan, argv=None, *, pilot_landed=None, out=print):
    """Shared CLI flow. BUILD_PLAN(files, inv) -> Plan. PILOT_LANDED(files) -> bool lets a codemod detect its own
    landed pilot. Exit 0 success, 1 refusal or failed verification, 2 setup problem."""
    args = parser(f"{codemod_name}: deterministic Class A codemod").parse_args(argv)
    repo = args.repo.resolve()
    try:
        rev = git(repo, "rev-parse", "--verify", args.rev + "^{commit}")
        files = tree_files(repo, rev)
        inv = tree_inventory(repo, rev)
    except (RuntimeError, subprocess.CalledProcessError, OSError) as err:
        out(f"{codemod_name}: {err}")
        return 2
    plan = build_plan(files, inv)
    sites, refused = select(plan, args.files, args.batch_size)
    if not refused and len({s.path for s in sites}) > PILOT_BATCH_FILES:
        landed = args.pilot_verified or (pilot_landed is not None and pilot_landed(files))
        if not landed:
            refused = ("a multi-file batch needs a landed single-TU pilot first "
                       "(run one file with --verify, land it, then pass --pilot-verified)")
            sites = []
    mode = "apply" if args.apply else "dry-run"
    applied, result = 0, None
    if not refused:
        new_files = rewrite(files, sites)
        if args.verify:
            result = verify(repo, rev, new_files, codemod_name, backend=args.backend)
            if args.apply and not result["certified"]:
                refused = "verification failed: nothing was applied"
        if args.apply and not refused:
            dirty = check_worktree(repo, rev, new_files, files)
            if dirty:
                refused = "working tree differs from --rev in: " + ", ".join(dirty)
            else:
                for path, text in new_files.items():
                    with open(Path(repo) / path, "w", encoding="utf-8", newline="") as handle:
                        handle.write(text)
                applied = len(sites)
    data = report(plan, sites if not refused else [], files, applied=applied, verify=result, refused=refused,
                  mode=mode)
    data["rev"] = rev
    out(f"{codemod_name} @ {rev[:12]}: lexical hits {data['lexical_hits']}, eligible sites {data['eligible_sites']} "
        f"in {data['eligible_files']} files, selected {data['selected_sites']} in {len(data['selected_files'])} "
        f"files, applied {applied} ({mode})")
    for reason, count in data["skipped_reasons"].items():
        out(f"  skipped {count:>5}  {reason}")
    out("Affected TUs: " + (", ".join(data["affected_tus"]) or "none"))
    if args.list:
        for s in data["sites"]:
            out(f"  {s['path']}:{s['line']}: {s['old']} -> {s['new']}")
    if result is not None:
        for line in verify_lines(result):
            out(line)
    if refused:
        out(f"REFUSED: {refused}")
    if args.json:
        args.json.write_text(json.dumps(data, indent=2, default=str) + "\n", encoding="utf-8")
    if refused:
        return 1
    if result is not None and not result["certified"]:
        return 1
    return 0


def normalize_qualified(text):
    return re.sub(r"\s+", "", text).lstrip(":")
