#!/usr/bin/env python3
r"""Diagnose one RVA with the local TU judge.

    tu=src/Code/GameEngine/Source/Common/System/UnicodeString.cpp
    python3 -B tools/local_check/focus.py --rev HEAD --tu "$tu" --rva 0x000057D0
    python3 -B tools/local_check/focus.py --tu "$tu" --rva 0x000057D0 --dirty --json
    python3 -B tools/local_check/focus.py --tu "$tu" --rva 0x000057D0 --dirty \
        --dirty-path include/Example.h --dirty-path "$tu" --json
    python3 -B tools/local_check/focus.py --serve --rev "$(git rev-parse HEAD)"

On Linux or inside WSL with Wine, --serve pins a full commit and keeps one
private judge, export and Wine prefix for the whole session. Send one JSON
object per line on stdin (16 KiB max), e.g.
{"tu":"src/...cpp","rva":"0x000057D0","dirty":true}. For two to four distinct
annotated owned rows in one TU, replace "rva" with
"rvas":["0x000057D0","0x000057F1"]. The reply lists "targets" in request
order and reports unit diagnostics once. Optional "revision" must equal the
pin. Only "dirty":true reads worktree inputs and requires HEAD at the pin.
Optional "obj_dir" names an existing, empty, absolute scratch directory
outside Git for the object, compiler receipt and include capture; on export,
object_path names the .obj. Each flushed reply has its own exit_code.
Diagnostics include source_sha256 for the actual input. The server rejudges
each request in private scratch, creates no Git objects and reports no credit
or proof. EOF releases the session's host run slot. With --idle-seconds N, a
wait of N seconds for a complete line ends the session with exit 124. The
limit never counts compilation time.

Add "compare_baseline":true to a --serve request to compare the whole judged
unit, every owned and emitted row and its unit health, against a clean
compile of the pinned TU. The session keeps one sealed baseline per TU in
memory (LRU-bounded) and reuses it only while the pin, pinned source digest,
checker, compiler contract and the pinned ci/managed-check reducer are
unchanged. The "baseline_comparison" block is provisional: it flags
regressions in rows you did not request, refuses incomplete judge data with
exit 2, never persists dirty evidence and grants no credit or proof.

Uses the configured precheck toolchain and the judge in this checkout. Exit 0
means a diagnostic (including PARTIAL or MISSING), 1 a compile failure, 2 an
input, setup or judge error. In JSON, status is the judge row. An outcome of
partial_diagnostic means optional details are missing, listed in issues. No
exit code grants approval. Plain --dirty takes just the selected worktree
source, ignoring the index and all other edits. Only the plain one-shot form
writes unreferenced Git objects. To replace that selection with an exact
allowlist, repeat --dirty-path or send a single JSONL request like this
header-only check

    {"tu":"src/...cpp","rva":"0x000057D0","dirty":true,"dirty_paths":["include/Example.h"]}

Include the TU in dirty_paths to use its worktree bytes as well. List up to
eight tracked, non-vendored include/ headers (.h/.hh/.hpp/.inl) and
optionally the selected TU. Use regular unstaged UTF-8 files, at most 1 MiB
each and 8 MiB total. At least one listed file must differ from HEAD, and the
entire index must match HEAD.

This opt-in mode uses private Linux/WSL Wine scratch with no object export.
It reports changed_paths in scratch, per-file hashes, ignored_dirty_paths
(Git status, including non-ignored untracked files), and dirty_id. A changed
header need not be included by the TU. To require the same inputs, pass
--expect-dirty-id or "expect_dirty_id". Each request scans Git status and
reads the allowlist before and after a fresh compile. Use --serve to pay
Python, archive, toolchain and Wine startup costs just once per session.
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile

if __name__ == "__main__":
    sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import precheck
from precheck import backends
sys.path.insert(1, str(precheck.REPO_ROOT))
from tools.gates.git_objects import Git, ObjectError

SCOPE = "Single-TU diagnostic only. Full paired verification is still required."
DIRTY_SCOPE = ("Dirty single-TU diagnostic only. Only this source file overlays HEAD. "
               "All other edits and the index are ignored. No proof, credit or admission. "
               "Commit the changes before paired verification.")
OVERLAY_SCOPE = ("Dirty single-TU diagnostic only. Only explicitly listed paths overlay HEAD. "
                 "No proof, credit or admission. Commit the changes before paired verification.")
PROVISIONAL_BASELINE_SCOPE = (
    "Provisional single-TU baseline comparison against the pinned clean revision. "
    "Dirty or resident diagnostics grant no proof, credit, or admission. "
    "Commit changes and run paired precheck.py and hosted Boat before relying on results."
)
MAX_HEADERS = 8
MAX_BASELINE_ISSUES = 32
MAX_BASELINE_ROWS = 64
BASELINE_RVA = re.compile(r"0[xX][0-9A-Fa-f]{1,8}")
REGRESSIVE_CHANGES = frozenset({"removed", "lost_match", "lost_proof", "regression"})
MAX_FILE_BYTES = 1 << 20
MAX_OVERLAY_BYTES = 8 << 20
MAX_RETAIL_BYTES = 64 << 20
OBJECT_ID = re.compile(r"[a-f0-9]{40}(?:[a-f0-9]{24})?")
# baseline/README.md and config/symbols.json record the same retail digest.
RETAIL_SHA256 = "f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640"


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _invalid_number(token):
    raise ValueError(f"invalid JSON number {token!r}")


def document(data):
    """Strict JSON object: UTF-8, unique keys and no NaN or infinity."""
    value = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_keys, parse_constant=_invalid_number)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


def check_tu(tu):
    if not (isinstance(tu, str)
            and re.fullmatch(r"src/(?:[A-Za-z0-9_+.-]+/)*[A-Za-z0-9_+.-]+\.(?i:c|cpp)", tu)
            and all(part and not part.endswith(".") and part.lower() != ".git"
                    and not re.fullmatch(r"(?i:con|aux|nul|prn|com[1-9]|lpt[1-9])", part.split(".")[0])
                    for part in tu.split("/"))):
        raise ValueError(f"unsafe TU path {tu!r}")


def retail_blob(repo, revision):
    """The pinned baseline/game.dat Git blob, never a worktree file, with the recorded digest."""
    with Git(repo) as git:
        tree = git.tree_oid(revision)
        oid = git.ledger_oid(tree, "baseline/game.dat")
        _, data = git.read_blob(oid, MAX_RETAIL_BYTES)
    if data is None:
        raise ValueError("oversized baseline/game.dat")
    if hashlib.sha256(data).hexdigest() != RETAIL_SHA256:
        raise ValueError("baseline/game.dat SHA-256 mismatch")
    return data


def worktree_retail(repo):
    """precheck's judge runner reads this worktree file. Check the very bytes it compares against."""
    data = (repo / "baseline" / "game.dat").read_bytes()
    if hashlib.sha256(data).hexdigest() != RETAIL_SHA256:
        raise ValueError("baseline/game.dat SHA-256 mismatch")
    return data


