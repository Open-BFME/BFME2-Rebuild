# -*- coding: utf-8 -*-
"""BFME2-Rebuild IDA explorer and opt-in annotator, kit v2.1 (IDA Pro 7.4 - 9.3+).

File -> Script file... -> this file, with bfme2_symbols.tsv, bfme2_objects.tsv
and bfme2_suspects.tsv beside it, on an IDB of the retail BFME II 1.06 game.dat.

Launching it is READ-ONLY. It writes nothing to the database:
  * refuses any input file whose SHA-256 is not the retail 1.06 hash
  * loads the three TSVs into memory
  * opens the "BFME2 Objects" chooser and adds Edit -> BFME2:
      Where am I (Ctrl-Shift-B)   object, neighbours, src and Zero Hour links, suspects
      Next MISSING (Ctrl-Shift-J) next MISSING/PARTIAL function of this .obj
      Assign to .obj... (Ctrl-Shift-O)
                                  assign current item (or range) to an existing or new .obj
      Assign to source file (.cpp / .h)... (Ctrl-Shift-S)
                                  assign current item (or range) to a .cpp or .h path
      Apply Annotations to IDB... opt-in writes, one checkbox per kind
      Mark object start / end, Export findings...

Apply (menu, run_apply() or `idat -S"bfme2_import_ida.py --apply=names,comments"`):
  names      ledger names on dummy-named addresses; names it applied earlier are
             upgraded, names you typed (and FLIRT names) are never touched
  comments   one "[BFME2] ..." block in each non-repeatable comment
  functions  add_func at ledger entry points that IDA has not defined
  folders    /BFME2/text/<band>/NNNN <object> <file> in .text layout order
  banners    anterior .obj banners (library boundaries included)
  types      vtable dword offsets and FieldParse arrays, never past the next
             known symbol or the segment end
  colours    functions by verdict (only default-coloured or kit-coloured ones)

The first Apply records what the database already held (names, prototypes,
function bounds) in the netnode "$ bfme2.kit"; bfme2_export_findings_ida.py
diffs against it so only your own later edits are exported.
"""
from __future__ import print_function

import bisect
import hashlib
import json
import os
import re
import sys
import tempfile
import zlib

try:
    import ida_auto
    import ida_bytes
    import ida_funcs
    import ida_kernwin
    import ida_lines
    import ida_nalt
    import ida_name
    import ida_netnode
    import ida_offset
    import ida_segment
    import ida_typeinf
    import idautils
    import idc
except ImportError:  # outside IDA; the unit tests install fakes first
    ida_auto = None
try:
    import ida_idaapi
except ImportError:
    ida_idaapi = None
try:
    import ida_dirtree
except ImportError:
    ida_dirtree = None
try:
    import ida_undo
except ImportError:
    ida_undo = None

BADADDR = getattr(ida_idaapi, "BADADDR", getattr(idc, "BADADDR", 0xFFFFFFFFFFFFFFFF) if ida_auto is not None else 0xFFFFFFFFFFFFFFFF)

KIT_META = {}  # @@KIT_META@@

# ------------------------------- toggles -----------------------------------
APPLY_PARTIAL_NAMES = True   # real method/data name on a placeholder class or type
BANNER_ASCII = False         # ASCII box characters for old fonts
ALLOW_UNVERIFIED_INPUT = False  # set True only if you intentionally run on a patched/old IDB
LIVE_FETCH = False           # download the newest TSVs from the ida-kit release
KIT_TAG = "ida-kit"          # or "ida-kit-<main12>" to pin a build
MANIFEST_SHA256 = ""         # optional pin of the release manifest.json
# What the Apply dialog pre-ticks. Nothing is written on launch either way.
APPLY_DEFAULTS = {"names": True, "comments": True, "functions": False, "folders": False,
                  "banners": False, "types": False, "colors": False}
# ---------------------------------------------------------------------------

APPLY_KEYS = ("names", "comments", "functions", "folders", "banners", "types", "colors")
NETNODE = "$ bfme2.kit"
STATE_TAG = "k"
STATE_VERSION = 3
DEFCOLOR = 0xFFFFFFFF
FUNC_ROLES = ("owned", "comdat", "initializer", "thunk", "icf_fold", "import_thunk", "terminator")
SYMBOL_COLUMNS = (
    "va", "rva", "section", "size", "kind", "kind_rank", "primary", "apply", "name_class", "source",
    "role", "name", "object", "assignment", "tu_or_path", "raw_object", "owner", "via_code_rva",
    "via_code_object", "layout_idx", "verdict", "pct", "proven", "src", "zh_ref", "look", "fold_group",
    "conf", "fmt", "evidence", "notes",
)
OBJECT_COLUMNS = (
    "layout_idx", "object", "folder", "tu", "path", "lib", "lib_from", "library", "ev", "conf",
    "link_index", "flags", "alt_names", "left_edge", "right_edge", "contradictions", "vetoes",
    "owned_functions", "owned_bytes", "text_rows", "n_verdicts", "PROVEN", "MATCH", "PARTIAL", "MISSING",
    "WRONG", "match_dirty", "retail_profile", "cl_opt", "zh_vote", "prev_obj", "next_obj", "text_ranges",
    "textx_ranges", "rdata_ranges", "data_ranges", "bss_ranges", "xcu_slots",
)
SUSPECT_COLUMNS = ("flag", "object", "va", "rva", "tu_or_path", "detail")
FETCH_FILES = ("bfme2_symbols.tsv", "bfme2_objects.tsv", "bfme2_suspects.tsv")
RELEASE_BASE = "https://github.com/Open-BFME/BFME2-Rebuild/releases/download/"
CAP_MANIFEST = 1 << 20
CAP_TSV = 128 << 20
MAX_NAME = 511
MAX_EXTRA = 400
MAX_VTABLE_SLOTS = 1024
MAX_TABLE_ROWS = 512
KIT_FOLDER_ROOTS = ("/BFME2/text/", "/BFME2/imports/", "/BFME2/unassigned")
UNASSIGNED = "/BFME2/unassigned"
FIELDPARSE_DECL = "struct FieldParse { const char *token; void *parse; const void *userData; int offset; };"

# colours are 0xBBGGRR (light-theme pastels and legible dark-theme tints)
COLORS = {"PROVEN": 0x96E696, "MATCH": 0xCDF5CD, "PARTIAL": 0x82D7FF, "WRONG": 0xAAAAFF}
COLORS_DARK = {"PROVEN": 0x1E3A1E, "MATCH": 0x1A2E1A, "PARTIAL": 0x1A3446, "WRONG": 0x202048}

if BANNER_ASCII:
    BOX_TOP, BOX_MID, BOX_BOT, DOT = "+-", "|", "\\-", "/"
else:
    BOX_TOP, BOX_MID, BOX_BOT, DOT = u"┌─", u"│", u"└─", u"·"
BANNER_TOPS = (u"; ┌─[BFME2]", "; +-[BFME2]")
BANNER_CONT = (u"; │", u"; └─", "; |", "; \\-")
END_TOPS = (u"; └─[BFME2] end ", "; \\-[BFME2] end ")  # v2 end markers, removed on the next banner apply
MARK_PREFIX = "; [BFME2-MARK] "
ASSIGN_PREFIX = "; [BFME2-ASSIGN] "
HEADER_EXTS = (".h", ".hh", ".hpp", ".hxx", ".inl", ".inc")
SOURCE_EXTS = (".cpp", ".c", ".cc", ".cxx", ".m", ".mm", ".asm", ".s")
SOURCE_KIND_CHOICES = (
    ("auto", "Auto (from extension)"),
    ("source", "Translation unit (.cpp / .c)"),
    ("header", "Header inline/template (.h / .hpp)"),
)

