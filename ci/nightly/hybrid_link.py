"""The public nightly's hybrid link (Mode A): fetch the public link base, then report what `local.py link` found.

  python3 -B ci/nightly/hybrid_link.py fetch DEST
  python3 -B ci/nightly/hybrid_link.py report OUT_JSON --revision SHA [--stage2 OUT/stage2.json] [--reason TEXT]

`fetch` downloads the public link base (release REF_TAG of this repository: the original program's link inputs as
object files, built from public Open-BFME-2; no game files), requires the archive's SHA-256 to be REF_SHA256,
unpacks it into DEST/ref and checks every file against the base's own MANIFEST.sha256. It sends no token and reads
no secret. It exits 0 with the base in place, 3 when the download did not arrive (nothing is measured tonight; a
reply cut short or not HTTP counts as not arrived) and 1 when what arrived is not the pinned base (refused; nothing
of it is kept). DEST/ref must not exist yet: a folder that was there before this command is refused and never
removed, whatever else fails.

`report` reduces `local.py link`'s stage2.json to the small record the nightly publishes as `hybrid_link`:

  status "linked"        an image with 0 unresolved and 0 duplicate names and no blocking size finding
  status "refused"       the plan, the link or the size check stopped: a link regression, with the reason
  status "not measured"  no link ran to a verdict (no base, incomplete compile shards, link.exe wrote no image
                         and no diagnostic, or a clean link whose file and function counts cannot be read):
                         nothing is claimed

The job that runs this never fails the night: a regression is published in latest.json and the summary.
"""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tarfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
SCHEMA = "bfme2-hybrid-link/1"
REF_TAG = "hybrid-link-ref-a4df5d39b2"
REF_ASSET = "bfme2-hybrid-ref-a4df5d39b2.tar.gz"
REF_SHA256 = "1c551831cf4fa3a093dc55bab9e6c700a3fc19d83ca4fb27414e0bb2513b626e"
REF_URL = f"https://github.com/Open-BFME/BFME2-Rebuild/releases/download/{REF_TAG}/{REF_ASSET}"
MAX_ARCHIVE = 96 * 1024**2        # the archive is 48.2 MiB
MAX_FILES = 40000                 # it holds 17,581 entries
MAX_UNPACKED = 768 * 1024**2      # and unpacks to 283 MiB
ATTEMPTS = 3
STATUSES = ("linked", "refused", "not measured")
LINKED_COUNTS = ("files_substituted", "candidate_files", "functions")    # a "linked" record always states these
HEX40 = re.compile(r"[0-9a-f]{40}")
REASON_LIMIT = 300


class Unavailable(Exception):
    """The download did not arrive. Nothing is measured; nothing is wrong with what we have."""


class Refused(Exception):
    """What arrived is not the pinned link base."""


def download(url, target, limit=MAX_ARCHIVE, attempts=ATTEMPTS, opener=urllib.request.urlopen, sleep=time.sleep):
    """Stream `url` to `target`, at most `limit` bytes, trying `attempts` times. Returns the SHA-256."""
    if not url.startswith("https://"):
        raise Refused(f"expected an https URL for the link base; found {url[:40]!r}")
    last = "no attempt made"
    for attempt in range(attempts):
        if attempt:
            sleep(5 * attempt)
        digest, size = hashlib.sha256(), 0
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "bfme2-nightly-hybrid-link"})
            with opener(request, timeout=120) as reply, open(target, "wb") as out:
                while True:
                    block = reply.read(1 << 20)
                    if not block:
                        break
                    size += len(block)
                    if size > limit:
                        raise Refused(f"expected a link base archive of at most {limit} bytes; found more")
                    digest.update(block)
                    out.write(block)
            return digest.hexdigest()
        except (urllib.error.URLError, http.client.HTTPException, OSError, TimeoutError) as error:
            # http.client.HTTPException (IncompleteRead, BadStatusLine, ...) is not an OSError: a reply cut short
            # is a download that did not arrive, never a damaged archive
            last = f"{type(error).__name__}: {str(error)[:120]}"
    raise Unavailable(f"expected the link base from {url} within {attempts} attempts; found {last}")