def validate_overlay(dirty, paths, expected, tu=None):
    """Validate request syntax before resolving any worktree paths."""
    if dirty is not True or not isinstance(paths, list) or not 1 <= len(paths) <= MAX_HEADERS + 1:
        raise ValueError("dirty_paths requires --dirty and a nonempty list of up to eight headers and one TU")
    if expected is not None and (not isinstance(expected, str) or not re.fullmatch("[0-9a-f]{64}", expected)):
        raise ValueError("expect_dirty_id must be a lowercase SHA-256 digest")
    names = set()
    sources = 0
    for name in paths:
        if (not isinstance(name, str) or len(name) > 220
                or any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{0,95}", part)
                       or part.endswith(".") or re.match(r"(?i)(con|aux|nul|prn|com[0-9]|lpt[0-9])(?:\.|$)", part)
                       for part in name.split("/"))):
            raise ValueError(f"unsafe dirty path: {name!r}")
        if name.casefold() in names:
            raise ValueError(f"duplicate dirty path: {name}")
        names.add(name.casefold())
        if name.startswith("src/"):
            check_tu(name)
            sources += 1
            if sources > 1 or (tu is not None and name != tu) or name.casefold().startswith("src/code/tools/"):
                raise ValueError("only the selected game TU may appear in dirty_paths")
        elif (not name.startswith("include/") or name.casefold().startswith("include/upstream/")
              or Path(name).suffix.lower() not in (".h", ".hh", ".hpp", ".inl")):
            raise ValueError(f"unsupported dirty header: {name}")
    if len(paths) - sources > MAX_HEADERS:
        raise ValueError("at most eight dirty headers are allowed")


def lookup(tu, address):
    if not isinstance(address, str) or not re.fullmatch(r"0[xX][0-9a-fA-F]{1,8}", address):
        raise ValueError("supply a hexadecimal RVA such as 0x00123456")
    if tu is None:
        raise ValueError("supply the owning translation unit (--tu or \"tu\")")
    check_tu(tu)
    return tu, int(address, 16)


def check_target(sha, tu, rva, source, rules, read_side):
    annotations = rules["ANNOT"].findall(source)
    if rva not in {int(value, 16) for value in annotations}:
        side = read_side(f"expected/{tu[4:]}.json")
        if not side or not any(int(row["rva"], 16) == rva for row in json.loads(side)["rows"]):
            raise ValueError(f"0x{rva:08X} is neither annotated nor expected in {tu} at {sha}")
    return annotations


def target(repo, rev, tu, address, rules):
    if not rev:
        raise ValueError("supply a revision")
    sha = precheck.git(repo, "rev-parse", "--verify", "--end-of-options", rev + "^{commit}")
    tu, rva = lookup(tu, address)

    def read_side(path):
        return precheck.git(repo, "cat-file", "blob", f"{sha}:{path}", check=False)

    source = precheck.git(repo, "cat-file", "blob", f"{sha}:{tu}")
    return sha, tu, rva, check_target(sha, tu, rva, source, rules, read_side)


def store_object(git, data, *args):
    result = subprocess.run([*git.command, *args], env=git.env, input=data, capture_output=True, check=True)
    return result.stdout.strip().decode("ascii")


def check_dirty(git, sha, tu):
    check_tu(tu)
    if tu.casefold().startswith("src/code/tools/"):
        raise ValueError("exporter sources cannot be used with --dirty")
    if git.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip() != sha:
        raise ValueError("--dirty requires --rev to resolve to the current HEAD")