_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_HEX8 = re.compile(r"0x[0-9A-F]{8}\Z")
_HEX8_OPT = re.compile(r"(?:0x[0-9A-F]{8})?\Z")
_RANGES = re.compile(r"(?:0x[0-9A-Fa-f]+-0x[0-9A-Fa-f]+;?)*\Z")
_NAME_OK = re.compile(r"[\x21-\x7e]{1,511}\Z")
_OBJ_ID = re.compile(r"[A-Za-z0-9_:.\-]*\Z")
_OBJ_ID_REQ = re.compile(r"[A-Za-z0-9_:.\-]+\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_DIGITS = re.compile(r"\d+\Z")

_UI = {}


class KitError(Exception):
    pass


def log(msg):
    print("[BFME2] " + msg)


def hx(v):
    return "0x%08X" % v


def batch_mode():
    try:
        return bool(ida_kernwin.cvar.batch)
    except Exception:
        return True


def kit_dir():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.getcwd()


def parse_ranges(text):
    out = []
    for part in (text or "").split(";"):
        if "-" in part:
            a, b = part.split("-", 1)
            out.append((int(a, 16), int(b, 16)))
    return out


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------
# IDA comment text: byte-identical copy of export_ida.compose_comment
# --------------------------------------------------------------------------
# BEGIN compose_comment
def _clip(text, limit):
    return text if len(text) <= limit else text[:limit - 3] + "..."


def compose_comment(r, ev, verdict_sha, have_verdicts):
    """The [BFME2] comment lines for one bfme2_symbols.tsv row (TSV string fields only)."""
    parts = ["[BFME2] %s obj=%s" % (r["kind"], r["object"] or "-")]
    if r["layout_idx"]:
        parts.append("#%s" % r["layout_idx"])
    parts.append("tu=%s" % (r["tu_or_path"] or "-"))
    parts.append("ev=%s" % (ev or "-"))
    if r["assignment"] != "assigned_in_repo":
        parts.append("assign=%s" % r["assignment"])
    if r["raw_object"]:
        parts.append("raw=%s" % r["raw_object"])
    if r["owner"] and r["owner"] not in ("row", "direct"):
        parts.append("owner=%s" % r["owner"])
    if r["via_code_rva"]:
        parts.append("via=%s@%s" % (r["via_code_object"] or "?", r["via_code_rva"]))
    if r["kind"] == "code":
        parts.append("role=%s" % r["role"])
        v = r["verdict"]
        if v:
            if v == "MATCH" and r["proven"] == "1":
                v = "MATCH*"
            elif v == "PARTIAL" and r["pct"]:
                v = "PARTIAL %s%%" % r["pct"]
            elif v == "WRONG_REFERENCE":
                v = "WRONG_REF"
            parts.append("ver=%s" % v)
        elif have_verdicts and r["role"] in FUNC_ROLES:
            parts.append("ver=NO_SOURCE")
    line2 = []
    if r["src"]:
        line2.append("src=%s%s" % (r["src"], ("@" + verdict_sha[:7]) if verdict_sha else ""))
    if r["look"]:
        line2.append("look=%s" % r["look"])
    if r["apply"] != "1" and r["name"]:
        line2.append("ledger=%s" % r["name"])
    if r["name_class"] == "partial" and r["apply"] == "1":
        line2.append("name=partial")
    if r["notes"]:
        line2.append(r["notes"])
    if r["evidence"]:
        line2.append("why=%s" % _clip(r["evidence"], 160))
    lines = [" ".join(parts)]
    if line2:
        lines.append("[BFME2] " + " ".join(line2))
    if r["zh_ref"]:
        op, _, loc = r["zh_ref"].partition("=")
        path, _, line = loc.rpartition(":")
        lines.append("[BFME2] %s=%s:%s (Zero Hour comparison pointer only, not proof of identical code)"
                     % (op, path.rsplit("/", 1)[-1], line))
    return [_clip(l.replace("\\", "/"), 600) for l in lines]
# END compose_comment


# --------------------------------------------------------------------------
# Input verification (fail closed by default; MD5/disk fallback for old IDBs)
# --------------------------------------------------------------------------
_MD5 = re.compile(r"[0-9a-f]{32}\Z")


def input_sha256():
    raw = ida_nalt.retrieve_input_file_sha256()
    if not raw:
        return ""
    if isinstance(raw, (bytes, bytearray)):
        if len(raw) == 32:
            return bytes(raw).hex()
        raw = bytes(raw).decode("ascii", "replace")
    raw = raw.strip().lower()
    return raw if _SHA.match(raw) else ""


def input_md5():
    fn = getattr(ida_nalt, "retrieve_input_file_md5", None)
    if fn is None:
        return ""
    raw = fn()
    if not raw:
        return ""
    if isinstance(raw, (bytes, bytearray)):
        if len(raw) == 16:
            return bytes(raw).hex()
        raw = bytes(raw).decode("ascii", "replace")
    raw = raw.strip().lower()
    return raw if _MD5.match(raw) else ""


def verify_input(meta):
    expected = (meta.get("retail_sha256") or "").lower()
    expected_md5 = (meta.get("retail_md5") or "").lower()
    got = input_sha256()
    if expected and got == expected:
        log("verified retail BFME II 1.06 game.dat (SHA-256 %s...)" % got[:12])
        return True
    if not got and expected_md5:
        got_md5 = input_md5()
        if got_md5 == expected_md5:
            log("verified retail BFME II 1.06 game.dat via stored MD5 (%s...)" % got_md5[:12])
            return True
        if got_md5:
            why = "input MD5 %s is not retail 1.06 %s" % (got_md5, expected_md5)
            log("REFUSING: %s. Addresses would be wrong on any other build; nothing was loaded or changed." % why)
            return False
    if not got and expected:
        path_fn = getattr(ida_nalt, "get_input_file_path", None)
        p = path_fn() if path_fn else ""
        if p and os.path.isfile(p):
            try:
                disk_sha = sha256_file(p)
                if disk_sha == expected:
                    log("verified retail BFME II 1.06 game.dat from disk (%s...)" % disk_sha[:12])
                    return True
                why = "on-disk input SHA-256 %s is not retail 1.06 %s" % (disk_sha, expected)
                log("REFUSING: %s. Addresses would be wrong on any other build; nothing was loaded or changed." % why)
                return False
            except OSError:
                pass
    if ALLOW_UNVERIFIED_INPUT:
        log("WARNING: ALLOW_UNVERIFIED_INPUT=True; bypassing retail 1.06 hash gate (got=%s)" % (got or "none"))
        return True
    if not expected:
        why = "the kit carries no retail SHA-256"
    elif not got:
        why = ("IDA does not know this database's input SHA-256/MD5 "
               "(set ALLOW_UNVERIFIED_INPUT = True only if you are sure this is retail 1.06)")
    else:
        why = "input SHA-256 %s is not retail 1.06 %s" % (got, expected)
    log("REFUSING: %s. Addresses would be wrong on any other build; nothing was loaded or changed." % why)
    return False


def _guard_open_db(meta=None):
    """Re-verify the currently open database and refresh base before any action/write."""
    m = meta or _UI.get("meta") or KIT_META
    if not verify_input(m):
        return None
    base = ida_nalt.get_imagebase()
    if _UI:
        _UI["base"] = base
    return base


# --------------------------------------------------------------------------
# TSV loading (exact header, validated fields, control characters stripped)
# --------------------------------------------------------------------------
_CTRL_NOTAB = re.compile(r"[\x00-\x08\x0a-\x1f\x7f]")
_ROW_RX = {}


def row_regex(columns, validators):
    """One anchored regex per TSV line: every validated field, the rest tab-free."""
    key = (tuple(columns), tuple(sorted((c, rx.pattern) for c, rx in validators.items())))
    rx = _ROW_RX.get(key)
    if rx is None:
        parts = ["(?:%s)" % validators[c].pattern[:-2] if c in validators else r"[^\t]*" for c in columns]
        rx = _ROW_RX[key] = re.compile("\t".join(parts) + r"\Z")
    return rx


def read_tsv(path, columns, validators):
    rows = []
    name = os.path.basename(path)
    width = len(columns)
    whole = row_regex(columns, validators).match
    with open(path, "r", encoding="utf-8", newline="") as f:
        header = tuple(f.readline().rstrip("\r\n").split("\t"))
        if header != tuple(columns):
            raise KitError("%s: unexpected header" % name)
        for lineno, line in enumerate(f, 2):
            line = line.rstrip("\r\n")
            if not line:
                continue
            if _CTRL_NOTAB.search(line):
                line = "\t".join(_CTRL.sub(" ", p) for p in line.split("\t"))
            parts = line.split("\t")
            if len(parts) != width:
                raise KitError("%s:%d: %d fields, expected %d" % (name, lineno, len(parts), width))
            if not whole(line):
                for col, rx in validators.items():
                    val = parts[columns.index(col)]
                    if not rx.match(val):
                        raise KitError("%s:%d: bad %s %r" % (name, lineno, col, val[:40]))
                raise KitError("%s:%d: malformed row" % (name, lineno))
            rows.append(dict(zip(columns, parts)))
    return rows


SYMBOL_VALIDATORS = {
    "va": _HEX8, "rva": _HEX8, "size": re.compile(r"\d*\Z"),
    "kind": re.compile(r"(?:code|vtable|data|table|hint)\Z"), "primary": re.compile(r"[01]\Z"),
    "apply": re.compile(r"[01]\Z"), "name_class": re.compile(r"(?:real|partial|placeholder)\Z"),
    "layout_idx": re.compile(r"\d*\Z"), "proven": re.compile(r"[01]\Z"),
    "fmt": re.compile(r"(?:\d*|scan)\Z"), "object": _OBJ_ID, "via_code_object": _OBJ_ID,
    "via_code_rva": _HEX8_OPT, "assignment": re.compile(r"(?:unassigned|provisional|assigned_in_repo)\Z"),
    "zh_ref": re.compile(r"(?:zh!?=[^\t]+:\d+)?\Z"),
}
OBJECT_VALIDATORS = {
    "layout_idx": _DIGITS, "object": _OBJ_ID_REQ,
    "folder": re.compile(r"/BFME2/[^\x00-\x1f]*\Z"), "text_ranges": _RANGES, "rdata_ranges": _RANGES,
    "data_ranges": _RANGES, "bss_ranges": _RANGES, "prev_obj": _OBJ_ID, "next_obj": _OBJ_ID,
    "n_verdicts": _DIGITS, "PROVEN": _DIGITS, "MATCH": _DIGITS, "PARTIAL": _DIGITS, "MISSING": _DIGITS,
    "WRONG": _DIGITS, "match_dirty": _DIGITS, "owned_functions": _DIGITS, "owned_bytes": _DIGITS,
}
SUSPECT_VALIDATORS = {
    "flag": re.compile(r"(?:ZH!=|ZHVOTE|HELD|ALT|OWN!=|CL!=|XCU\?)\Z"), "object": _OBJ_ID,
    "va": _HEX8_OPT, "rva": _HEX8_OPT,
}


class KitData(object):
    def __init__(self, rows, objects, suspects=()):
        self.rows = rows
        self.objects = objects
        self.suspects = list(suspects)
        self.obj = {o["object"]: o for o in objects}
        self.folder_set = {o["folder"]: o["object"] for o in objects}
        self.groups = {}
        self.names_at = {}
        for r in rows:
            if r["apply"] == "1" and (len(r["name"]) > MAX_NAME or not _NAME_OK.match(r["name"]) or "|" in r["name"]):
                r["apply"] = "0"
            rva = int(r["rva"], 16)
            g = self.groups.get(rva)
            if g is None:
                g = self.groups[rva] = [None, None]
            if r["primary"] == "1" and g[0] is None:
                g[0] = r
            if r["apply"] == "1" and g[1] is None:
                g[1] = r
            if r["name"]:
                self.names_at.setdefault(rva, []).append(r)
        for rva, g in self.groups.items():
            if g[0] is None:
                g[0] = self.names_at.get(rva, [None])[0] or next(r for r in rows if int(r["rva"], 16) == rva)
        self.vas = sorted(self.groups)
        self.code = {}
        self.obj_funcs = {}
        for rva in self.vas:
            prim = self.groups[rva][0]
            if prim["kind"] == "code" and prim["role"] in FUNC_ROLES:
                self.code[rva] = prim
                if prim["object"]:
                    self.obj_funcs.setdefault(prim["object"], []).append(rva)
        self.func_rvas = sorted(self.code)
        # every address a formatted vtable / FieldParse array must stop in front of
        self.known_data_eas = sorted({int(r["rva"], 16) for r in rows if r["kind"] != "code"})
        spans = []
        for o in objects:
            for f in ("text_ranges", "rdata_ranges", "data_ranges", "bss_ranges"):
                for a, b in parse_ranges(o[f]):
                    if b > a:
                        spans.append((a, b, o["object"]))
        spans.sort()
        self.spans = spans
        self.span_starts = [a for a, _, _ in spans]
        self.suspects_at, self.suspects_of = {}, {}
        for s in self.suspects:
            if s["rva"]:
                self.suspects_at.setdefault(int(s["rva"], 16), []).append(s)
            if s["object"]:
                self.suspects_of.setdefault(s["object"], []).append(s)

    @classmethod
    def load(cls, paths):
        rows = read_tsv(paths["bfme2_symbols.tsv"], SYMBOL_COLUMNS, SYMBOL_VALIDATORS)
        objects = read_tsv(paths["bfme2_objects.tsv"], OBJECT_COLUMNS, OBJECT_VALIDATORS)
        suspects = read_tsv(paths["bfme2_suspects.tsv"], SUSPECT_COLUMNS, SUSPECT_VALIDATORS) \
            if paths.get("bfme2_suspects.tsv") else []
        return cls(rows, objects, suspects)

    def folder_for(self, row):
        o = self.obj.get(row["object"])
        return o["folder"] if o else UNASSIGNED

    def object_for(self, rva):
        g = self.groups.get(rva)
        if g and g[0]["object"] in self.obj:
            return self.obj[g[0]["object"]]
        i = bisect.bisect_right(self.span_starts, rva) - 1
        while i >= 0:
            a, b, oid = self.spans[i]
            if a <= rva < b:
                return self.obj[oid]
            if rva - a > 0x100000:
                break
            i -= 1
        return None

    def row_for(self, rva):
        if rva in self.groups:
            return self.groups[rva][0]
        i = bisect.bisect_right(self.func_rvas, rva) - 1
        if i >= 0:
            r = self.code[self.func_rvas[i]]
            if rva < self.func_rvas[i] + max(int(r["size"] or 0), 1):
                return r
        return None

    def next_known(self, rva):
        """First known data / vtable / table / hint address above RVA."""
        i = bisect.bisect_right(self.known_data_eas, rva)
        return self.known_data_eas[i] if i < len(self.known_data_eas) else None


# --------------------------------------------------------------------------
# Live fetch (off by default; data only, never code)
# --------------------------------------------------------------------------
def _download(url, cap):
    if not url.startswith("https://"):
        raise KitError("refusing non-HTTPS URL")
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "bfme2-ida-kit"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read(cap + 1)
    if len(data) > cap:
        raise KitError("%s exceeds %d bytes" % (url.rsplit("/", 1)[-1], cap))
    return data


def live_fetch(meta):
    base = RELEASE_BASE + KIT_TAG + "/"
    raw = _download(base + "manifest.json", CAP_MANIFEST)
    if MANIFEST_SHA256 and hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256.strip().lower():
        raise KitError("manifest.json does not match MANIFEST_SHA256")
    man = json.loads(raw.decode("utf-8"))
    if man.get("retail_sha256") != meta.get("retail_sha256"):
        raise KitError("release manifest is for another binary")
    if man.get("kit_version") != meta.get("kit_version"):
        raise KitError("release kit %s does not match this importer (%s)" % (man.get("kit_version"),
                                                                             meta.get("kit_version")))
    files = man.get("files") or {}
    out_dir = tempfile.mkdtemp(prefix="bfme2_kit_")
    paths, shas = {}, {}
    for name in FETCH_FILES:
        want = ((files.get(name) or {}).get("sha256") or "").lower()
        if not _SHA.match(want):
            raise KitError("manifest has no SHA-256 for %s" % name)
        data = _download(base + name, CAP_TSV)
        if hashlib.sha256(data).hexdigest() != want:
            raise KitError("%s does not match the manifest" % name)
        path = os.path.join(out_dir, name)
        with open(path, "wb") as f:
            f.write(data)
        paths[name] = path
        shas[name] = want
    new = dict(meta)
    for key in ("map_snapshot", "verdict_sha", "main_sha"):
        val = man.get(key) or ""
        if re.match(r"[0-9a-f]{0,64}\Z", val):
            new[key] = val
    new["tsv_sha256"] = shas
    log("live fetch: %s (main %s, verdicts %s)" % (KIT_TAG, new.get("main_sha", "")[:12], new.get("verdict_sha", "")[:12]))
    return paths, new


def local_paths(meta):
    d = kit_dir()
    paths = {n: os.path.join(d, n) for n in FETCH_FILES}
    for n, p in list(paths.items()):
        if not os.path.isfile(p):
            if batch_mode():
                raise KitError("missing %s next to the importer" % n)
            picked = ida_kernwin.ask_file(False, "*.tsv", "Select %s" % n)
            if not picked or not os.path.isfile(picked):
                raise KitError("missing %s" % n)
            paths[n] = picked
    want = meta.get("tsv_sha256") or {}
    for n, p in paths.items():
        if want.get(n) and sha256_file(p) != want[n]:
            raise KitError("%s is not the file this importer was built with (TSV/importer mismatch)" % n)
    return paths


def load_kit(meta):
    paths = None
    if LIVE_FETCH:
        try:
            paths, meta = live_fetch(meta)
        except Exception as exc:
            log("LIVE FETCH FAILED (%s); using the local kit files" % (exc,))
    if paths is None:
        paths = local_paths(meta)
    return KitData.load(paths), meta


# --------------------------------------------------------------------------
# Provenance netnode (only Apply, marks and the findings export touch it)
# --------------------------------------------------------------------------
class State(object):
    def __init__(self, data=None):
        base = {"v": STATE_VERSION, "meta": {}, "ea": {}, "folders": {}, "types": {},
                "marks": [], "assignments": {}, "bounds": [], "banners": [], "ends": []}
        if data:
            base.update(data)
        if not isinstance(base.get("assignments"), dict):
            base["assignments"] = {}
        if isinstance(base.get("pre_user"), list):
            base["pre_user"] = {k: "" for k in base["pre_user"]}
        self.data = base

    @classmethod
    def load(cls, create=False):
        nn = ida_netnode.netnode(NETNODE, 0, bool(create))
        blob = nn.getblob(0, STATE_TAG)
        if blob:
            try:
                return cls(json.loads(zlib.decompress(blob).decode("utf-8")))
            except Exception as exc:
                log("WARNING: unreadable kit state (%s); starting fresh" % exc)
        return cls()

    def save(self):
        self.data["v"] = STATE_VERSION
        raw = zlib.compress(json.dumps(self.data, sort_keys=True, separators=(",", ":")).encode("utf-8"), 9)
        nn = ida_netnode.netnode(NETNODE, 0, True)
        nn.delblob(0, STATE_TAG)
        nn.setblob(raw, 0, STATE_TAG)

    def rec(self, rva):
        return self.data["ea"].setdefault(hx(rva), {})

    @property
    def first_run(self):
        return not self.data["meta"].get("snapshotted") and not self.data["meta"].get("runs")


class Counts(dict):
    def bump(self, key, n=1):
        self[key] = self.get(key, 0) + n


class Progress(object):
    def __init__(self):
        self.on = not batch_mode()
        self.cancelled = False
        if self.on:
            ida_kernwin.show_wait_box("BFME2: preparing")

    def step(self, text):
        if self.on:
            ida_kernwin.replace_wait_box("BFME2: " + text)
        log(text)

    def check(self):
        if self.on and not self.cancelled and ida_kernwin.user_cancelled():
            self.cancelled = True
        return self.cancelled

    def close(self):
        if self.on:
            ida_kernwin.hide_wait_box()


# --------------------------------------------------------------------------
# IDA helpers
# --------------------------------------------------------------------------
def is_user_name(ea):
    return bool(ida_bytes.has_user_name(ida_bytes.get_full_flags(ea)))


def is_lib_func(ea):
    fn = ida_funcs.get_func(ea)
    return bool(fn and fn.start_ea == ea and (fn.flags & ida_funcs.FUNC_LIB))


def proto_hash(ea):
    # Hash the name-free type string when available so renaming does not fake a prototype edit.
    get_type = getattr(idc, "get_type", None)
    decl = (get_type(ea) if get_type else None) or ida_typeinf.print_type(ea, ida_typeinf.PRTYPE_1LINE) or ""
    return hashlib.sha1(decl.encode("utf-8")).hexdigest()[:16]


_KIT_CMT_MARKERS = (" obj=", " src=", " ledger=", " why=", " table=", " hint=", " +0x", " zh=", " zh!=",
                    " look=", " name=", " aka=", " alias", " shadowed-by=", " class=", " dup-name-of=",
                    " icf-dup-of=", " grade=", " named-from=")


def is_kit_line(line):
    if line == "[BFME2]":
        return True
    if not line.startswith("[BFME2] "):
        return False
    return any(m in line for m in _KIT_CMT_MARKERS) or line.startswith(
        ("[BFME2] code ", "[BFME2] vtable ", "[BFME2] data ", "[BFME2] table ", "[BFME2] hint "))


def merge_block(old, lines):
    keep = [l for l in (old or "").split("\n") if not is_kit_line(l)] if old else []
    while keep and not keep[-1].strip():
        keep.pop()
    return "\n".join(keep + list(lines))


def strip_block(old):
    return "\n".join(l for l in (old or "").split("\n") if not is_kit_line(l)).strip("\n")


def read_extra(ea, base_idx):
    out = []
    for i in range(MAX_EXTRA):
        s = ida_lines.get_extra_cmt(ea, base_idx + i)
        if not isinstance(s, str):
            break
        out.append(s)
    return out


def write_extra(ea, base_idx, old, new):
    if old == new:
        return False
    for i, line in enumerate(new):
        ida_lines.update_extra_cmt(ea, base_idx + i, line)
    for i in reversed(range(len(new), len(old))):
        ida_lines.del_extra_cmt(ea, base_idx + i)
    return True


def split_kit_lines(lines, tops, conts):
    """Return (user_lines, insert_pos) with every kit-owned block removed."""
    user, pos, in_block = [], None, False
    for line in lines:
        if line.startswith(tops):
            in_block = True
            if pos is None:
                pos = len(user)
            continue
        if in_block and conts and line.startswith(conts):
            continue
        in_block = False
        user.append(line)
    return user, (len(user) if pos is None else pos)


def extra_api_ok(probe_ea):
    try:
        val = ida_lines.get_extra_cmt(probe_ea, ida_lines.E_PREV)
    except Exception:
        return False
    return val is None or isinstance(val, str)


def dt_parent(dt, ea):
    if hasattr(dt, "find_entry") and hasattr(dt, "get_parent_cursor"):
        cur = dt.find_entry(ida_dirtree.direntry_t(ea, False))
        if not cur.valid():
            return None
        return dt.get_abspath(dt.get_parent_cursor(cur)) or "/"
    name = ida_funcs.get_func_name(ea)
    return "/" if name and dt.isfile("/" + name) else None


def dt_mkdirs(dt, path, made):
    cur = ""
    for part in [p for p in path.split("/") if p]:
        cur += "/" + part
        if cur in made:
            continue
        rc = dt.mkdir(cur)
        if rc not in (ida_dirtree.DTE_OK, ida_dirtree.DTE_ALREADY_EXISTS):
            return rc
        made.add(cur)
    return ida_dirtree.DTE_OK


def dt_move(dt, eas, dest):
    """Move function entries into dest; returns the set of EAs that moved."""
    if hasattr(dt, "bulk_move") and hasattr(ida_dirtree, "dirtree_cursor_vec_t"):
        vec = ida_dirtree.dirtree_cursor_vec_t()
        order = []
        for ea in eas:
            cur = dt.find_entry(ida_dirtree.direntry_t(ea, False))
            if cur.valid():
                vec.push_back(cur)
                order.append(ea)
        errs = ida_dirtree.dirtree_bulk_results_t() if hasattr(ida_dirtree, "dirtree_bulk_results_t") else None
        rc = dt.bulk_move(vec, dest, -1, None, errs)
        failed = set()
        if errs is not None:
            for e in errs:
                if 0 <= e.idx < len(order):
                    failed.add(order[e.idx])
        if rc not in (ida_dirtree.DTE_OK,) and (errs is None or len(errs) == 0):
            return set()
        return set(order) - failed
    moved = set()
    for ea in eas:
        cur = dt.find_entry(ida_dirtree.direntry_t(ea, False)) if hasattr(dt, "find_entry") else None
        if cur is not None and cur.valid():
            src = dt.get_abspath(cur)
            name = dt.get_entry_name(dt.resolve_cursor(cur))
        else:
            name = ida_funcs.get_func_name(ea)
            src = "/" + name
        if dt.rename(src, dest + "/" + name) == ida_dirtree.DTE_OK:
            moved.add(ea)
    return moved


def type_exists(name):
    try:
        tif = ida_typeinf.tinfo_t()
        return bool(tif.get_named_type(None, name))
    except Exception:
        return False


def local_type_hashes():
    out = {}
    try:
        limit = ida_typeinf.get_ordinal_limit(None)
    except AttributeError:
        limit = ida_typeinf.get_ordinal_qty(None) + 1
    for o in range(1, limit):
        name = ida_typeinf.get_numbered_type_name(None, o)
        if not name:
            continue
        decl = idc.print_decls(str(o), 0) or ""
        out[name] = hashlib.sha1(decl.encode("utf-8")).hexdigest()
    return out


def type_size(name):
    try:
        tif = ida_typeinf.tinfo_t()
        if not tif.get_named_type(None, name):
            return None
        sz = tif.get_size()
        return int(sz) if sz is not None and sz > 0 and sz != BADADDR else None
    except Exception:
        return None


def _is_dark_theme():
    if batch_mode():
        return False
    for mod in ("PySide6.QtWidgets", "PyQt5.QtWidgets"):
        try:
            qapp = __import__(mod, fromlist=["QApplication"]).QApplication.instance()
            if qapp is not None:
                return qapp.palette().window().color().lightness() < 128
        except Exception:
            continue
    return False


def verdict_color(row, palette=None):
    pal = palette or COLORS
    v = row["verdict"]
    if v == "MATCH":
        return pal["PROVEN"] if row["proven"] == "1" else pal["MATCH"]
    if v == "PARTIAL":
        return pal["PARTIAL"]
    if v in ("WRONG_REFERENCE", "MISNAMED"):
        return pal["WRONG"]
    return None


def span_limit(kit, base, ea, rva):
    """End EA a formatted item at EA may reach: the next known data address, interior user item, or segment end."""
    seg = ida_segment.getseg(ea)
    limit = seg.end_ea if seg is not None else ea
    nxt = kit.next_known(rva)
    if nxt is not None:
        limit = min(limit, base + nxt)
    next_head = getattr(ida_bytes, "next_head", None)
    if next_head is not None and limit > ea + 1:
        h = next_head(ea, limit)
        while h != BADADDR and h < limit:
            if is_user_name(h) or ida_nalt.is_userti(h):
                limit = h
                break
            nh = next_head(h, limit)
            if nh <= h:
                break
            h = nh
    return limit


def _valid_fieldparse_entry(token_ptr, parse_fn):
    """True when (token_ptr, parse_fn) looks like a genuine non-terminator SAGE FieldParse row."""
    seg_t = ida_segment.getseg(token_ptr)
    if seg_t is None:
        return False
    perm_t = getattr(seg_t, "perm", 0)
    if (perm_t and (perm_t & getattr(ida_segment, "SEGPERM_EXEC", 1))) or getattr(seg_t, "type", None) == ida_segment.SEG_CODE:
        return False
    get_byte = getattr(ida_bytes, "get_byte", None)
    if get_byte is not None:
        b0 = get_byte(token_ptr)
        if not (0x20 <= b0 <= 0x7E):
            return False
    if parse_fn != 0:
        seg_f = ida_segment.getseg(parse_fn)
        if seg_f is None:
            return False
        perm_f = getattr(seg_f, "perm", 0)
        is_code = (getattr(seg_f, "type", None) == ida_segment.SEG_CODE or
                   bool(perm_f & getattr(ida_segment, "SEGPERM_EXEC", 1)))
        if not is_code:
            return False
    return True


# --------------------------------------------------------------------------
# Apply phases
# --------------------------------------------------------------------------
def phase_snapshot(st, base):
    """What the database held before the kit wrote anything (the findings export skips it)."""
    names, protos, bounds = {}, {}, {}
    for ea, name in idautils.Names():
        if ea >= base:
            names[hx(ea - base)] = name
    for fea in idautils.Functions():
        if fea < base:
            continue
        key = hx(fea - base)
        fn = ida_funcs.get_func(fea)
        if fn is not None:
            bounds[key] = [fn.start_ea - base, fn.end_ea - base]
        if ida_nalt.is_userti(fea):
            protos[key] = proto_hash(fea)
    st.data["pre_names"], st.data["pre_protos"], st.data["pre_bounds"] = names, protos, bounds
    st.data["meta"]["snapshotted"] = True


def phase_post_snapshot(kit, st, base, named, update_bounds):
    """Prototypes IDA derived from names the kit set, bounds after the kit's own analysis."""
    pre_protos = st.data.get("pre_protos") or {}
    for rva in named:
        ea = base + rva
        key = hx(rva)
        fn = ida_funcs.get_func(ea)
        if fn is not None and fn.start_ea == ea and ida_nalt.is_userti(ea):
            cur_pt = proto_hash(ea)
            rec = st.rec(rva)
            # Only snapshot kit-derived prototype if user has not already set a custom prototype.
            if "pt" not in rec and key not in pre_protos:
                rec["pt"] = cur_pt
    for rva in kit.func_rvas:
        ea = base + rva
        fn = ida_funcs.get_func(ea)
        rec = st.data["ea"].get(hx(rva))
        if fn is not None and fn.start_ea == ea and rec is not None and "fb" not in rec:
            rec["fb"] = [fn.start_ea - base, fn.end_ea - base]
    if update_bounds:
        pre = st.data.get("pre_bounds") or {}
        post = dict(st.data.get("post_bounds") or {})
        for fea in idautils.Functions():
            if fea < base:
                continue
            fn = ida_funcs.get_func(fea)
            key = hx(fea - base)
            now = [fn.start_ea - base, fn.end_ea - base]
            if pre.get(key) != now and key not in post:
                post[key] = now
        st.data["post_bounds"] = post


def phase_functions(kit, st, base, counts, prog, create):
    bounds = []
    for i, rva in enumerate(kit.func_rvas):
        if i % 2000 == 0 and prog.check():
            return
        row = kit.code[rva]
        ea = base + rva
        size = int(row["size"] or 0)
        seg = ida_segment.getseg(ea)
        if seg is None:
            counts.bump("out_of_segment")
            continue
        fn = ida_funcs.get_func(ea)
        if fn is None and create and seg.type == ida_segment.SEG_CODE:
            ok = bool(size) and ida_funcs.add_func(ea, ea + size)
            if not ok:
                ok = ida_funcs.add_func(ea)
            counts.bump("funcs_created" if ok else "funcs_create_failed")
            fn = ida_funcs.get_func(ea)
        if fn is None:
            continue
        st.rec(rva)["s"] = size
        if fn.start_ea != ea:
            counts.bump("bounds_start_mismatch")
            bounds.append({"rva": hx(rva), "kind": "start", "ida_start": hx(fn.start_ea - base),
                           "ida_end": hx(fn.end_ea - base), "object": row["object"]})
        elif size and fn.end_ea != ea + size:
            counts.bump("bounds_end_mismatch")
            bounds.append({"rva": hx(rva), "kind": "end", "ida_start": hx(fn.start_ea - base),
                           "ida_end": hx(fn.end_ea - base), "ledger_end": hx(rva + size), "object": row["object"]})
    st.data["bounds"] = bounds


def phase_names(kit, st, base, counts, prog, failures, named):
    flags = ida_name.SN_NOWARN | ida_name.SN_NOCHECK
    for i, rva in enumerate(kit.vas):
        if i % 5000 == 0 and prog.check():
            return
        prim, winner = kit.groups[rva]
        ea = base + rva
        if ida_segment.getseg(ea) is None:
            continue
        want = ""
        if winner and (winner["name_class"] != "partial" or APPLY_PARTIAL_NAMES):
            want = winner["name"]
        rec = st.rec(rva)
        prev = rec.get("n", "")
        cur = ida_name.get_name(ea) or ""
        rec["l"] = (winner or prim)["name"]
        rec["k"] = prim["kind"]
        if prim["object"]:
            rec["o"] = prim["object"]
        user = is_user_name(ea)
        # Never steal ownership of a pre-existing user/library name that happens to match `want`.
        if want and cur == want:
            if prev and cur == prev:
                counts.bump("names_already")
            elif not user:
                rec["n"] = cur
                counts.bump("names_already")
            else:
                if "u" not in rec:
                    rec["u"] = cur
                counts.bump("names_user_kept")
            continue
        if want and prev and cur == prev and rec.get("rw") == want:
            # Previously written and sanitized by IDA (e.g. '-' -> '_') for the exact same ledger name.
            counts.bump("names_already")
            continue
        if not want:
            if prev and user and cur == prev:
                if ida_name.set_name(ea, "", ida_name.SN_NOWARN):
                    rec["n"] = ""
                    rec.pop("rw", None)
                    counts.bump("names_withdrawn")
            continue
        if not user:
            action = "names_applied"
        elif prev and cur == prev:
            action = "names_upgraded"
        elif is_lib_func(ea):
            counts.bump("names_flirt_kept")
            continue
        else:
            counts.bump("names_user_kept")
            if not prev and "u" not in rec:
                rec["u"] = cur
            continue
        if ida_name.set_name(ea, want, flags):
            actual = ida_name.get_name(ea) or want
            rec["n"] = actual
            if actual != want:
                rec["rw"] = want
            else:
                rec.pop("rw", None)
            named.append(rva)
            counts.bump(action)
            counts.bump("named_" + winner["kind"])
        else:
            counts.bump("names_failed")
            if len(failures) < 25:
                failures.append("%s %s" % (hx(rva), want[:80]))


def build_blocks(kit, meta):
    blocks = {}
    vsha = meta.get("verdict_sha") or ""
    for rva in kit.vas:
        prim = kit.groups[rva][0]
        ev = (kit.obj.get(prim["object"]) or {}).get("ev", "")
        blocks[rva] = compose_comment(prim, ev, vsha, bool(vsha))
    return blocks


def phase_vtables(kit, st, base, counts, blocks):
    for rva in kit.vas:
        prim = kit.groups[rva][0]
        if prim["kind"] != "vtable" or not prim["fmt"].isdigit():
            continue
        ea = base + rva
        if ida_segment.getseg(ea) is None:
            continue
        rec = st.rec(rva)
        if ida_nalt.is_userti(ea) and not rec.get("t"):
            counts.bump("vtables_user_typed_kept")
            continue
        want = min(int(prim["fmt"]), MAX_VTABLE_SLOTS)
        slots = min(want, max(0, (span_limit(kit, base, ea, rva) - ea) // 4))
        if slots < want:
            counts.bump("vtables_capped")
        if slots <= 0:
            continue
        already = (rec.get("t") == "vtable:%d" % slots)
        ok_all = True
        for i in range(slots):
            a = ea + 4 * i
            if not already:
                if ida_bytes.create_dword(a, 4, True):
                    ida_offset.op_plain_offset(a, 0, 0)
                else:
                    ok_all = False
            if blocks is not None:
                blocks.setdefault(rva + 4 * i, []).append("[BFME2] +0x%02X slot %d" % (4 * i, i))
        if already:
            counts.bump("vtables_unchanged")
        elif ok_all:
            rec["t"] = "vtable:%d" % slots
            counts.bump("vtables_formatted")
        else:
            counts.bump("vtables_failed")


def phase_comments(kit, st, base, counts, blocks, prog):
    for i, rva in enumerate(sorted(blocks)):
        if i % 5000 == 0 and prog.check():
            return
        ea = base + rva
        if ida_segment.getseg(ea) is None:
            continue
        lines = blocks[rva]
        fn = ida_funcs.get_func(ea)
        prim = kit.groups.get(rva, [None])[0]
        is_func = bool(fn and fn.start_ea == ea and prim and prim["kind"] == "code" and prim["role"] in FUNC_ROLES)
        if is_func:
            get = lambda rep: ida_funcs.get_func_cmt(fn, rep)
            put = lambda text, rep: ida_funcs.set_func_cmt(fn, text, rep)
        else:
            get = lambda rep: ida_bytes.get_cmt(ea, rep)
            put = lambda text, rep: ida_bytes.set_cmt(ea, text, rep)
        old = get(False) or ""
        new = merge_block(old, lines)
        if new != old:
            put(new, False)
            counts.bump("comments_written")
        else:
            counts.bump("comments_unchanged")
        rold = get(True) or ""
        if "[BFME2]" in rold:
            rnew = strip_block(rold)
            if rnew != rold:
                put(rnew, True)
                counts.bump("v1_repeatable_cleaned")
        st.rec(rva)["c"] = hashlib.sha1("\n".join(lines).encode("utf-8")).hexdigest()[:12]


def phase_colors(kit, st, base, counts):
    pal = COLORS_DARK if _is_dark_theme() else COLORS
    for rva in kit.func_rvas:
        ea = base + rva
        fn = ida_funcs.get_func(ea)
        if fn is None or fn.start_ea != ea:
            continue
        rec = st.rec(rva)
        want = verdict_color(kit.code[rva], pal)
        cur = fn.color
        prev = rec.get("col")
        if cur != DEFCOLOR and cur != prev:
            counts.bump("colors_user_kept")
            continue
        target = DEFCOLOR if want is None else want
        if cur != target:
            fn.color = target
            ida_funcs.update_func(fn)
            counts.bump("colors_set" if want is not None else "colors_cleared")
        if want is None:
            rec.pop("col", None)
        else:
            rec["col"] = want


def phase_folders(kit, st, base, counts, prog):
    if ida_dirtree is None:
        log("folders: this IDA has no ida_dirtree; skipped")
        return
    dt = ida_dirtree.get_std_dirtree(ida_dirtree.DIRTREE_FUNCS)
    if dt is None:
        return
    moves = {}
    for i, rva in enumerate(kit.func_rvas):
        if i % 5000 == 0 and prog.check():
            return
        ea = base + rva
        fn = ida_funcs.get_func(ea)
        if fn is None or fn.start_ea != ea:
            continue
        row = kit.code[rva]
        user_assign = (st.data.get("assignments") or {}).get(hx(rva)) or {}
        if user_assign.get("object") and user_assign["object"] in kit.obj:
            dest = kit.obj[user_assign["object"]]["folder"]
        else:
            dest = kit.folder_for(row)
        rec = st.rec(rva)
        parent = dt_parent(dt, ea)
        if parent is None:
            counts.bump("folders_entry_missing")
            continue
        if parent == dest:
            rec["f"] = dest
            counts.bump("folders_already")
            continue
        if user_assign.get("object") and user_assign["object"] not in kit.obj:
            counts.bump("folders_user_kept")
            continue
        prev = rec.get("f")
        legacy = parent.startswith("/BFME2") and not parent.startswith(KIT_FOLDER_ROOTS)
        stale = prev is None and (parent in kit.folder_set or parent == UNASSIGNED)
        if parent == "/" or parent == prev or legacy or stale:
            moves.setdefault(dest, []).append(ea)
        else:
            counts.bump("folders_user_kept")
    made = set()
    for dest in sorted(moves):
        rc = dt_mkdirs(dt, dest, made)
        if rc != ida_dirtree.DTE_OK:
            log("folders: stopped at %s: %s" % (dest, ida_dirtree.dirtree_t.errstr(rc)))
            counts.bump("folders_mkdir_failed")
            break
        moved = dt_move(dt, moves[dest], dest)
        for ea in moved:
            st.rec(ea - base)["f"] = dest
        counts.bump("folders_moved", len(moved))
        if len(moves[dest]) != len(moved):
            counts.bump("folders_move_failed", len(moves[dest]) - len(moved))
    st.data["folders"] = {o["folder"]: o["object"] for o in kit.objects
                          if o["folder"].startswith("/BFME2/text/")}


def banner_lines(o, section, a, b, base, n_objects, meta, first):
    vsha = (meta.get("verdict_sha") or "")[:7]
    tu = o["tu"] or o["path"] or "-"
    lines = [u"; %s[BFME2] OBJ %s/%d  %s  %s  (%s)" % (BOX_TOP, o["layout_idx"], n_objects, o["object"], tu, section)]
    if first and o["lib_from"]:
        lines.append(u"; %s == library boundary: %s -> %s ==" % (BOX_MID, o["lib_from"], o["lib"]))
    lines += [
        u"; %s lib=%s ev=%s conf=%s link=%s  %s 0x%08X-0x%08X (%s fn, %s B)" % (
            BOX_MID, o["lib"] or "-", o["ev"] or "-", o["conf"] or "-", o["link_index"] or "-", section,
            base + a, base + b, o["owned_functions"], o["owned_bytes"]),
        u"; %s verdicts%s: %s PROVEN %s %s MATCH %s %s PARTIAL %s %s MISSING %s %s WRONG %s %s dirty MATCH" % (
            BOX_MID, ("@" + vsha) if vsha else "", o["PROVEN"], DOT, o["MATCH"], DOT, o["PARTIAL"], DOT,
            o["MISSING"], DOT, o["WRONG"], DOT, o["match_dirty"]),
    ]
    if o["flags"]:
        lines.append(u"; %s flags=%s%s" % (BOX_MID, o["flags"], ("  zh vote: " + o["zh_vote"]) if o["zh_vote"] else ""))
    if o["alt_names"]:
        lines.append(u"; %s alt=%s" % (BOX_MID, o["alt_names"]))
    lines.append(u"; %s left=%s  right=%s" % (BOX_MID, o["left_edge"] or "-", o["right_edge"] or "-"))
    if o["contradictions"] or o["vetoes"]:
        lines.append(u"; %s contradictions=%s  vetoes=%s" % (BOX_MID, o["contradictions"] or "-", o["vetoes"] or "-"))
    lines.append(u"; %s prev: %s   next: %s   (every extent is a hypothesis)" % (
        BOX_BOT, o["prev_obj"] or "-", o["next_obj"] or "-"))
    return lines


def phase_banners(kit, st, base, counts, meta, prog):
    probe = base + (kit.spans[0][0] if kit.spans else 0)
    if not extra_api_ok(probe):
        log("banners: ida_lines.get_extra_cmt does not return text in this IDA; skipped")
        return
    starts = {}
    sections = ((".text", "text_ranges"), (".rdata", "rdata_ranges"), (".data", "data_ranges"), (".bss", "bss_ranges"))
    for o in kit.objects:
        first = True
        for section, field in sections:
            for a, b in parse_ranges(o[field]):
                ea = base + a
                if ida_segment.getseg(ea) is None:
                    continue
                starts.setdefault(ea, []).extend(banner_lines(o, section, a, b, base, len(kit.objects), meta, first))
                first = False
    old_starts = {int(k, 16) + base for k in st.data.get("banners", [])}
    old_ends = {int(k, 16) + base for k in st.data.get("ends", [])}
    for i, ea in enumerate(sorted(set(starts) | old_starts)):
        if i % 2000 == 0 and prog.check():
            return
        old = read_extra(ea, ida_lines.E_PREV)
        user, pos = split_kit_lines(old, BANNER_TOPS, BANNER_CONT)
        new = user[:pos] + starts.get(ea, []) + user[pos:]
        counts.bump("banners_written" if write_extra(ea, ida_lines.E_PREV, old, new) else "banners_unchanged")
    for ea in sorted(old_ends):
        old = read_extra(ea, ida_lines.E_NEXT)
        user, _pos = split_kit_lines(old, END_TOPS, ())
        if write_extra(ea, ida_lines.E_NEXT, old, user):
            counts.bump("v2_end_markers_removed")
    st.data["banners"] = sorted(hx(ea - base) for ea in starts)
    st.data["ends"] = []


def phase_fieldparse(kit, st, base, counts):
    tables = [r for r in kit.rows if r["kind"] == "table"]
    if not tables:
        return
    if not type_exists("FieldParse"):
        if idc.parse_decls(FIELDPARSE_DECL, idc.PT_SILENT) != 0:
            log("FieldParse: could not create the local type; tables skipped")
            return
        counts.bump("fieldparse_type_created")
    fp_sz = type_size("FieldParse")
    if fp_sz is not None and fp_sz != 16:
        log("FieldParse: existing local type is %d bytes (expected 16); tables skipped" % fp_sz)
        counts.bump("tables_skipped_bad_type_size")
        return
    for r in sorted(tables, key=lambda r: r["rva"]):
        rva = int(r["rva"], 16)
        ea = base + rva
        if ida_segment.getseg(ea) is None:
            continue
        rec = st.rec(rva)
        if ida_nalt.is_userti(ea) and not rec.get("t"):
            counts.bump("tables_user_typed_kept")
            continue
        cap = min(MAX_TABLE_ROWS, max(0, (span_limit(kit, base, ea, rva) - ea) // 16))
        if r["fmt"].isdigit() and int(r["fmt"]) >= 2:
            n = int(r["fmt"])
            if n > cap:
                counts.bump("tables_capped")
                n = cap
        else:
            n = 0
            for i in range(cap):
                tok = ida_bytes.get_dword(ea + 16 * i)
                if tok == 0:
                    n = i + 1
                    break
                pfn = ida_bytes.get_dword(ea + 16 * i + 4)
                if not _valid_fieldparse_entry(tok, pfn):
                    counts.bump("tables_invalid_entry")
                    n = 0
                    break
        if n <= 0:
            counts.bump("tables_unsized")
            continue
        if rec.get("t") == "FieldParse[%d]" % n:
            counts.bump("tables_unchanged")
            continue
        ida_bytes.del_items(ea, 0, 16 * n)
        if idc.SetType(ea, "FieldParse bfme2_table[%d];" % n):
            rec["t"] = "FieldParse[%d]" % n
            counts.bump("tables_formatted")
        else:
            counts.bump("tables_failed")


def apply_annotations(apply_names=True, apply_comments=True, apply_functions=False, apply_folders=False,
                      apply_banners=False, apply_types=False, apply_colors=False, kit=None, meta=None, base=None):
    """Write the selected annotations to the IDB (each kind is opt-in). Returns the counts."""
    kit = kit or _UI.get("kit")
    meta = dict(meta or _UI.get("meta") or KIT_META)
    if kit is None:
        raise KitError("no kit loaded: run the explorer (main) or run_apply() first")
    if meta.get("retail_sha256") and not verify_input(meta):
        return None
    base = ida_nalt.get_imagebase() if base is None else base
    if _UI:
        _UI["base"] = base
    opts = {"names": apply_names, "comments": apply_comments, "functions": apply_functions,
            "folders": apply_folders, "banners": apply_banners, "types": apply_types, "colors": apply_colors}
    st = State.load(create=True)
    first = st.first_run
    counts = Counts()
    failures, named = [], []
    prog = Progress()
    touched = False
    try:
        # Only wait on initial auto-analysis if IDA has not finished yet; never block re-runs
        # on background type propagation queued by earlier MSVC-mangled renames (P0).
        if first and not getattr(ida_auto, "auto_is_ok", lambda: True)():
            prog.step("waiting for initial auto-analysis")
            ida_auto.auto_wait()
        if ida_undo is not None:
            try:
                ida_undo.create_undo_point("bfme2_import", "BFME2 kit apply")
            except TypeError:
                ida_undo.create_undo_point(b"bfme2_import")
        if first:
            prog.step("recording names, prototypes and bounds that predate the kit")
            phase_snapshot(st, base)
            st.data["types"] = local_type_hashes()
            touched = True
        prog.step("functions (%d ledger entry points)" % len(kit.func_rvas))
        phase_functions(kit, st, base, counts, prog, bool(apply_functions))
        touched = True
        if apply_functions and counts.get("funcs_created", 0) > 0:
            prog.step("waiting for newly created functions")
            ida_auto.auto_wait()
        if apply_names and not prog.check():
            prog.step("names (%d addresses)" % len(kit.vas))
            phase_names(kit, st, base, counts, prog, failures, named)
        blocks = build_blocks(kit, meta) if apply_comments else None
        if apply_types and not prog.check():
            prog.step("vtables")
            phase_vtables(kit, st, base, counts, blocks)
        if apply_comments and not prog.check():
            prog.step("comments")
            phase_comments(kit, st, base, counts, blocks, prog)
        if apply_colors and not prog.check():
            prog.step("colours")
            phase_colors(kit, st, base, counts)
        if apply_folders and not prog.check():
            prog.step("folders")
            phase_folders(kit, st, base, counts, prog)
        if apply_banners and not prog.check():
            prog.step("banners")
            phase_banners(kit, st, base, counts, meta, prog)
        if apply_types and not prog.check():
            prog.step("FieldParse tables")
            phase_fieldparse(kit, st, base, counts)
        phase_post_snapshot(kit, st, base, named, first or bool(apply_functions))
        if counts.get("fieldparse_type_created"):
            cur = local_type_hashes()
            if "FieldParse" in cur:
                st.data["types"]["FieldParse"] = cur["FieldParse"]
        m = st.data["meta"]
        m.update({k: meta.get(k, "") for k in ("kit_version", "map_snapshot", "verdict_sha", "retail_sha256", "main_sha")})
        m["tsv_sha256"] = meta.get("tsv_sha256") or {}
        m["runs"] = int(m.get("runs") or 0) + 1
        m["applied"] = sorted(set(m.get("applied") or []) | {k for k, v in opts.items() if v})
    finally:
        if touched:
            st.save()
        prog.close()
    if prog.cancelled:
        log("cancelled; the work done so far is recorded and the next run continues it")
    log("=== apply summary (%s) ===" % ", ".join(k for k in APPLY_KEYS if opts[k]))
    for key in sorted(counts):
        log("  %-28s %d" % (key, counts[key]))
    if st.data["bounds"]:
        log("  IDA disagrees with %d ledger function bounds (first: %s)" % (
            len(st.data["bounds"]), ", ".join(b["rva"] for b in st.data["bounds"][:5])))
    for f in failures:
        log("  set_name failed: " + f)
    return counts


def run_apply(**opts):
    """Verify, load and apply in one call (batch/headless). Keywords as apply_annotations()."""
    meta = dict(KIT_META)
    if not meta.get("retail_sha256") or not verify_input(meta):
        return None
    try:
        kit, meta = load_kit(meta)
    except KitError as exc:
        log("ERROR: %s" % exc)
        return None
    base = ida_nalt.get_imagebase()
    _UI.update(kit=kit, base=base, meta=meta)
    return apply_annotations(kit=kit, meta=meta, base=base, **opts)


# --------------------------------------------------------------------------
# Read-only explorer: chooser, hotkeys, Where am I
# --------------------------------------------------------------------------
def github_blob(meta, ref_key, path, line):
    ref = meta.get(ref_key) or meta.get("main_sha") or "main"
    return "%s/blob/%s/%s#L%s" % (meta.get("repo_url") or "", ref, path, line)


def describe(rva):
    """Text for Where am I, plus the GitHub URL worth copying (read-only)."""
    kit, base, meta = _UI["kit"], _UI["base"], _UI["meta"]
    if rva is None or rva < 0:
        return "[BFME2] cursor is not at a mapped address in the disassembly view", ""
    row = kit.row_for(rva)
    at = int(row["rva"], 16) if row else rva
    o = kit.object_for(at)
    range_only = bool(row and not row["object"] and o is not None)
    name = ida_name.get_name(base + rva) or ""
    lines = ["[BFME2] 0x%08X (rva 0x%08X) %s" % (base + rva, rva, name)]
    url = ""
    if row:
        others = [r["name"] for r in kit.names_at.get(at, []) if r["name"] != row["name"]]
        lines.append("  ledger   %s%s" % (row["name"] or "(unnamed)", ("  [+%d other names here]" % len(others))
                                          if others else ""))
        lines.append("  assign   %s%s" % (row["assignment"], ("  via code %s@%s" % (
            row["via_code_object"] or "?", row["via_code_rva"])) if row["via_code_rva"] else ""))
    if o:
        label = "range    (unassigned; inside range hypothesis) " if range_only else "object   "
        lines.append("  %s%s %s %s  lib=%s ev=%s link=%s  %s PROVEN / %s MATCH / %s PARTIAL / %s MISSING, "
                     "%s dirty MATCH" % (label, o["layout_idx"], o["object"], o["tu"] or o["path"], o["lib"] or "-",
                                         o["ev"] or "-", o["link_index"] or "-", o["PROVEN"], o["MATCH"],
                                         o["PARTIAL"], o["MISSING"], o["match_dirty"]))
        if o["flags"]:
            lines.append("  flags    %s%s" % (o["flags"], ("  (zh vote: %s)" % o["zh_vote"]) if o["zh_vote"] else ""))
        for nlabel, key in (("prev", "prev_obj"), ("next", "next_obj")):
            n = kit.obj.get(o[key])
            if n:
                lines.append("  %s     %s %s %s" % (nlabel, n["layout_idx"], n["object"], n["tu"] or n["path"]))
        lines.append("  note     every object extent is a hypothesis")
    else:
        lines.append("  object   (unassigned)")
    if row:
        if row["kind"] == "code":
            v = row["verdict"] or "NO_SOURCE"
            if v == "MATCH" and row["proven"] == "1":
                v = "MATCH* (proven)"
            elif v == "PARTIAL" and row["pct"]:
                v = "PARTIAL %s%%" % row["pct"]
            lines.append("  verdict  %s%s" % (v, ("  look=" + row["look"]) if row["look"] else ""))
        if row["src"] and ":" in row["src"]:
            path, line = row["src"].rsplit(":", 1)
            ref_key = "src_ref" if meta.get("src_ref") else "verdict_sha"
            url = github_blob(meta, ref_key, "src/" + path, line)
            lines.append("  source   %s" % url)
        if row["zh_ref"]:
            op, _, loc = row["zh_ref"].partition("=")
            path, _, line = loc.rpartition(":")
            zurl = github_blob(meta, "main_sha", (meta.get("zh_root") or
                                                  "reference/CnC_Generals_Zero_Hour/GeneralsMD/Code") + "/" + path, line)
            lines.append("  zh       %s (%s; comparison pointer only, not proof of identical code)" % (
                zurl, "same file" if op == "zh" else "different file"))
            url = url or zurl
    for s in kit.suspects_at.get(at, []):
        lines.append("  suspect  %s %s" % (s["flag"], s["detail"]))
    assigned = _load_assignment_readonly(at) or (at != rva and _load_assignment_readonly(rva))
    if assigned:
        aparts = []
        if assigned.get("object"):
            aparts.append("obj=%s" % assigned["object"])
        if assigned.get("source_file"):
            sk = assigned.get("source_kind") or classify_source_kind(assigned["source_file"])
            aparts.append("src=%s (%s)" % (assigned["source_file"], sk))
        if assigned.get("note"):
            aparts.append("note=%s" % assigned["note"])
        if aparts:
            lines.append("  assigned %s" % "  ".join(aparts))
    return "\n".join(lines), url


def copy_to_clipboard(text):
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        try:
            from PyQt5.QtWidgets import QApplication
        except ImportError:
            return False
    try:
        QApplication.clipboard().setText(text)
        return True
    except Exception:
        return False


def current_rva(snap_func=True):
    ea = ida_kernwin.get_screen_ea()
    if ea == BADADDR or ida_segment.getseg(ea) is None:
        return None
    base = ida_nalt.get_imagebase()
    if _UI:
        _UI["base"] = base
    if snap_func:
        fn = ida_funcs.get_func(ea)
        if fn is not None:
            ea = fn.start_ea
    return ea - base


def where_am_i():
    if _guard_open_db() is None:
        return
    rva = current_rva(snap_func=True)
    text, url = describe(rva)
    print(text)
    if url and copy_to_clipboard(url):
        log("copied %s" % url)


def next_todo():
    base = _guard_open_db()
    if base is None:
        return
    kit = _UI["kit"]
    # Use raw cursor RVA (not snapped to IDA func start) so merged IDA functions cannot loop.
    rva = current_rva(snap_func=False)
    if rva is None:
        log("cursor is not at a mapped address")
        return
    o = kit.object_for(rva)
    if not o:
        log("not inside a known .obj")
        return
    todo = [r for r in kit.obj_funcs.get(o["object"], []) if kit.code[r]["verdict"] in ("MISSING", "PARTIAL")]
    if not todo:
        log("%s has no MISSING or PARTIAL functions" % o["object"])
        return
    nxt = next((r for r in todo if r > rva), todo[0])
    ida_kernwin.jumpto(base + nxt)
    log("%s: %d to do; now at 0x%08X %s" % (o["object"], len(todo), base + nxt, kit.code[nxt]["verdict"]))


def mark_boundary(kind):
    base = _guard_open_db()
    if base is None:
        return
    screen = ida_kernwin.get_screen_ea()
    if screen == BADADDR or ida_segment.getseg(screen) is None:
        log("cannot mark %s: cursor is not at a mapped address" % kind)
        return
    ea = ida_bytes.get_item_head(screen)
    if ea == BADADDR or ida_segment.getseg(ea) is None:
        log("cannot mark %s: invalid item head" % kind)
        return
    note = ida_kernwin.ask_str("", 0, "BFME2 %s at 0x%X - note (optional)" % (kind, ea))
    if note is None:
        return
    note = _CTRL.sub(" ", note).strip()[:200]
    idx = ida_lines.E_PREV if kind == "obj_start" else ida_lines.E_NEXT
    old = read_extra(ea, idx)
    tag = MARK_PREFIX + kind
    new = [l for l in old if not l.startswith(tag)] + [("%s %s" % (tag, note)).rstrip()]
    write_extra(ea, idx, old, new)
    st = State.load(create=True)
    meta = _UI.get("meta") or KIT_META
    for k in ("kit_version", "map_snapshot", "verdict_sha", "retail_sha256", "main_sha"):
        if not st.data["meta"].get(k) and meta.get(k):
            st.data["meta"][k] = meta[k]
    rva = hx(ea - base)
    st.data["marks"] = [m for m in st.data["marks"] if not (m["rva"] == rva and m["kind"] == kind)]
    st.data["marks"].append({"rva": rva, "kind": kind, "note": note})
    st.save()
    log("marked %s at %s" % (kind, rva))


def _clean_assign_str(text, limit):
    return _CTRL.sub(" ", text or "").strip()[:limit]


def _safe_form_text(text, limit=110):
    s = re.sub(r"[<>{}%]", " ", _CTRL.sub(" ", text or "")).strip()
    return _clip(s, limit)


def classify_source_kind(path, explicit=None):
    """Distinguish header-defined inlines/templates (.h/.hpp/.inl) from .cpp/.c translation units."""
    if explicit in ("header", "source"):
        return explicit
    p = (path or "").replace("\\", "/").strip().lower()
    if not p:
        return ""
    for ext in HEADER_EXTS:
        if p.endswith(ext):
            return "header"
    for ext in SOURCE_EXTS:
        if p.endswith(ext):
            return "source"
    if p.startswith("include/") or "/include/" in p:
        return "header"
    if p.startswith("src/") or "/src/" in p:
        return "source"
    return "other"


def _load_assignment_readonly(rva):
    """Read a user assignment from the netnode without creating the netnode or writing anything."""
    if rva is None or rva < 0:
        return None
    try:
        st = State.load(create=False)
    except Exception:
        return None
    return (st.data.get("assignments") or {}).get(hx(rva))


def _resolve_single_target(kit, base, ea):
    if ea == BADADDR or ida_segment.getseg(ea) is None:
        return None
    fn = ida_funcs.get_func(ea)
    if fn is not None and fn.start_ea >= base:
        return (fn.start_ea, fn.start_ea - base, "code")
    head = ida_bytes.get_item_head(ea)
    if head != BADADDR and ida_segment.getseg(head) is not None:
        ea = head
    if ea < base:
        return None
    rva = ea - base
    prim = kit.groups.get(rva, [None])[0]
    kind = "code" if (prim and prim["kind"] == "code") else "data"
    return (ea, rva, kind)


def _target_items(kit, base, eas=None):
    """Resolve explicit EAs, active IDA range selection, or the single item at the cursor."""
    if eas is not None:
        items, seen = [], set()
        for ea in eas:
            t = _resolve_single_target(kit, base, ea)
            if t and t[0] not in seen:
                seen.add(t[0])
                items.append(t)
        return items, ""
    read_range = getattr(ida_kernwin, "read_range_selection", None)
    if read_range is not None:
        try:
            sel = read_range(None)
        except TypeError:
            try:
                sel = read_range()
            except Exception:
                sel = None
        except Exception:
            sel = None
        if isinstance(sel, (tuple, list)) and len(sel) == 3 and sel[0]:
            start_ea, end_ea = sel[1], sel[2]
            if start_ea != BADADDR and end_ea != BADADDR and end_ea > start_ea:
                items, seen, func_spans = [], set(), []
                try:
                    fiter = list(idautils.Functions(start_ea, end_ea))
                except TypeError:
                    fiter = [fea for fea in idautils.Functions() if start_ea <= fea < end_ea]
                for fea in fiter:
                    if fea < base or fea in seen:
                        continue
                    fn = ida_funcs.get_func(fea)
                    if fn is not None:
                        func_spans.append((fn.start_ea, fn.end_ea))
                    seen.add(fea)
                    items.append((fea, fea - base, "code"))
                lo = bisect.bisect_left(kit.vas, max(0, start_ea - base))
                for i in range(lo, len(kit.vas)):
                    rva = kit.vas[i]
                    ea = base + rva
                    if ea >= end_ea:
                        break
                    if ea in seen or any(a <= ea < b for a, b in func_spans):
                        continue
                    prim = kit.groups[rva][0]
                    kind = "code" if prim["kind"] == "code" else "data"
                    seen.add(ea)
                    items.append((ea, rva, kind))
                if items:
                    items.sort(key=lambda x: x[0])
                    label = "0x%08X-0x%08X (%d items)" % (start_ea, end_ea, len(items))
                    return items, label
                single = _resolve_single_target(kit, base, start_ea)
                return ([single] if single else []), ""
    single = _resolve_single_target(kit, base, ida_kernwin.get_screen_ea())
    return ([single] if single else []), ""


def _update_assign_marker(ea, entry):
    """Show (or remove) one compact anterior line for the user's .obj / source assignment."""
    if not extra_api_ok(ea):
        return
    old = read_extra(ea, ida_lines.E_PREV)
    kept = [l for l in old if not l.startswith(ASSIGN_PREFIX)]
    if entry and (entry.get("object") or entry.get("source_file")):
        parts = []
        if entry.get("object"):
            parts.append("obj=%s" % entry["object"])
        if entry.get("source_file"):
            sk = entry.get("source_kind") or classify_source_kind(entry["source_file"])
            parts.append("src=%s (%s)" % (entry["source_file"], sk))
        if entry.get("note"):
            parts.append("note=%s" % entry["note"])
        new = kept + [ASSIGN_PREFIX + "  ".join(parts)]
    else:
        new = kept
    write_extra(ea, ida_lines.E_PREV, old, new)


def _sync_assign_folder(kit, st, base, ea, rva, obj_name):
    """If Folders were applied and obj_name matches a /BFME2/text/ folder, keep placement in sync."""
    applied = (st.data.get("meta") or {}).get("applied") or []
    if "folders" not in applied or ida_dirtree is None or not obj_name:
        return False
    o = kit.obj.get(obj_name)
    if not o or not o["folder"].startswith("/BFME2/text/"):
        return False
    fn = ida_funcs.get_func(ea)
    if fn is None or fn.start_ea != ea:
        return False
    dt = ida_dirtree.get_std_dirtree(ida_dirtree.DIRTREE_FUNCS)
    if dt is None:
        return False
    dest = o["folder"]
    if dt_mkdirs(dt, dest, set()) != ida_dirtree.DTE_OK:
        return False
    moved = dt_move(dt, [ea], dest)
    if ea in moved:
        st.rec(rva)["f"] = dest
        return True
    return False


def _ensure_state_meta(st):
    meta = _UI.get("meta") or KIT_META
    for k in ("kit_version", "map_snapshot", "verdict_sha", "retail_sha256", "main_sha"):
        if not st.data["meta"].get(k) and meta.get(k):
            st.data["meta"][k] = meta[k]


def _remember_recent(bucket, value):
    if not value:
        return
    lst = _UI.setdefault(bucket, [])
    if value in lst:
        lst.remove(value)
    lst.insert(0, value)
    del lst[20:]


def _write_assignment(kit, base, items, obj_name=None, source_file=None, source_kind=None,
                      note=None, clear_obj=False, clear_src=False):
    st = State.load(create=True)
    _ensure_state_meta(st)
    assigns = st.data.setdefault("assignments", {})
    changed = []
    synced = 0
    for ea, rva, kind in items:
        key = hx(rva)
        row = kit.groups.get(rva, [None])[0]
        cur = dict(assigns.get(key) or {})
        if not cur:
            cur["prev_object"] = row["object"] if row else ""
            cur["prev_source_file"] = row["tu_or_path"] if row else ""
        cur["kind"] = kind
        if clear_obj:
            cur.pop("object", None)
        elif obj_name is not None:
            if obj_name:
                cur["object"] = obj_name
            else:
                cur.pop("object", None)
        if clear_src:
            cur.pop("source_file", None)
            cur.pop("source_kind", None)
        elif source_file is not None:
            if source_file:
                cur["source_file"] = source_file
                cur["source_kind"] = classify_source_kind(source_file, source_kind)
            else:
                cur.pop("source_file", None)
                cur.pop("source_kind", None)
        if note is not None:
            if note:
                cur["note"] = note
            else:
                cur.pop("note", None)
        if not cur.get("object") and not cur.get("source_file"):
            existed = key in assigns
            assigns.pop(key, None)
            _update_assign_marker(ea, None)
            if existed:
                changed.append(key)
        else:
            assigns[key] = cur
            _update_assign_marker(ea, cur)
            if obj_name and not clear_obj and _sync_assign_folder(kit, st, base, ea, rva, obj_name):
                synced += 1
            changed.append(key)
    st.save()
    return changed, synced


def assign_object(obj_name="", note=None, eas=None, clear=False):
    """Assign the current function/item (or selected range / explicit eas) to a .obj."""
    base = _guard_open_db()
    if base is None:
        return None
    kit = _UI["kit"]
    items, _label = _target_items(kit, base, eas=eas)
    if not items:
        log("cannot assign .obj: cursor is not at a mapped address")
        return None
    val = _clean_assign_str(obj_name, 160)
    note_val = None if note is None else _clean_assign_str(note, 200)
    if not clear and not val:
        st_ro = State.load(create=False)
        existing = st_ro.data.get("assignments") or {}
        if any((existing.get(hx(rva)) or {}).get("object") for _, rva, _ in items):
            clear = True
        else:
            log("assign .obj: empty value; nothing changed")
            return []
    changed, synced = _write_assignment(kit, base, items, obj_name=("" if clear else val),
                                        note=note_val, clear_obj=bool(clear))
    if not clear and val:
        _remember_recent("recent_objects", val)
    if clear:
        log("cleared .obj assignment on %d item(s)%s" % (
            len(changed), (" (%s)" % changed[0]) if len(changed) == 1 else ""))
    else:
        extra = (" (moved %d in Folders)" % synced) if synced else ""
        log("assigned %d item(s) -> obj=%s%s" % (len(changed), val, extra))
    return changed


def assign_source_file(source_file="", source_kind=None, note=None, eas=None, clear=False):
    """Assign the current function/item (or selected range / explicit eas) to a .cpp or .h file."""
    base = _guard_open_db()
    if base is None:
        return None
    kit = _UI["kit"]
    items, _label = _target_items(kit, base, eas=eas)
    if not items:
        log("cannot assign source file: cursor is not at a mapped address")
        return None
    val = _clean_assign_str(source_file, 260).replace("\\", "/")
    note_val = None if note is None else _clean_assign_str(note, 200)
    kind_val = source_kind if source_kind in ("header", "source") else None
    if not clear and not val:
        st_ro = State.load(create=False)
        existing = st_ro.data.get("assignments") or {}
        if any((existing.get(hx(rva)) or {}).get("source_file") for _, rva, _ in items):
            clear = True
        else:
            log("assign source file: empty value; nothing changed")
            return []
    changed, _synced = _write_assignment(kit, base, items, source_file=("" if clear else val),
                                         source_kind=kind_val, note=note_val, clear_src=bool(clear))
    if not clear and val:
        _remember_recent("recent_sources", val)
    if clear:
        log("cleared source file assignment on %d item(s)%s" % (
            len(changed), (" (%s)" % changed[0]) if len(changed) == 1 else ""))
    else:
        sk = classify_source_kind(val, kind_val)
        log("assigned %d item(s) -> src=%s (%s)" % (len(changed), val, sk))
    return changed


def _nearby_objects(kit, st_data, rva, window=12):
    """Build quick-pick choices: recent user .obj values + current and nearby objects in .text order."""
    out = [("(use typed value above)", "")]
    seen = set()

    def add(label, val):
        if val and val not in seen:
            seen.add(val)
            out.append((_clip(label, 78), val))

    for val in _UI.get("recent_objects") or []:
        o = kit.obj.get(val)
        tail = os.path.basename(o["tu"] or o["path"]) if o else "(custom)"
        add("[recent] %s  %s" % (val, tail), val)
    for rec in (st_data.get("assignments") or {}).values():
        val = rec.get("object") or ""
        if val:
            o = kit.obj.get(val)
            tail = os.path.basename(o["tu"] or o["path"]) if o else "(custom)"
            add("[used] %s  %s" % (val, tail), val)
    cur = kit.object_for(rva)
    if cur is not None:
        idx = int(cur["layout_idx"])
        lo = max(0, idx - window)
        hi = min(len(kit.objects), idx + window + 1)
        for o in kit.objects[lo:hi]:
            if o["path"].startswith("import/"):
                continue
            tag = "*" if o["object"] == cur["object"] else " "
            add("%s #%s %s  %s" % (tag, o["layout_idx"], o["object"], os.path.basename(o["tu"] or o["path"])),
                o["object"])
    return out


def _nearby_sources(kit, st_data, rva, window=12):
    """Build quick-pick choices: recent user paths, ZH reference, and nearby object source files."""
    out = [("(use typed value above)", "")]
    seen = set()

    def add(label, val):
        val = (val or "").replace("\\", "/")
        if val and val not in seen:
            seen.add(val)
            out.append((_clip(label, 78), val))

    for val in _UI.get("recent_sources") or []:
        add("[recent] %s" % val, val)
    for rec in (st_data.get("assignments") or {}).values():
        val = rec.get("source_file") or ""
        if val:
            add("[used] %s" % val, val)
    row = kit.row_for(rva)
    if row and row["zh_ref"]:
        _op, _, loc = row["zh_ref"].partition("=")
        zpath, _, _line = loc.rpartition(":")
        if zpath:
            add("[ZH ref] %s" % zpath, zpath)
    cur = kit.object_for(rva)
    if cur is not None:
        idx = int(cur["layout_idx"])
        lo = max(0, idx - window)
        hi = min(len(kit.objects), idx + window + 1)
        for o in kit.objects[lo:hi]:
            if o["path"].startswith("import/"):
                continue
            p = o["tu"] or o["path"]
            if p:
                tag = "*" if o["object"] == cur["object"] else " "
                add("%s #%s %s" % (tag, o["layout_idx"], p), p)
    return out


def _browse_objects_modal(kit, base, pick_field="object"):
    """Modal searchable chooser over all objects in bfme2_objects.tsv (Ctrl-F to filter)."""
    K = ida_kernwin.Choose

    class PickObjectChooser(K):
        def __init__(self):
            cols = [["#", 5 | K.CHCOL_DEC], ["start", 10 | K.CHCOL_HEX], ["object", 18],
                    ["tu/path", 44], ["lib", 10], ["flags", 14]]
            flags = getattr(K, "CH_MODAL", 0)
            title = "Pick BFME2 .obj" if pick_field == "object" else "Pick BFME2 source file"
            K.__init__(self, title, cols, flags=flags)
            self.items, self.values = [], []
            for o in kit.objects:
                if o["path"].startswith("import/"):
                    continue
                val = o["object"] if pick_field == "object" else (o["tu"] or o["path"])
                if not val:
                    continue
                rs = parse_ranges(o["text_ranges"]) or parse_ranges(o["rdata_ranges"]) or [(0, 0)]
                self.values.append(val)
                self.items.append([o["layout_idx"], "%08X" % (base + rs[0][0]), o["object"],
                                   o["tu"] or o["path"], o["lib"], o["flags"]])

        def OnGetSize(self):
            return len(self.items)

        def OnGetLine(self, n):
            return self.items[n]

    ch = PickObjectChooser()
    idx = ch.Show(modal=True)
    if isinstance(idx, int) and 0 <= idx < len(ch.values):
        return ch.values[idx]
    return None


def _assign_summary_line(kit, base, items, range_label):
    if range_label:
        return "Target: %s" % range_label
    ea, rva, kind = items[0]
    name = ida_name.get_name(ea) or ""
    row = kit.groups.get(rva, [None])[0]
    cur_obj = (row["object"] if row else "") or (kit.object_for(rva) or {}).get("object", "") or "(unassigned)"
    cur_src = (row["tu_or_path"] if row else "") or "-"
    return "Target: 0x%08X %s (%s)  ledger obj=%s  src=%s" % (ea, name or hx(rva), kind, cur_obj, cur_src)


def assign_obj_from_menu():
    base = _guard_open_db()
    if base is None:
        return None
    kit = _UI["kit"]
    items, range_label = _target_items(kit, base)
    if not items:
        log("cannot assign .obj: cursor is not at a mapped address")
        return None
    st_ro = State.load(create=False)
    first_rva = items[0][1]
    existing = (st_ro.data.get("assignments") or {}).get(hx(first_rva)) or {}
    row = kit.groups.get(first_rva, [None])[0]
    default_obj = existing.get("object") or (row["object"] if row else "") or ""
    multi = len(items) > 1
    default_note = "" if multi else (existing.get("note") or "")
    F = ida_kernwin.Form
    if not (hasattr(F, "StringInput") and hasattr(F, "DropdownListControl")):
        ans = ida_kernwin.ask_str(default_obj, 0, "BFME2 assign to .obj (empty to clear)")
        if ans is None:
            return None
        return assign_object(ans, eas=[ea for ea, _, _ in items], clear=(not ans.strip()))
    picks = _nearby_objects(kit, st_ro.data, first_rva)
    pick_labels = [p[0] for p in picks]
    pick_vals = [p[1] for p in picks]
    summary = _safe_form_text(_assign_summary_line(kit, base, items, range_label), 115)
    form_text = (
        "STARTITEM 0\n"
        "BUTTON YES* Assign\n"
        "BUTTON CANCEL Cancel\n"
        "BFME2: assign to .obj\n\n"
        "{FormChangeCb}\n"
        + summary + "\n"
        "Type an existing or new .obj name, pick a nearby .obj, or browse all objects.\n\n"
        "<~O~bject (.obj):{target}>\n"
        "<~Q~uick pick:{pick}>\n"
        "<~B~rowse all objects...:{browse}>\n"
        "<~N~ote (optional):{note}>\n"
        "<~C~lear .obj assignment:{clear}>{opts}>\n"
    )
    form_ref = [None]

    def on_change(fid):
        fm = form_ref[0]
        if fm is not None and fid == fm.pick.id:
            sel = fm.GetControlValue(fm.pick)
            if isinstance(sel, int) and 0 < sel < len(pick_vals):
                fm.SetControlValue(fm.target, pick_vals[sel])
        return 1

    def on_browse(code=0):
        picked = _browse_objects_modal(kit, base, pick_field="object")
        fm = form_ref[0]
        if picked and fm is not None:
            fm.SetControlValue(fm.target, picked)
        return 1

    controls = {
        "FormChangeCb": F.FormChangeCb(on_change),
        "target": F.StringInput(swidth=55, value=default_obj),
        "pick": F.DropdownListControl(items=pick_labels, readonly=True, selval=0, swidth=55),
        "browse": F.ButtonInput(on_browse),
        "note": F.StringInput(swidth=55, value=default_note),
        "opts": F.ChkGroupControl(("clear",)),
    }
    form = F(form_text, controls)
    form_ref[0] = form
    try:
        form.Compile()
        form.opts.value = 0
        ok = form.Execute()
        val = form.target.value
        note_val = form.note.value
        clear = bool(form.opts.value & 1)
    finally:
        form.Free()
    if ok != 1:
        return None
    note_arg = (note_val if note_val.strip() else None) if multi else note_val
    return assign_object(val, note=note_arg, eas=[ea for ea, _, _ in items], clear=clear)


def assign_src_from_menu():
    base = _guard_open_db()
    if base is None:
        return None
    kit = _UI["kit"]
    items, range_label = _target_items(kit, base)
    if not items:
        log("cannot assign source file: cursor is not at a mapped address")
        return None
    st_ro = State.load(create=False)
    first_rva = items[0][1]
    existing = (st_ro.data.get("assignments") or {}).get(hx(first_rva)) or {}
    row = kit.groups.get(first_rva, [None])[0]
    default_src = existing.get("source_file") or (row["tu_or_path"] if row else "") or ""
    multi = len(items) > 1
    default_note = "" if multi else (existing.get("note") or "")
    cur_sk = existing.get("source_kind") or ""
    inferred_sk = classify_source_kind(default_src)
    default_sk_idx = 0
    if cur_sk and cur_sk != inferred_sk:
        if cur_sk == "source":
            default_sk_idx = 1
        elif cur_sk == "header":
            default_sk_idx = 2
    F = ida_kernwin.Form
    if not (hasattr(F, "StringInput") and hasattr(F, "DropdownListControl")):
        ans = ida_kernwin.ask_str(default_src, 0, "BFME2 assign to source file (.cpp or .h; empty to clear)")
        if ans is None:
            return None
        return assign_source_file(ans, eas=[ea for ea, _, _ in items], clear=(not ans.strip()))
    picks = _nearby_sources(kit, st_ro.data, first_rva)
    pick_labels = [p[0] for p in picks]
    pick_vals = [p[1] for p in picks]
    kind_labels = [label for _, label in SOURCE_KIND_CHOICES]
    kind_keys = [k for k, _ in SOURCE_KIND_CHOICES]
    summary = _safe_form_text(_assign_summary_line(kit, base, items, range_label), 115)
    form_text = (
        "STARTITEM 0\n"
        "BUTTON YES* Assign\n"
        "BUTTON CANCEL Cancel\n"
        "BFME2: assign to source file (.cpp / .h)\n\n"
        "{FormChangeCb}\n"
        + summary + "\n"
        "Type a .cpp or .h path (e.g. src/.../Foo.cpp or include/.../Foo.h), or pick below.\n\n"
        "<~S~ource file (.cpp / .h):{target}>\n"
        "<~Q~uick pick:{pick}>\n"
        "<~B~rowse all files...:{browse}>\n"
        "<File ~k~ind:{fkind}>\n"
        "<~N~ote (optional):{note}>\n"
        "<~C~lear source assignment:{clear}>{opts}>\n"
    )
    form_ref = [None]

    def on_change(fid):
        fm = form_ref[0]
        if fm is not None and fid == fm.pick.id:
            sel = fm.GetControlValue(fm.pick)
            if isinstance(sel, int) and 0 < sel < len(pick_vals):
                fm.SetControlValue(fm.target, pick_vals[sel])
        return 1

    def on_browse(code=0):
        picked = _browse_objects_modal(kit, base, pick_field="source")
        fm = form_ref[0]
        if picked and fm is not None:
            fm.SetControlValue(fm.target, picked)
        return 1

    controls = {
        "FormChangeCb": F.FormChangeCb(on_change),
        "target": F.StringInput(swidth=55, value=default_src),
        "pick": F.DropdownListControl(items=pick_labels, readonly=True, selval=0, swidth=55),
        "browse": F.ButtonInput(on_browse),
        "fkind": F.DropdownListControl(items=kind_labels, readonly=True, selval=default_sk_idx, swidth=40),
        "note": F.StringInput(swidth=55, value=default_note),
        "opts": F.ChkGroupControl(("clear",)),
    }
    form = F(form_text, controls)
    form_ref[0] = form
    try:
        form.Compile()
        form.opts.value = 0
        ok = form.Execute()
        val = form.target.value
        sk_idx = form.fkind.value
        note_val = form.note.value
        clear = bool(form.opts.value & 1)
    finally:
        form.Free()
    if ok != 1:
        return None
    explicit_kind = kind_keys[sk_idx] if isinstance(sk_idx, int) and 0 <= sk_idx < len(kind_keys) else "auto"
    note_arg = (note_val if note_val.strip() else None) if multi else note_val
    return assign_source_file(val, source_kind=(None if explicit_kind == "auto" else explicit_kind),
                              note=note_arg, eas=[ea for ea, _, _ in items], clear=clear)


def export_findings(include_pre_existing=False):
    if _guard_open_db() is None:
        return
    d = kit_dir()
    if d not in sys.path:
        sys.path.insert(0, d)
    import bfme2_export_findings_ida
    bfme2_export_findings_ida.run(interactive=True, include_pre_existing=include_pre_existing)


FORM_TEXT = r"""STARTITEM 0
BUTTON YES* Apply
BUTTON CANCEL Cancel
BFME2: apply annotations to this IDB

Nothing is written unless it is ticked here. Re-running upgrades only what the
kit wrote; your own names, comments, colours and folders are kept.
Tip: save an IDA snapshot (Ctrl-Shift-W) first; large Applies exceed undo size.

<##Write##Names (ledger names on dummy-named addresses):{names}>
<Comments (one [BFME2] block per address):{comments}>
<Functions (add_func at ledger entry points):{functions}>
<Folders (one folder per object in .text order):{folders}>
<Banners (anterior object banners in every section):{banners}>
<Types (vtable offsets and FieldParse arrays):{types}>
<Colours (functions by verdict):{colors}>{opts}>
"""


def apply_dialog():
    """Checkbox dialog; returns {key: bool} or None when cancelled."""
    F = ida_kernwin.Form
    form = F(FORM_TEXT, {"opts": F.ChkGroupControl(APPLY_KEYS)})
    try:
        form.Compile()
        form.opts.value = sum(1 << i for i, k in enumerate(APPLY_KEYS) if APPLY_DEFAULTS.get(k))
        ok = form.Execute()
        bits = form.opts.value
    finally:
        form.Free()
    if ok != 1:
        return None
    return {k: bool(bits & (1 << i)) for i, k in enumerate(APPLY_KEYS)}


def apply_from_menu():
    if _guard_open_db() is None:
        return None
    opts = apply_dialog()
    if not opts:
        log("apply cancelled; nothing written")
        return None
    if not any(opts.values()):
        log("nothing ticked; nothing written")
        return None
    return apply_annotations(**{"apply_" + k: v for k, v in opts.items()})


def show_objects():
    base = _guard_open_db()
    if base is None:
        return
    kit = _UI["kit"]
    K = ida_kernwin.Choose

    class ObjectsChooser(K):
        def __init__(self):
            cols = [["#", 5 | K.CHCOL_DEC], ["start", 10 | K.CHCOL_HEX], ["end", 10 | K.CHCOL_HEX],
                    ["object", 12], ["tu/path", 40], ["lib", 10], ["ev", 6], ["conf", 6], ["flags", 16],
                    ["fns", 5 | K.CHCOL_DEC], ["bytes", 8 | K.CHCOL_DEC], ["P/M/Pa/Mi/W", 16],
                    ["dirty", 5 | K.CHCOL_DEC], ["link", 6 | K.CHCOL_DEC], ["zh vote", 20], ["contradictions", 30]]
            K.__init__(self, "BFME2 Objects", cols)
            self.items, self.rvas = [], []
            for o in kit.objects:
                rs = parse_ranges(o["text_ranges"]) or parse_ranges(o["rdata_ranges"]) or [(0, 0)]
                a, b = rs[0][0], rs[-1][1]
                self.rvas.append(a)
                self.items.append([o["layout_idx"], "%08X" % (base + a), "%08X" % (base + b), o["object"],
                                   o["tu"] or o["path"], o["lib"], o["ev"], o["conf"], o["flags"],
                                   o["owned_functions"], o["owned_bytes"],
                                   "/".join(o[k] for k in ("PROVEN", "MATCH", "PARTIAL", "MISSING", "WRONG")),
                                   o["match_dirty"], o["link_index"], o["zh_vote"], o["contradictions"]])

        def OnGetSize(self):
            return len(self.items)

        def OnGetLine(self, n):
            return self.items[n]

        def OnSelectLine(self, n):
            cur_base = _guard_open_db()
            if cur_base is not None:
                ida_kernwin.jumpto(cur_base + self.rvas[n])
            return (K.NOTHING_CHANGED,)

    _UI["chooser"] = ObjectsChooser()
    _UI["chooser"].Show()


ACTIONS = (
    ("bfme2:objects", "BFME2 Objects...", show_objects, None),
    ("bfme2:where", "Where am I", where_am_i, "Ctrl-Shift-B"),
    ("bfme2:next", "Next MISSING/PARTIAL in this .obj", next_todo, "Ctrl-Shift-J"),
    ("bfme2:assign_obj", "Assign to .obj...", assign_obj_from_menu, "Ctrl-Shift-O"),
    ("bfme2:assign_src", "Assign to source file (.cpp / .h)...", assign_src_from_menu, "Ctrl-Shift-S"),
    ("bfme2:apply", "Apply Annotations to IDB...", apply_from_menu, None),
    ("bfme2:mark_start", "Mark object start here", lambda: mark_boundary("obj_start"), None),
    ("bfme2:mark_end", "Mark object end here", lambda: mark_boundary("obj_end"), None),
    ("bfme2:export", "Export findings...", lambda: export_findings(False), None),
    ("bfme2:export_all", "Export findings (incl. my pre-existing names)...", lambda: export_findings(True), None),
)


def register_ui():
    if batch_mode():
        return
    base_cls = ida_kernwin.action_handler_t

    class Handler(base_cls):
        def __init__(self, fn):
            base_cls.__init__(self)
            self.fn = fn

        def activate(self, ctx):
            try:
                self.fn()
            except Exception as exc:
                log("action failed: %r" % (exc,))
            return 1

        def update(self, ctx):
            return ida_kernwin.AST_ENABLE_ALWAYS

    create_menu = getattr(ida_kernwin, "create_menu", None)
    if create_menu is not None:
        create_menu("bfme2:menu", "BFME2", "Edit/")
    attach_ok = 0
    for aid, label, fn, key in ACTIONS:
        ida_kernwin.unregister_action(aid)
        reg = ida_kernwin.register_action(ida_kernwin.action_desc_t(aid, label, Handler(fn), key, label, -1))
        att = ida_kernwin.attach_action_to_menu("Edit/BFME2/", aid, ida_kernwin.SETMENU_APP)
        if reg and att:
            attach_ok += 1
        elif att is False:
            log("warning: could not attach menu action %s" % aid)
    log("Edit -> BFME2 ready (%d/%d actions; Ctrl-Shift-B where am I, Ctrl-Shift-J next to do, "
        "Ctrl-Shift-O assign .obj, Ctrl-Shift-S assign source)" % (attach_ok, len(ACTIONS)))


def script_apply_args():
    """`--apply=all` or `--apply=names,comments,...` from idc.ARGV (batch); None when absent."""
    try:
        argv = [a for a in list(idc.ARGV)[1:] if a != ""]
    except Exception:
        return None
    if not argv:
        return None
    if len(argv) > 1:
        raise KitError("unexpected arguments: %s (expected a single --apply=all or --apply=names,comments,...)" % (
            " ".join(argv)))
    arg = argv[0]
    if arg in ("--apply", "--apply=all"):
        return {"apply_" + k: True for k in APPLY_KEYS}
    if arg.startswith("--apply="):
        raw = arg[len("--apply="):]
        picked = {p.strip() for p in raw.split(",") if p.strip()}
        if not picked:
            raise KitError("empty --apply= argument (pass --apply=all or --apply=names,comments,...)")
        if picked == {"all"}:
            return {"apply_" + k: True for k in APPLY_KEYS}
        bad = picked - set(APPLY_KEYS)
        if bad:
            raise KitError("unknown --apply kinds: %s" % ", ".join(sorted(bad)))
        return {"apply_" + k: k in picked for k in APPLY_KEYS}
    raise KitError("unrecognized argument %r (expected --apply=all or --apply=names,comments,...)" % arg)


# --------------------------------------------------------------------------
def main():
    """Read-only explorer. Writes nothing to the IDB; Apply is a separate, opt-in action."""
    meta = dict(KIT_META)
    if not meta.get("retail_sha256"):
        log("KIT_META is empty: run the generated kit's bfme2_import_ida.py, not the template")
        return None
    try:
        batch_opts = script_apply_args()
    except KitError as exc:
        log("ERROR: %s" % exc)
        return None
    if batch_opts is not None:
        return run_apply(**batch_opts)
    if not verify_input(meta):
        return None
    try:
        kit, meta = load_kit(meta)
    except KitError as exc:
        log("ERROR: %s" % exc)
        return None
    base = ida_nalt.get_imagebase()
    _UI.update(kit=kit, base=base, meta=meta)
    register_ui()
    if not batch_mode():
        show_objects()
    log("explorer: %d symbol rows, %d objects, %d suspects loaded; nothing was written "
        "(Edit -> BFME2 -> Apply Annotations to IDB... to annotate)" % (len(kit.rows), len(kit.objects),
                                                                       len(kit.suspects)))
    return {"mode": "explorer", "rows": len(kit.rows), "objects": len(kit.objects), "suspects": len(kit.suspects)}


if __name__ == "__main__":
    main()