def safe_members(archive):
    """The archive's regular files as (member, relative path), after refusing anything that is not a plain file
    or directory inside the base: links, devices, absolute or parent paths, index.pkl, too many or too large."""
    members, total, seen = [], 0, set()
    for count, member in enumerate(archive, 1):
        if count > MAX_FILES:
            raise Refused(f"expected at most {MAX_FILES} entries in the link base archive; found more")
        name = member.name
        parts = PurePosixPath(name).parts
        if (name.startswith("/") or "\\" in name or ".." in parts or ":" in name or "\x00" in name
                or not (member.isfile() or member.isdir())):
            raise Refused(f"expected only plain files and folders inside the link base; found {name[:120]!r}")
        if member.isdir():
            continue
        rel = PurePosixPath(*[p for p in parts if p != "."])
        if not rel.parts or rel.name == "index.pkl":
            raise Refused(f"expected a data-only link base (no pickle, no unnamed entry); found {name[:120]!r}")
        key = rel.as_posix().casefold()
        if key in seen:
            raise Refused(f"expected each file once in the link base archive; found {rel.as_posix()[:120]!r} twice")
        seen.add(key)
        total += member.size
        if total > MAX_UNPACKED:
            raise Refused(f"expected the link base to unpack to at most {MAX_UNPACKED} bytes; found more")
        members.append((member, rel))
    return members


def make_new(ref):
    """Create the folder `ref`, which must not exist: after this returns, the folder is this call's own."""
    try:
        Path(ref).mkdir(parents=True)
    except FileExistsError:
        raise Refused(f"expected a new folder for the link base; found {ref} already there") from None


def unpack(archive_path, ref):
    """Unpack the verified archive into the new folder `ref`: file contents only, never modes, owners or links."""
    make_new(ref)
    return extract(archive_path, ref)