def worktree_bytes(repo, tu, *, limit=None):
    """Read one already checked, tracked file afresh, without following worktree links."""
    path = repo
    for part in tu.split("/"):
        path = path / part
        info = path.lstat()
        regular = stat.S_ISREG if path == repo / tu else stat.S_ISDIR
        reparse = (hasattr(info, "st_file_attributes")
                   and info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        if not regular(info.st_mode) or reparse:
            raise ValueError(f"--dirty requires a regular tracked source without links: {tu}")
    if limit is not None and (info.st_size > limit or info.st_mode & 0o111):
        raise ValueError(f"oversize or executable dirty input: {tu}")
    with ExitStack() as stack:
        if os.name == "posix":
            # Pin each parent while opening the next. A link swapped into
            # an ancestor after lstat must not redirect the read.
            parent = None
            for directory in (repo, *tu.split("/")[:-1]):
                parent = os.open(directory, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY, dir_fd=parent)
                stack.callback(os.close, parent)
            descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
            stream = stack.enter_context(os.fdopen(descriptor, "rb"))
        else:
            stream = stack.enter_context(path.open("rb"))
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError(f"{tu} changed while taking the snapshot")
        data = stream.read() if limit is None else stream.read(limit + 1)
    after = path.lstat()
    if (not os.path.samestat(info, after) or info.st_mtime_ns != after.st_mtime_ns
            or info.st_ctime_ns != after.st_ctime_ns
            or info.st_size != len(data) or after.st_size != len(data)):
        raise ValueError(f"{tu} changed while taking the snapshot")
    if b"\0" in data:
        raise ValueError(f"--dirty requires UTF-8 text without NUL bytes: {tu}")
    return data


def dirty_bytes(repo, tu, annotations, rules, *, limit=None):
    data = worktree_bytes(repo, tu, limit=limit)
    if rules["ANNOT"].findall(data.decode("utf-8-sig")) != annotations:
        raise ValueError(f"--dirty requires UTF-8 source with unchanged FUNCTION annotations: {tu}")
    return data


def dirty_tree(repo, sha, tu, annotations, rules):
    """Replace one regular blob and its ancestor trees. Never read or write an index or create a ref."""
    with Git(repo) as git:
        check_dirty(git, sha, tu)
        # ls-tree -z and mktree -z round-trip even unrelated, non-UTF-8 names.
        parents = []
        tree, path = sha, repo
        for part in tu.split("/"):
            path = path / part
            entries = git.run("ls-tree", "-z", tree).split(b"\0")
            name = part.encode("ascii")
            index = next((i for i, entry in enumerate(entries) if entry.partition(b"\t")[2] == name), None)
            if index is None:
                raise ValueError(f"{tu} is not tracked at {sha}")
            mode, kind, oid = entries[index].split(b"\t", 1)[0].split()
            leaf = path == repo / tu
            tracked = (b"100644", b"blob") if leaf else (b"040000", b"tree")
            if (mode, kind) != tracked:
                raise ValueError(f"--dirty requires a regular tracked source without links: {tu}")
            parents.append((entries, index, mode, kind, name))
            tree = oid.decode("ascii")

        data = dirty_bytes(repo, tu, annotations, rules)
        oid = store_object(git, data, "hash-object", "-w", "--no-filters", "--stdin")
        for entries, index, mode, kind, name in reversed(parents):
            entries[index] = b" ".join((mode, kind, oid.encode("ascii"))) + b"\t" + name
            oid = store_object(git, b"\0".join(entries), "mktree", "-z")
        return oid


class DiagnosticRunner(precheck.JudgeRunner):
    """precheck's judge runner. A synthetic worktree snapshot never reads or writes the result cache."""

    no_cache = False

    def command(self, revision, tus, objects=None):
        argv, env = super().command(revision, tus, objects)
        if self.no_cache:
            # Every backend's argv ends with judge.py arguments, which may come in any order.
            argv = [*argv, "--no-cache"]
        return argv, env


def judge_runner(repo, *, dirty=False):
    config = precheck.load_toolchain(None, auto_setup=False)
    backend = backends.default_backend(compile_only=False)
    if backend == "host" and not precheck._has_local_demangler(config, repo) and shutil.which("docker"):
        backend = "docker"
    if backend == "docker":
        image = backends.DEFAULT_IMAGE
        if subprocess.run(["docker", "image", "inspect", image], capture_output=True).returncode:
            raise precheck.SetupError(f"build the local judge image {image} first (see tools/README.md)")
    runner = DiagnosticRunner(backend, config, repo)
    runner.no_cache = dirty
    return runner


def select_row(document, sha, tu, rva):
    summary, results = document["summary"], document["results"]
    if summary["sha"] != sha or summary["tus"] != 1 or len(results) != 1:
        raise ValueError("judge returned the wrong revision or unit scope")
    return results[0], unit_row(results[0], tu, rva)


def unit_row(unit, tu, rva):
    if unit["tu"] != tu:
        raise ValueError("judge returned the wrong translation unit")
    rows = [row for group in ("rows", "expected") for row in unit[group] if int(row["rva"], 16) == rva]
    if len(rows) != 1:
        raise ValueError(f"expected one judge row for 0x{rva:08X}, got {len(rows)}")
    return rows[0]


def compare_body(body, relocations, retail, rules):
    """Same trailing INT3 allowance and four-byte relocation masks as pilot_judge_tu."""
    size = len(retail)
    if len(body) > size and len(body.rstrip(b"\xcc")) <= size:
        body = body[:size]
    compiled = rules["masked"](body, relocations, len(body))
    expected = rules["mask_like"](retail, compiled, relocations, size)
    first = next((i for i, (a, b) in enumerate(zip(expected, compiled)) if a != b), None)
    difference = None
    if first is not None:
        difference = {"kind": "byte", "offset": first}
    elif len(body) != size:
        difference = {"kind": "length", "offset": min(size, len(body))}
    return {"compiled_size": len(body), "first_difference": difference,
            "relocations": [{"offset": off, "type": kind, "symbol": name}
                            for off, kind, name in relocations if kind]}


def decoders():
    """Yield optional 32-bit x86 decoders with the same interface as disasm_lite."""
    try:
        from iced_x86 import Decoder
    except (ImportError, OSError):
        pass
    else:
        def iced(data, va):
            for ins in Decoder(32, data, ip=va):
                if ins.is_invalid:
                    break
                mnemonic, _, operands = str(ins).partition(" ")
                yield ins.ip, ins.len, mnemonic, operands
        yield "iced_x86", iced

    try:
        from capstone import Cs, CsError, CS_ARCH_X86, CS_MODE_32
    except (ImportError, OSError):
        return

    def capstone(data, va):
        try:
            yield from Cs(CS_ARCH_X86, CS_MODE_32).disasm_lite(data, va)
        except CsError:
            return
    yield "capstone", capstone


def instruction_at(decode, code, va, offset, relocations=()):
    # An operand can start mid-instruction. Follow instruction boundaries from
    # the entry point, stopping at the first invalid instruction on either side.
    if offset == len(code):
        return {"offset": offset, "text": "<end>"}
    cursor = 0
    for ip, size, mnemonic, operands in decode(code[:offset + 15], va):
        if ip != va + cursor or size <= 0 or cursor + size > len(code):
            break
        if cursor <= offset < cursor + size:
            # A COFF addend is not a target address. Do not print it as one.
            symbols = [r["symbol"] for r in relocations
                       if r["offset"] < cursor + size and r["offset"] + 4 > cursor]
            if symbols:
                operands = "<relocation: " + ", ".join(symbols) + ">"
            return {"offset": cursor, "text": f"{mnemonic} {operands}".strip()}
        cursor += size
    return None


def explain_difference(details, row, retail, body):
    diff = details["first_difference"]
    if diff is None:
        return
    offset = diff["offset"]
    code_size = row.get("code_size", len(retail))
    body = body[:details["compiled_size"]]
    if code_size < len(retail):
        if offset >= code_size:
            details["difference_region"] = "inline data or padding"
            return
        retail, body = retail[:code_size], body[:code_size]
    va = 0x400000 + int(row["rva"], 16)
    issue = "Instruction detail unavailable. Install iced-x86 or capstone for x86 decoding."
    for name, decode in decoders():
        issue = f"Cannot decode through +0x{offset:X} with {name}. Showing the masked difference only."
        try:
            left = instruction_at(decode, retail, va, offset)
            right = instruction_at(decode, body, va, offset, details["relocations"])
        except (AttributeError, OSError, RuntimeError, TypeError, ValueError):
            continue
        if left and right:
            kind = "instruction"
            if left["offset"] == right["offset"] and left["text"].split()[0] == right["text"].split()[0]:
                kind = "encoding" if left["text"] == right["text"] else "operand"
            details["instruction_difference"] = {"kind": kind, "decoder": name, "retail": left, "compiled": right}
            return
    details["decoder_issue"] = issue


def body_details(repo, obj, row, rules, image):
    body, relocations = backends.ObjectReader().read_body(obj, row["symbol"])
    reader = backends.load_judge_rules({"struct": struct}, backends.OBJECT_PARSER,
                                       ("u16", "u32", "pe_sections", "read_pe_bytes"))
    retail = reader["read_pe_bytes"](image, reader["pe_sections"](image),
                                     int(row["rva"], 16), row["comparison_size"])
    return describe_body(row, rules, body, relocations, retail)


def describe_body(row, rules, body, relocations, retail):
    details = compare_body(body, relocations, retail, rules)
    explain_difference(details, row, retail, body)
    return details


def verification(repo, sha):
    for ref in ("refs/remotes/upstream/main", "refs/remotes/origin/main", "refs/heads/main"):
        base = precheck.git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}", check=False)
        if base:
            break
    else:
        raise ValueError("no upstream/main, origin/main or local main for paired verification")
    if base == sha:
        raise ValueError(f"{ref} is the target commit. Commit a change before running a paired check.")
    command = (f'report=$(mktemp) && python3 -B tools/local_check/precheck.py'
               f' --base {base} --head {sha} --json "$report"')
    return {"base_ref": ref, "next_command": command}


