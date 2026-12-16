# Build a "BFME2 objects" Program Tree: one fragment per .obj from bfme2_objects.tsv.
# Symbols: run the stock ImportSymbolsScript.py on bfme2_ghidra_symbols.txt.
# @category BFME2
# @runtime PyGhidra
# Works under PyGhidra (CPython 3) and Jython 2.7: no f-strings, no Python-3-only syntax.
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


def read_objects(path):
    fh = open(path)
    try:
        header = fh.readline().rstrip("\r\n").split("\t")
        for col in NEEDED:
            if col not in header:
                raise ValueError("%s is not a bfme2_objects.tsv (no %s column)" % (path, col))
        rows = []
        for line in fh:
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) == len(header):
                rows.append(dict(zip(header, parts)))
        return rows
    finally:
        fh.close()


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
    base = currentProgram.getImageBase()
    bands, made, moved, failed = {}, 0, 0, 0
    monitor.initialize(len(rows))
    for row in rows:
        monitor.checkCanceled()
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
                try:
                    frag.move(base.add(a), base.add(b - 1))
                    moved += 1
                except Exception:
                    failed += 1
    print("[BFME2] Program Tree '%s': %d fragments, %d ranges moved, %d ranges outside memory"
          % (TREE, made, moved, failed))


main()
