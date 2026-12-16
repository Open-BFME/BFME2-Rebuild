# Build a "BFME2 objects" Program Tree: one fragment per .obj from bfme2_objects.tsv.
# Symbols: run the stock ImportSymbolsScript.py on bfme2_ghidra_symbols.txt.
# @category BFME2
# @runtime PyGhidra
# Works under PyGhidra (CPython 3) and Jython 2.7: no f-strings, no Python-3-only syntax.
import codecs
import hashlib
import os

KIT_META = {}  # @@KIT_META@@

TREE = "BFME2 objects"
NEEDED = ("layout_idx", "object", "tu", "text_ranges", "rdata_ranges", "data_ranges", "bss_ranges")


def ranges(text):
    out = []
    for part in (text or "").split(";"):
        if "-" in part:
            a, b = part.split("-", 1)
            out.append((int(a, 16), int(b, 16)))
    return out


def sha256_file(path):
    h = hashlib.sha256()
    fh = open(path, "rb")
    try:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    finally:
        fh.close()
    return h.hexdigest()


def read_objects(path):
    want = (KIT_META.get("tsv_sha256") or {}).get("bfme2_objects.tsv")
    if want and sha256_file(path) != want:
        raise ValueError("%s does not match the SHA-256 this script was built with" % path)
    fh = codecs.open(path, "r", "utf-8")
    try:
        header = fh.readline().rstrip("\r\n").split("\t")
        for col in NEEDED:
            if col not in header:
                raise ValueError("%s is not a bfme2_objects.tsv (no %s column)" % (path, col))
        rows = []
        for lineno, line in enumerate(fh, 2):
            line = line.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) != len(header):
                raise ValueError("%s:%d: %d fields, expected %d" % (path, lineno, len(parts), len(header)))
            rows.append(dict(zip(header, parts)))
        return rows
    finally:
        fh.close()


def subtract_claimed(a, b, claimed):
    """Return sub-intervals of [a, b) not already claimed, plus any overlap sub-intervals."""
    free, overlap = [(a, b)], []
    for ca, cb in claimed:
        if cb <= a or ca >= b:
            continue
        nxt = []
        for fa, fb in free:
            if cb <= fa or ca >= fb:
                nxt.append((fa, fb))
            else:
                if fa < ca:
                    nxt.append((fa, ca))
                overlap.append((max(fa, ca), min(fb, cb)))
                if fb > cb:
                    nxt.append((cb, fb))
        free = nxt
        if not free:
            break
    return free, overlap


def main():
    want = (KIT_META.get("retail_sha256") or "").lower()
    got = (currentProgram.getExecutableSHA256() or "").lower()
    if want and got != want:
        popup("This program is not retail BFME II 1.06 game.dat (SHA-256 %s); nothing changed." % got)
        return
    rows = read_objects(askFile("bfme2_objects.tsv from the BFME2 kit", "Use").getAbsolutePath())
    listing = currentProgram.getListing()
    if listing.getRootModule(TREE) is not None:
        listing.removeTree(TREE)
    root = listing.createRootModule(TREE)
    conflict_frag = root.createFragment("_overlapping_claims")
    base = currentProgram.getImageBase()
    bands, claimed, made, moved, overlaps, failed = {}, [], 0, 0, 0, 0
    monitor.initialize(len(rows))
    for row in rows:
        if monitor.isCancelled():
            break
        monitor.incrementProgress(1)
        idx = int(row["layout_idx"])
        band = "%04d-%04d" % (idx // 100 * 100, idx // 100 * 100 + 99)
        if band not in bands:
            bands[band] = root.createModule(band)
        name = "%04d %s %s" % (idx, row["object"], os.path.basename(row["tu"] or row["object"]))
        frag = bands[band].createFragment(name)
        made += 1
        for field in NEEDED[3:]:
            for a, b in ranges(row[field]):
                if b <= a:
                    continue
                free, ov = subtract_claimed(a, b, claimed)
                for fa, fb in free:
                    try:
                        frag.move(base.add(fa), base.add(fb - 1))
                        claimed.append((fa, fb))
                        moved += 1
                    except Exception:
                        failed += 1
                for oa, ob in ov:
                    try:
                        conflict_frag.move(base.add(oa), base.add(ob - 1))
                        overlaps += 1
                    except Exception:
                        failed += 1
    print("[BFME2] Program Tree '%s': %d fragments, %d ranges moved, %d overlap intervals routed to _overlapping_claims, %d failed"
          % (TREE, made, moved, overlaps, failed))


main()