def extract(archive_path, ref):
    """Write the archive's files into the empty folder `ref`."""
    ref = Path(ref)
    with tarfile.open(archive_path, "r:gz") as archive:
        members = safe_members(archive)
        for member, rel in members:
            target = ref.joinpath(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            with source, open(target, "xb") as out:
                shutil.copyfileobj(source, out, 1 << 20)
    return len(members)


def verify(ref):
    """Every file of the base against its own MANIFEST.sha256 (planner/refindex.py, the check `link` repeats), and
    no file the manifest does not list."""
    if str(ROOT / "planner") not in sys.path:
        sys.path.insert(1, str(ROOT / "planner"))
    import refindex
    ref = Path(ref)
    if not (ref / refindex.MANIFEST).is_file() or not (ref / "index.json").is_file():
        raise Refused(f"expected {refindex.MANIFEST} and index.json in the link base; found one missing")
    try:
        checked = refindex.verify_manifest(ref)
        listed = set(refindex.read_manifest(ref / refindex.MANIFEST))
    except refindex.RefIndexError as error:
        raise Refused(f"link base: {error}") from None
    found = {p.relative_to(ref).as_posix() for p in ref.rglob("*") if p.is_file()} - {refindex.MANIFEST}
    extra = sorted(found - listed)
    if extra:
        raise Refused(f"expected only the files {refindex.MANIFEST} lists in the link base; found {len(extra)} "
                      f"more, first {extra[0][:120]}")
    return checked


def fetch(dest, url=REF_URL, expected=REF_SHA256, **options):
    """Download, check and unpack the link base into the new folder DEST/ref. A failure removes DEST/ref only when
    this call created it: a folder that was already there is refused before anything is downloaded and is never
    touched."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    archive, ref = dest / "ref.tar.gz", dest / "ref"
    if os.path.lexists(ref):
        raise Refused(f"expected a new folder for the link base; found {ref} already there (left as it is)")
    created = False
    try:
        got = download(url, archive, **options)
        if got != expected:
            raise Refused(f"expected the link base archive with SHA-256 {expected}; found {got}")
        make_new(ref)           # refuses, with `created` still False, a folder that appeared since the check above
        created = True
        try:
            files = extract(archive, ref)
        except (tarfile.TarError, EOFError, OSError) as error:
            raise Refused(f"expected a readable gzip tar archive; found {type(error).__name__}: {str(error)[:120]}")
        checked = verify(ref)
    except Refused:
        if created:
            shutil.rmtree(ref, ignore_errors=True)
        raise
    finally:
        archive.unlink(missing_ok=True)
    return {"files": files, "manifest_checked": checked, "sha256": got}


def clean(text):
    """One bounded line that names no folder of the machine it came from."""
    text = " ".join(str(text).split())
    text = re.sub(r"(?<![\w.])(?:[A-Za-z]:)?(?:[\\/][\w.~$@+-]+){2,}[\\/]?",
                  lambda m: ".../" + re.split(r"[\\/]", m.group(0).rstrip("\\/"))[-1], text)
    return text[:REASON_LIMIT]


def count(value):
    return value if type(value) is int and value >= 0 else None


def report(stage2, revision, reason=None):
    """The published record. `stage2` is local.py link's stage2.json as a dict, or None when no link ran."""
    out = {"schema": SCHEMA, "sha": revision, "base": REF_TAG, "base_sha256": REF_SHA256, "status": "not measured",
           "reason": None, "image": None, "unresolved": None, "duplicates": None, "size_check_blocking": None,
           "files_substituted": None, "candidate_files": None, "functions": None, "excluded": None,
           "predicted_unresolved": None, "predicted_duplicates": None, "bridges": None, "link_seconds": None,
           "first_errors": []}
    if not isinstance(stage2, dict) or stage2.get("stage") != "link":
        out["reason"] = clean(reason or "no link ran")
        return out
    if stage2.get("sha") != revision:
        out["reason"] = clean(f"expected a link of {revision}; found one of {stage2.get('sha')}")
        return out
    plan = stage2.get("plan") if isinstance(stage2.get("plan"), dict) else {}
    link = stage2.get("link") if isinstance(stage2.get("link"), dict) else {}
    size = stage2.get("size_check") if isinstance(stage2.get("size_check"), dict) else {}
    out.update(image=link.get("image") if type(link.get("image")) is bool else None,
               unresolved=count(link.get("unresolved")), duplicates=count(link.get("duplicates")),
               size_check_blocking=count(size.get("blocking")),
               files_substituted=count(plan.get("files")), candidate_files=count(plan.get("candidate_files")),
               functions=count(plan.get("functions")), excluded=count(plan.get("excluded")),
               predicted_unresolved=count(plan.get("predicted_unresolved")),
               predicted_duplicates=count(plan.get("predicted_duplicates")), bridges=count(plan.get("bridges")),
               link_seconds=link.get("seconds") if type(link.get("seconds")) in (int, float) else None,
               first_errors=[clean(e)[:160] for e in (link.get("first_errors") or [])[:5] if isinstance(e, str)])
    clean_link = (out["image"] is True and out["unresolved"] == 0 and out["duplicates"] == 0
                  and out["size_check_blocking"] == 0)
    evidence = out["unresolved"] or out["duplicates"] or out["first_errors"] or out["size_check_blocking"]
    if link and out["image"] is not True and not evidence:
        # no image and not one linker diagnostic: link.exe did not run to a verdict (Wine or the toolchain failed)
        out["reason"] = clean("expected link.exe to run to a verdict; found no image and no linker diagnostic: "
                              + str(stage2.get("stopped") or "no reason given"))
    elif stage2.get("stopped") or not clean_link:
        out["status"] = "refused"
        out["reason"] = clean(stage2.get("stopped") or "expected an image with 0 unresolved, 0 duplicate names and "
                              "0 blocking size findings; found otherwise")
    elif any(out[name] is None for name in LINKED_COUNTS):
        # a clean link whose own counts cannot be read is not published as "linked": every reader of a linked
        # record may print them
        out["reason"] = clean("expected the link to state its substituted files, candidate files and functions as "
                              "whole numbers; found " + ", ".join(n for n in LINKED_COUNTS if out[n] is None)
                              + " missing or malformed")
    else:
        out["status"] = "linked"
    return out


def read_report(path):
    """The record in the file `path` for result.py: checked by check_record, or None."""
    try:
        return check_record(json.loads(Path(path).read_text(encoding="utf-8"))) if path else None
    except (OSError, ValueError):
        return None


def check_record(data):
    """A record as published: a copy when it has exactly the expected form, else None."""
    blank = report(None, "")
    if (not isinstance(data, dict) or set(data) != set(blank) or data["schema"] != SCHEMA
            or data["status"] not in STATUSES or not isinstance(data["sha"], str) or not HEX40.fullmatch(data["sha"])
            or data["base"] != REF_TAG or data["base_sha256"] != REF_SHA256
            or not (data["reason"] is None or isinstance(data["reason"], str))
            or not (data["image"] is None or type(data["image"]) is bool)
            or not (data["link_seconds"] is None or type(data["link_seconds"]) in (int, float))
            or not isinstance(data["first_errors"], list) or len(data["first_errors"]) > 5
            or not all(isinstance(e, str) for e in data["first_errors"])):
        return None
    numbers = ("unresolved", "duplicates", "size_check_blocking", "files_substituted", "candidate_files",
               "functions", "excluded", "predicted_unresolved", "predicted_duplicates", "bridges")
    if any(data[k] is not None and count(data[k]) is None for k in numbers):
        return None
    if data["status"] == "linked" and not (data["image"] is True and data["unresolved"] == 0
                                           and data["duplicates"] == 0 and data["size_check_blocking"] == 0
                                           and all(count(data[k]) is not None for k in LINKED_COUNTS)):
        return None
    return dict(data, reason=clean(data["reason"]) if data["reason"] else None,
                first_errors=[clean(e)[:160] for e in data["first_errors"]])


def line(record):
    if record["status"] == "linked":
        return (f"hybrid link {record['sha'][:10]}: linked, {record['files_substituted']} of "
                f"{record['candidate_files']} matching files substituted ({record['functions']} functions), "
                "0 unresolved, 0 duplicate names, 0 blocking size findings")
    return f"hybrid link {record['sha'][:10]}: {record['status']}: {record['reason']}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("fetch")
    s.add_argument("dest")
    s = sub.add_parser("report")
    s.add_argument("out")
    s.add_argument("--revision", required=True)
    s.add_argument("--stage2")
    s.add_argument("--reason")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        try:
            got = fetch(a.dest)
        except Unavailable as error:
            print(f"::warning::{error}")
            return 3
        except Refused as error:
            print(f"::error::{error}")
            return 1
        print(f"link base {REF_TAG}: archive SHA-256 {got['sha256']}, {got['files']} files unpacked, "
              f"{got['manifest_checked']} checked against MANIFEST.sha256")
        return 0
    if not HEX40.fullmatch(a.revision):
        print(f"::error::expected a 40-hex commit for --revision; found {a.revision[:60]!r}")
        return 1
    stage2 = None
    if a.stage2 and Path(a.stage2).is_file():
        try:
            stage2 = json.loads(Path(a.stage2).read_text(encoding="utf-8"))
        except ValueError:
            stage2 = None
    record = report(stage2, a.revision, a.reason)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(line(record))
    if record["status"] == "refused":
        print(f"::warning::hybrid link regression on {a.revision[:10]}: {record['reason']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