def reference_summary(row, dirty, *, resident=False):
    check = {k: v for k, v in row.get("relocation_check", {}).items()
             if k in ("status", "why", "unproven", "proofs", "hold", "conflict")}
    reason = check.get("why") or row.get("why")
    if dirty or resident:
        check.pop("proofs", None)
        if check.get("status") == "MATCH":
            check = {}
        return None, check, reason or ("Proof is disabled for dirty snapshots." if dirty else
                                      "Proof is disabled for resident diagnostics.")
    if row["status"] != "MATCH":
        return None, check, reason or f'No reference proof for {row["status"]}.'
    if row["role"] != "owned":
        return None, check, reason
    if row.get("proof") == "proven" and check.get("status") == "MATCH":
        return "proven", check, "The judge reported a proven owned match and a passing relocation check."
    return "unproven", check, reason or "No proven owned reference verdict."


def diagnose(repo, rev, tu, address, *, dirty=False):
    rules = backends.load_judge_rules({"re": re}, names=("ANNOT", "masked", "mask_like"))
    sha, tu, rva, annotations = target(repo, rev, tu, address, rules)
    snapshot = dirty_tree(repo, sha, tu, annotations, rules) if dirty else None
    revision = snapshot or sha
    image = worktree_retail(repo)
    judge = judge_runner(repo, dirty=dirty)
    # judge.py --diff returns before --json and bypasses the cache. Export the
    # very object behind the JSON verdict instead, including on cache hits.
    with tempfile.TemporaryDirectory(prefix="bfme2-focus-") as scratch:
        document = judge(revision, [tu], objects=Path(scratch))
        unit, row = select_row(document, revision, tu, rva)
        obj = Path(scratch) / (tu.replace("/", "_") + ".obj")
        return diagnostic(repo, sha, tu, unit, [row], lambda item: body_details(repo, obj, item, rules, image),
                          dirty=dirty, snapshot=snapshot)


def _target_diagnostic(unit, row, describe, issues, *, dirty, resident):
    rva = int(row["rva"], 16)
    status = row["status"]
    if unit.get("error") and status != "COMPILE_ERROR":
        raise ValueError(f"judge reported a unit error with {status}: {unit['error']}")
    if status in ("COMPILE_ERROR", "MISSING", "UNKNOWN_RVA"):
        if row.get("symbol"):
            raise ValueError(f"judge returned {status} with a paired symbol")
    elif not row.get("symbol"):
        raise ValueError(f"judge returned {status} without a paired symbol")
    proof, check, reason = reference_summary(row, dirty, resident=resident)
    report = {"rva": f"0x{rva:08X}", "issues": issues,
              "role": row["role"], "status": status, "proof": proof,
              "credited": not (dirty or resident) and row["credited"], "proof_reason": reason,
              "symbol": row.get("symbol"), "pct": row.get("pct"),
              "expected_symbol": row.get("old") or row.get("renamed_from"),
              "why": row.get("why"), "relocation_check": check, "comparison_size": row["comparison_size"],
              "first_difference": None, "instruction_difference": None,
              "position": next((pos for pos in unit.get("owned_order", []) if int(pos["rva"], 16) == rva), None)}
    if row.get("symbol"):
        details = describe(row)
        if "decoder_issue" in details:
            issues.append({"stage": "decoder", "message": details.pop("decoder_issue")})
        report.update(details)
        if status != "PARTIAL" and report["first_difference"]:
            raise ValueError("exported object disagrees with the judge's masked byte comparison")
    report["exit_code"] = 1 if status == "COMPILE_ERROR" else 0
    report["outcome"] = ("compile_error" if report["exit_code"] else
                         "partial_diagnostic" if issues else "diagnostic")
    return report


def diagnostic(repo, sha, tu, unit, rows, describe, *, dirty, snapshot=None, resident=False):
    """Share unit diagnostics across requested rows and keep a single result flat."""
    report = {"scope": DIRTY_SCOPE if dirty else SCOPE, "dirty": dirty, "snapshot_tree": snapshot,
              "rev": sha, "tu": tu, "error": unit.get("error"), "cache_hit": unit.get("cache_hit"),
              # Older judges report order only as a blocker. Never invent an empty list.
              "owned_order_inversions": unit.get("owned_order_inversions"),
              "verification_blockers": unit["verification_blockers"],
              "base_ref": None, "next_command": None}
    for key in ("accepted_extras", "rejected_extras"):
        report[key] = [{k: extra[k] for k in ("symbol", "classification", "why", "provider_tu") if k in extra}
                       for extra in unit[key]]
    if len(rows) == 1:
        issues = []
        if not dirty and not resident:
            try:
                report.update(verification(repo, sha))
            except ValueError as exc:
                issues.append({"stage": "verification", "message": str(exc)})
        report.update(_target_diagnostic(unit, rows[0], describe, issues, dirty=dirty, resident=resident))
        return report

    if not resident or any(row["role"] != "owned" for row in rows):
        raise ValueError("multiple targets require owned rows in a resident session")
    targets = []
    report.update(targets=targets, credited=False, proof=None, issues=[])
    for row in rows:
        targets.append(_target_diagnostic(unit, row, describe, [], dirty=dirty, resident=True))
    report["exit_code"] = max(target["exit_code"] for target in targets)
    report["outcome"] = ("compile_error" if report["exit_code"] else
                         "partial_diagnostic" if any(target["issues"] for target in targets) else "diagnostic")
    return report


def discarded_copies(item):
    return [extra for extra in item.get("accepted_extras", ())
            if extra.get("classification") == "extra_discarded_select_any"]


def pending_copies(item):
    return any(extra.get("select_any_candidate") for extra in item.get("rejected_extras", ()))


def check_unit(tu, unit, *, side):
    """Refuse a judge unit that lacks anything the whole-unit comparison reads. Never assume defaults."""
    def fail(why):
        raise ValueError(f"baseline comparison refused: {side} unit {why}")

    if not isinstance(unit, dict):
        fail("is not an object")
    if unit.get("tu") != tu:
        fail("is for the wrong translation unit")
    error = unit.get("error")
    if error is not None and not (isinstance(error, str) and error):
        fail("has an invalid error")
    if type(unit.get("object_verified")) is not bool:
        fail("lacks object_verified")
    for key in ("gates", "verification_blockers"):
        value = unit.get(key)
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            fail(f"lacks {key}")
    for key in ("accepted_extras", "rejected_extras"):
        value = unit.get(key)
        if not isinstance(value, list) or not all(
                isinstance(item, dict) and isinstance(item.get("symbol"), str) and item["symbol"] for item in value):
            fail(f"lacks {key}")
    for key in ("rows", "expected"):
        value = unit.get(key)
        if not isinstance(value, list):
            fail(f"lacks {key}")
        seen = set()
        for row in value:
            if (not isinstance(row, dict) or not isinstance(row.get("rva"), str)
                    or not BASELINE_RVA.fullmatch(row["rva"])):
                fail(f"has a {key} row without an RVA")
            label = f'{key} row {row["rva"]}'
            if not isinstance(row.get("status"), str) or not row["status"]:
                fail(f"has a {label} without a status")
            pct = row.get("pct")
            if pct is not None and (type(pct) not in (int, float) or not 0 <= pct <= 100):
                fail(f"has a {label} with an invalid pct")
            if "credited" in row and type(row["credited"]) is not bool:
                fail(f"has a {label} with an invalid credited flag")
            if row.get("proof") is not None and not isinstance(row["proof"], str):
                fail(f"has a {label} with an invalid proof")
            address = int(row["rva"], 16)
            if address in seen:
                fail(f"repeats {label}")
            seen.add(address)
    if not unit["rows"]:
        fail("has no owned rows")
    if error is not None and any(row["status"] != "COMPILE_ERROR" for row in unit["rows"]):
        fail("reports an error without COMPILE_ERROR rows")


def _normalized_unit(unit):
    """A checked judge unit with canonical RVAs and the defaults ci/managed-check/compare.py reads."""
    def row_copy(row):
        copied = dict(row, rva=f'0x{int(row["rva"], 16):08X}')
        if copied.get("pct") is None:
            copied["pct"] = 100.0 if row["status"] == "MATCH" else 0.0
        return copied

    return {
        "tu": unit["tu"],
        "rows": [row_copy(row) for row in unit["rows"]],
        "expected": [row_copy(row) for row in unit["expected"]],
        "gates": list(unit["gates"]),
        "verification_blockers": list(unit["verification_blockers"]),
        "rejected_extras": list(unit["rejected_extras"]),
        "accepted_extras": list(unit["accepted_extras"]),
        "object_verified": unit["object_verified"],
        "error": unit.get("error"),
    }


def _rva_sort_key(address):
    return int(address, 16)


def _baseline_payload(snapshot):
    indexed = snapshot["indexed"]
    return json.dumps({
        "tu": snapshot["tu"], "identity": snapshot["identity"],
        "select_any_uncertain": snapshot["select_any_uncertain"],
        "expected": sorted(snapshot["expected"].items()),
        "indexed": {"verified": indexed["verified"], "error": indexed["error"],
                    "gates": sorted(indexed["gates"]), "blockers": sorted(indexed["blockers"]),
                    "proven": sorted(indexed["proven"]),
                    "rows": sorted([rva, *row] for rva, row in indexed["rows"].items())},
    }, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")


def baseline_sealed(snapshot):
    """True only for an unmodified snapshot built by baseline_snapshot."""
    try:
        return hashlib.sha256(_baseline_payload(snapshot)).hexdigest() == snapshot["seal"]
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def baseline_snapshot(tu, unit, *, identity, compare_module, judge=None, obj=None):
    """A bounded, sealed summary of a clean pinned TU judgment for repeated in-session comparison."""
    check_unit(tu, unit, side="baseline")
    if not isinstance(identity, dict) or identity.get("tu") != tu:
        raise ValueError("baseline identity does not match translation unit")
    compare = compare_module
    clean = _normalized_unit(unit)
    target = None if clean["error"] or obj is None or not Path(obj).is_file() else obj
    blockers = compare.native_blockers(clean, judge=judge, obj=target)
    indexed = compare.index({tu: {**clean, "blockers": blockers,
                                  "unexpected_symbols": [], "emitted_rows": []}})[tu]
    snapshot = {
        "tu": tu,
        "identity": dict(identity),
        "indexed": {
            "verified": bool(indexed["verified"]),
            "error": bool(indexed["error"]),
            "gates": frozenset(indexed["gates"]),
            "blockers": frozenset(tuple(fact) for fact in indexed["blockers"]),
            "proven": frozenset(indexed["proven"]),
            "rows": {rva: tuple(row) for rva, row in indexed["rows"].items()},
        },
        "expected": {row["rva"]: row["status"] for row in clean["expected"]},
        "select_any_uncertain": bool(pending_copies(clean) or discarded_copies(clean)),
    }
    snapshot["seal"] = hashlib.sha256(_baseline_payload(snapshot)).hexdigest()
    return snapshot


def _row_change(before, after, proof_lost):
    if after == "absent":
        return "removed"
    if before == "MATCH" and after != "MATCH":
        return "lost_match"
    if before != "MATCH" and after == "MATCH":
        return "provisional_gain"
    if before == "MATCH" and proof_lost:
        return "lost_proof"
    if before != after:
        if after in ("WRONG_REFERENCE", "REFERENCE_HOLD", "MISNAMED", "COMPILE_ERROR") or (
                before == "MISSING" and after == "PARTIAL"):
            return "regression"
        return "added" if before == "absent" else "status_changed"
    return None


def _health(indexed, expected):
    rows = indexed["rows"]
    return {"owned_rows": len(rows), "owned_match": sum(row[0] == "MATCH" for row in rows.values()),
            "owned_proven": len(indexed["proven"]), "emitted_rows": len(expected),
            "emitted_match": sum(status == "MATCH" for status in expected.values()),
            "object_verified": bool(indexed["verified"]), "compile_error": bool(indexed["error"]),
            "gates": len(indexed["gates"]), "blockers": len(indexed["blockers"])}


def compare_against_baseline(tu, baseline, unit, *, rev, baseline_cached, targets, compare_module,
                             judge=None, obj=None, dirty_paths=None):
    """Compare every row and the unit health of a judged TU with a sealed clean pinned-rev baseline."""
    if not baseline_sealed(baseline) or baseline["tu"] != tu or baseline["identity"].get("pin") != rev:
        raise ValueError("baseline comparison refused: the cached baseline is not a sealed snapshot of this pin")
    check_unit(tu, unit, side="current")
    compare = compare_module
    requested = {int(rva) for rva in targets}
    current = _normalized_unit(unit)
    target = None if current["error"] or obj is None or not Path(obj).is_file() else obj
    baseline_stub = {"blockers": [list(fact) for fact in sorted(baseline["indexed"]["blockers"])]}
    blockers = compare.native_blockers(current, judge=judge, obj=target)
    sym_pairs = compare.unexpected_symbol_pairs(current, judge=judge, obj=target, baseline=baseline_stub)
    emitted_pairs = compare.emitted_row_pairs(current, baseline=baseline_stub)
    current_indexed = compare.index({tu: {**current, "blockers": blockers,
                                          "unexpected_symbols": sym_pairs,
                                          "emitted_rows": emitted_pairs}})[tu]
    prior = dict(baseline["indexed"], gates=set(baseline["indexed"]["gates"]),
                 blockers=set(baseline["indexed"]["blockers"]), proven=set(baseline["indexed"]["proven"]),
                 rows=dict(baseline["indexed"]["rows"]))
    counts, rules, hints = compare.reduction({tu: prior}, {tu: current_indexed})

    changed_rows, extra_issues = [], []
    prior_rows, cur_rows = prior["rows"], current_indexed["rows"]
    for rva in sorted(set(prior_rows) | set(cur_rows), key=_rva_sort_key):
        before = prior_rows[rva][0] if rva in prior_rows else "absent"
        after = cur_rows[rva][0] if rva in cur_rows else "absent"
        change = _row_change(before, after, rva in prior["proven"] and rva not in current_indexed["proven"])
        if change is None:
            continue
        if change == "removed":
            extra_issues.append(f"{tu} at {rva}: owned row removed (was {before}).")
        elif change == "lost_match":
            extra_issues.append(f"{tu} at {rva}: lost MATCH ({before} to {after}).")
        elif change == "lost_proof":
            extra_issues.append(f"{tu} at {rva}: MATCH lost reference proof.")
        changed_rows.append({"rva": rva, "kind": "owned", "before": before, "after": after, "change": change,
                             "requested": int(rva, 16) in requested})
    prior_expected = baseline["expected"]
    cur_expected = {row["rva"]: row["status"] for row in current["expected"]}
    for rva in sorted(set(prior_expected) | set(cur_expected), key=_rva_sort_key):
        before, after = prior_expected.get(rva, "absent"), cur_expected.get(rva, "absent")
        change = _row_change(before, after, False)
        if change is None:
            continue
        if change == "removed":
            # Absent rows carry no native blocker, so the reducer cannot see this loss.
            extra_issues.append(f"{tu} at {rva}: emitted row removed (was {before}).")
        elif change == "lost_match":
            extra_issues.append(f"{tu} at {rva}: emitted row lost MATCH ({before} to {after}).")
        changed_rows.append({"rva": rva, "kind": "emitted", "before": before, "after": after, "change": change,
                             "requested": int(rva, 16) in requested})

    if counts["lost_verified"]:
        extra_issues.append(f"{tu}: object verification lost.")
    if counts["new_compiler_errors"]:
        extra_issues.append(f"{tu}: new compile error.")
    if "unexpected-code" in rules and not any("unexpected emitted code symbol" in item for item in hints):
        extra_issues.append(f"{tu}: new unexpected emitted code symbol(s).")
    for problem in sorted(current_indexed["gates"] - prior["gates"]):
        extra_issues.append(f"{tu}: new judge gate: {problem}")

    regressions = [row for row in changed_rows if row["change"] in REGRESSIVE_CHANGES]
    unrequested = [row for row in regressions if not row["requested"]]
    issues = list(dict.fromkeys([*hints, *extra_issues]))
    omissions = [
        "Single-TU scope only; other translation units and header includers are not compiled or compared.",
    ]
    if dirty_paths and any(path.startswith("include/") for path in dirty_paths):
        omissions.append("Allowlisted dirty headers were checked against this TU only; other includers are unjudged.")
    omissions.append("No cross-TU SELECT_ANY provider join; extra-symbol classification reflects this TU alone.")
    if baseline["select_any_uncertain"] or pending_copies(current) or discarded_copies(current):
        omissions.append("SELECT_ANY candidates or discards are present in this TU and may resolve differently in a multi-TU batch.")
    omissions.extend([
        "No Git source gate (G1-G8), header rules (H1-H10), or link check.",
        "Provisional diagnostic only; commit changes and run paired precheck.py and hosted Boat for credit, proof, and admission.",
    ])
    if len(issues) > MAX_BASELINE_ISSUES:
        omissions.append(f"new_issues truncated to {MAX_BASELINE_ISSUES} of {len(issues)} items.")
    if len(changed_rows) > MAX_BASELINE_ROWS:
        omissions.append(f"changed_rows truncated to {MAX_BASELINE_ROWS} of {len(changed_rows)} items.")
    if len(unrequested) > MAX_BASELINE_ROWS:
        omissions.append(f"unrequested_regressions truncated to {MAX_BASELINE_ROWS} of {len(unrequested)} items.")

    return {
        "provisional": True,
        "grants_credit": False,
        "status": "provisional_regression" if rules or regressions or counts["new_source_gates"] else "provisional_clean",
        "scope": PROVISIONAL_BASELINE_SCOPE,
        "baseline_rev": rev,
        "baseline_source_sha256": baseline["identity"].get("source_sha256"),
        "baseline_identity": dict(baseline["identity"]),
        "baseline_cached": bool(baseline_cached),
        "counts": {
            "provisional_gained": counts["gained"],
            "lost_credit": counts["lost_credit"],
            "lost_proof": counts["lost_proof"],
            "lost_verified": counts["lost_verified"],
            "new_compiler_errors": counts["new_compiler_errors"],
            "new_source_gates": counts["new_source_gates"],
            "row_regressions": len(regressions),
            "unrequested_regressions": len(unrequested),
        },
        "unit_health": {"baseline": _health(prior, prior_expected), "current": _health(current_indexed, cur_expected)},
        "new_rules": sorted(rules),
        "new_issues": issues[:MAX_BASELINE_ISSUES],
        "new_issues_truncated": len(issues) > MAX_BASELINE_ISSUES,
        "changed_rows": changed_rows[:MAX_BASELINE_ROWS],
        "changed_rows_truncated": len(changed_rows) > MAX_BASELINE_ROWS,
        "unrequested_regressions": unrequested[:MAX_BASELINE_ROWS],
        "omissions": omissions,
    }


def _print_baseline(baseline):
    counts = baseline["counts"]
    print(f'Provisional baseline comparison ({baseline["status"]}, cached: {baseline["baseline_cached"]}):')
    print(" ", baseline["scope"])
    print("  Provisional gained %(provisional_gained)d; lost credit %(lost_credit)d, "
          "proof %(lost_proof)d, verified %(lost_verified)d; new compile errors "
          "%(new_compiler_errors)d; new source gates %(new_source_gates)d; row regressions "
          "%(row_regressions)d (%(unrequested_regressions)d in unrequested rows)" % counts)
    for side in ("baseline", "current"):
        health = baseline["unit_health"][side]
        print(f'  {side.capitalize()} unit: owned MATCH {health["owned_match"]}/{health["owned_rows"]}, '
              f'emitted MATCH {health["emitted_match"]}/{health["emitted_rows"]}, '
              f'verified {health["object_verified"]}, gates {health["gates"]}, blockers {health["blockers"]}')
    if baseline["new_rules"]:
        print("  New rules:", ", ".join(baseline["new_rules"]))
    for item in baseline["new_issues"][:8]:
        print("  Issue:", item)
    for item in baseline["unrequested_regressions"][:8]:
        print(f'  Unrequested {item["kind"]} row {item["rva"]}: {item["before"]} -> {item["after"]} ({item["change"]})')
    for item in baseline["changed_rows"][:8]:
        print(f'  Row {item["rva"]} ({item["kind"]}): {item["before"]} -> {item["after"]} ({item["change"]})')
    for note in baseline["omissions"]:
        print("  Omission:", note)


def _print_target(report):
    print(report["rev"], report["tu"], report["rva"], report["role"], report["status"],
          f'{report["pct"]}%' if report["pct"] is not None else "", report["symbol"] or "")
    if report["expected_symbol"]:
        print("Ledger symbol:", report["expected_symbol"])
    check = report["relocation_check"]
    print("Owned function credit:", report["credited"], "Reference proof:", report["proof"] or "n/a",
          "Relocation check:", check.get("status", "suppressed" if report["dirty"] else "not checked"))
    for reason in dict.fromkeys((report["error"], report["why"], report["proof_reason"])):
        if reason:
            print(reason)
    if conflict := check.get("conflict"):
        print("Disputed symbol", conflict["symbol"], "requires", conflict["claim"], "in this walk.")
        for target in conflict["targets"]:
            print("  Address", target["rva"], "from", *target["roots"], *target["kinds"])
    if report["symbol"]:
        diff = report["first_difference"]
        print(f'Sizes: retail {report["comparison_size"]}, compiled {report["compiled_size"]}.',
              "First masked difference:", f'+0x{diff["offset"]:X} ({diff["kind"]})' if diff else "none")
        change = report["instruction_difference"]
        if change:
            print(f'First changed {change["kind"]} ({change["decoder"]}):')
            for side in ("retail", "compiled"):
                print(f'  {side} +0x{change[side]["offset"]:X}  {change[side]["text"]}')
        elif report.get("difference_region"):
            print("Difference in", report["difference_region"])
        print("Relocations:", len(report["relocations"]))
        for rel in report["relocations"][:8]:
            print(f'  +0x{rel["offset"]:X} type {rel["type"]} {rel["symbol"]}')
    else:
        print("First masked difference unavailable (no paired symbol).")
    position = report["position"]
    if position:
        print(f'COFF section {position["section"]} +0x{position["offset"]:X}')


def print_report(report):
    print(report["scope"])
    if "dirty_id" in report:
        print("Dirty input ID:", report["dirty_id"])
        for path, hashes in report["dirty_files"].items():
            label = "changed" if path in report["changed_paths"] else "unchanged"
            print(label, path, hashes["base_sha256"], "->", hashes["sha256"])
        for path in report["ignored_dirty_paths"]:
            print("Ignored dirty path:", repr(path))
    elif report["dirty"]:
        print("Snapshot tree (no ref created):", report["snapshot_tree"])
    if "targets" in report:
        for target in report["targets"]:
            _print_target({**report, **target})
            for issue in target["issues"]:
                print(f'Incomplete {issue["stage"]} detail: {issue["message"]}')
    else:
        _print_target(report)
    inversions = report["owned_order_inversions"]
    if inversions is not None:
        print("Owned order inversions:", len(inversions))
        for pair in inversions[:8]:
            print("Order inversion:", pair["previous"]["rva"], "follows", pair["current"]["rva"], "in COFF")
    for key in ("accepted_extras", "rejected_extras"):
        print(key, len(report[key]))
        for extra in report[key][:8]:
            print(" ", extra["classification"], extra["symbol"], extra.get("why", ""))
    blockers = report["verification_blockers"]
    print("Unit blockers:", len(blockers), "(full lists in --json)")
    for why in blockers[:8]:
        print(" ", why)
    if report.get("baseline_comparison"):
        _print_baseline(report["baseline_comparison"])
    for issue in report["issues"]:
        print(f'Incomplete {issue["stage"]} detail: {issue["message"]}')
    print(f'{report["outcome"]} (exit {report["exit_code"]}), cache hit: {report["cache_hit"]}')
    if report["next_command"]:
        print(f'Full verification (base from {report["base_ref"]}):\n{report["next_command"]}')


def idle_seconds(raw):
    seconds = int(raw)
    if not 1 <= seconds <= 2**31 - 1:
        raise argparse.ArgumentTypeError("expected a positive number of seconds within the alarm range")
    return seconds


def launch_session(repo, sha, *, once=None, json_output=False, idle=None):
    # judge.py initializes process-wide module paths, Wine and tempfile on
    # import. Give it a dedicated interpreter and inherit the JSONL streams.
    if not sha or not OBJECT_ID.fullmatch(sha):
        raise ValueError("--serve requires --rev with an explicit full commit ID")
    if os.name != "posix":
        raise precheck.SetupError("run --serve or --dirty-path on Linux or inside WSL with Wine")
    command = [sys.executable, "-B", str(Path(__file__).with_name("focus_session.py")), sha]
    if idle is not None:
        command.extend(["--idle-seconds", str(idle)])
    if once is not None:
        command.extend(["--once", json.dumps(once)])
        if json_output:
            command.append("--json")
    keep = (*precheck.HOST_ENV, "BFME_JUDGE_STATE", "JUDGE_HOST_SLOTS", "LAND_JUDGE_SLOTS",
            "JUDGE_LOCAL_RUNS", "JUDGE_LOCAL_MIN_MEM_MB")
    env = {key: os.environ[key] for key in keep if key in os.environ}
    env["BFME_LOCAL_CHECK_CONFIG"] = str(precheck.verify_toolchain.config_path().resolve())
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    # Keep the caller's PID. A stopped launcher must not strand a reader or a host permit.
    return os.execve(sys.executable, command, env)


ERRORS = (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError,
          RuntimeError, struct.error, subprocess.SubprocessError, ObjectError)


def error_report(exc, dirty, *, overlay=False):
    return {"scope": OVERLAY_SCOPE if overlay else DIRTY_SCOPE if dirty else SCOPE, "dirty": dirty,
            "outcome": "error", "exit_code": 2, "error": str(exc), "issues": []}


def emit(report, json_output):
    if json_output:
        print(json.dumps(report, indent=2))
    elif report["exit_code"] == 2:
        print(f"focus: {report['error']}", file=sys.stderr)
    else:
        print_report(report)
    return report["exit_code"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rev", help="commit to inspect (default HEAD, full commit required with --serve)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--rva")
    mode.add_argument("--serve", action="store_true", help="serve sequential JSONL requests on stdin")
    parser.add_argument("--idle-seconds", type=idle_seconds, metavar="N",
                        help="with --serve, release the session after N seconds waiting for a request (exit 124)")
    parser.add_argument("--tu", help="tracked src/ path that owns the RVA")
    parser.add_argument("--dirty", action="store_true",
                        help="overlay the selected worktree source on HEAD unless --dirty-path is supplied")
    parser.add_argument("--dirty-path", action="append", metavar="PATH",
                        help="exact worktree allowlist with --dirty (repeat for each header and/or the target TU)")
    parser.add_argument("--expect-dirty-id", help="require a previous --dirty-path input digest")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    overlay = args.dirty_path is not None or args.expect_dirty_id is not None
    try:
        if args.serve:
            if args.dirty or args.tu is not None or overlay:
                raise ValueError("with --serve specify the TU and dirty options only in individual requests")
            return launch_session(precheck.REPO_ROOT, args.rev, idle=args.idle_seconds)
        if args.idle_seconds is not None:
            raise ValueError("--idle-seconds requires --serve")
        repo = precheck.REPO_ROOT
        rev = args.rev if args.rev is not None else "HEAD"
        if overlay:
            validate_overlay(args.dirty, args.dirty_path, args.expect_dirty_id, args.tu)
            lookup(args.tu, args.rva)
            with Git(repo) as git:
                sha = git.run("rev-parse", "--verify", "--end-of-options", rev + "^{commit}").decode().strip()
            request = dict(tu=args.tu, rva=args.rva, dirty=True, dirty_paths=args.dirty_path)
            if args.expect_dirty_id is not None:
                request["expect_dirty_id"] = args.expect_dirty_id
            return launch_session(repo, sha, once=request, json_output=args.json)
        report = diagnose(repo, rev, args.tu, args.rva, dirty=args.dirty)
    except ERRORS as exc:
        report = error_report(exc, args.dirty, overlay=overlay)
    return emit(report, args.json)


if __name__ == "__main__":
    sys.exit(main())
