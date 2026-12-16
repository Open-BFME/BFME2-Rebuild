# -*- coding: utf-8 -*-
"""BFME2-Rebuild IDA importer, kit v2 (IDA Pro 7.4 - 9.3+).

File -> Script file... -> this file, with bfme2_symbols.tsv and bfme2_objects.tsv
beside it, on an IDB of the retail BFME II 1.06 game.dat.

What it does, every run (re-running is safe and upgrades only what it wrote):
  * refuses any input file whose SHA-256 is not the retail 1.06 hash
  * defines ledger functions with their ledger size and reports where IDA disagrees
  * names dummy-named addresses from the ledger; names it applied earlier are
    upgraded, names you typed (and FLIRT names) are never touched
  * keeps one "[BFME2] ..." block in each non-repeatable comment; other lines stay
  * files functions into /BFME2/text/<band>/NNNN <object> <file> in .text layout
    order, moving only functions that sit in / or in a folder the kit made
  * writes an anterior banner at every .obj start and an end marker when the
    extent is a hypothesis
  * formats confident vtables and FieldParse tables
  * colours functions by verdict (only default-coloured or kit-coloured ones)
  * adds Edit -> BFME2 (Objects chooser, Where am I Ctrl-Shift-B, Next to do
    Ctrl-Shift-N, Mark object start/end, Export findings...)

Everything the kit wrote is recorded in the netnode "$ bfme2.kit", which is
also the baseline bfme2_export_findings_ida.py diffs against.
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
    import ida_dirtree
except ImportError:
    ida_dirtree = None
try:
    import ida_undo
except ImportError:
    ida_undo = None

KIT_META = {}  # @@KIT_META@@

# ------------------------------- toggles -----------------------------------
APPLY_PARTIAL_NAMES = True   # real method/data name on a placeholder class or type
CREATE_FUNCTIONS = True      # add_func(ea, ea + ledger size) where IDA has none
WRITE_COMMENTS = True        # one "[BFME2] ..." block per address
BUILD_FOLDERS = True         # /BFME2/text/<band>/NNNN <object> <file>
WRITE_BANNERS = True         # anterior .obj banners and end markers
BANNER_ASCII = False         # ASCII box characters for old fonts
COLOR_BY_VERDICT = True      # PROVEN/MATCH/PARTIAL/WRONG colours
FORMAT_VTABLES = True        # dword offsets + "+0x0C slot 3" on confident vtables
FORMAT_FIELDPARSE = True     # FieldParse[n] on typed tables
LIVE_FETCH = False           # download the newest TSVs from the ida-kit release
KIT_TAG = "ida-kit"          # or "ida-kit-<main12>" to pin a build
MANIFEST_SHA256 = ""         # optional pin of the release manifest.json
UI_ONLY = False              # only (re)register Edit -> BFME2
# ---------------------------------------------------------------------------

NETNODE = "$ bfme2.kit"
STATE_TAG = "k"
STATE_VERSION = 2
DEFCOLOR = 0xFFFFFFFF
FUNC_ROLES = ("owned", "comdat", "initializer", "thunk", "icf_fold", "import_thunk", "terminator")
SYMBOL_COLUMNS = (
    "va", "rva", "section", "size", "kind", "kind_rank", "primary", "apply", "name_class",
    "role", "name", "object", "raw_object", "owner", "layout_idx", "verdict", "pct", "proven",
    "src", "conf", "fmt", "cmt",
)
OBJECT_COLUMNS = (
    "layout_idx", "object", "folder", "tu", "path", "library", "ev", "conf", "link_index",
    "link_delta", "link_inversion", "extent_is_hypothesis", "left_edge", "right_edge",
    "contradictions", "vetoes", "owned_functions", "owned_bytes", "text_rows", "n_verdicts",
    "PROVEN", "MATCH", "PARTIAL", "MISSING", "WRONG", "prev_obj", "next_obj", "text_ranges",
    "textx_ranges", "rdata_ranges", "data_ranges", "bss_ranges", "xcu_slots",
)
FETCH_FILES = ("bfme2_symbols.tsv", "bfme2_objects.tsv")
RELEASE_BASE = "https://github.com/Open-BFME/BFME2-Rebuild/releases/download/"
CAP_MANIFEST = 1 << 20
CAP_TSV = 64 << 20
MAX_NAME = 511
MAX_EXTRA = 400
KIT_FOLDER_ROOTS = ("/BFME2/text/", "/BFME2/imports/", "/BFME2/unassigned")
UNASSIGNED = "/BFME2/unassigned"
FIELDPARSE_DECL = "struct FieldParse { const char *token; void *parse; const void *userData; int offset; };"

# colours are 0xBBGGRR
COLORS = {"PROVEN": 0x96E696, "MATCH": 0xCDF5CD, "PARTIAL": 0x82D7FF, "WRONG": 0xAAAAFF}

if BANNER_ASCII:
    BOX_TOP, BOX_MID, BOX_BOT, DOT = "+-", "|", "\\-", "/"
else:
    BOX_TOP, BOX_MID, BOX_BOT, DOT = u"┌─", u"│", u"└─", u"·"
BANNER_TOPS = (u"; ┌─[BFME2]", "; +-[BFME2]")
BANNER_CONT = (u"; │", u"; └─", "; |", "; \\-")
END_TOPS = (u"; └─[BFME2] end ", "; \\-[BFME2] end ")
MARK_PREFIX = "; [BFME2-MARK] "

_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_HEX8 = re.compile(r"0x[0-9A-F]{8}\Z")
_RANGES = re.compile(r"(?:0x[0-9A-Fa-f]+-0x[0-9A-Fa-f]+;?)*\Z")
_NAME_OK = re.compile(r"[\x21-\x7e]{1,511}\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_SHA1 = re.compile(r"[0-9a-f]{40}\Z")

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
# Input verification (fail closed)
# --------------------------------------------------------------------------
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


def verify_input(meta):
    expected = (meta.get("retail_sha256") or "").lower()
    got = input_sha256()
    if expected and got == expected:
        log("verified retail BFME II 1.06 game.dat (SHA-256 %s...)" % got[:12])
        return True
    if not expected:
        why = "the kit carries no retail SHA-256"
    elif not got:
        why = "IDA does not know this database's input SHA-256"
    else:
        why = "input SHA-256 %s is not retail 1.06 %s" % (got, expected)
    log("REFUSING: " + why)
    if batch_mode():
        return False
    answer = ida_kernwin.ask_yn(ida_kernwin.ASKBTN_NO,
                                "HIDECANCEL\nBFME2 kit: %s.\n\nAddresses will be wrong on any other build. "
                                "Apply anyway?" % why)
    return answer == ida_kernwin.ASKBTN_YES


# --------------------------------------------------------------------------
# TSV loading (exact header, validated fields, control characters stripped)
# --------------------------------------------------------------------------
def read_tsv(path, columns, validators):
    rows = []
    with open(path, "r", encoding="utf-8", newline="") as f:
        header = tuple(f.readline().rstrip("\r\n").split("\t"))
        if header != tuple(columns):
            raise KitError("%s: unexpected header" % os.path.basename(path))
        for lineno, line in enumerate(f, 2):
            line = line.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) != len(columns):
                raise KitError("%s:%d: %d fields, expected %d" % (os.path.basename(path), lineno, len(parts), len(columns)))
            row = dict(zip(columns, (_CTRL.sub(" ", p) for p in parts)))
            for col, rx in validators.items():
                if not rx.match(row[col]):
                    raise KitError("%s:%d: bad %s %r" % (os.path.basename(path), lineno, col, row[col][:40]))
            rows.append(row)
    return rows


SYMBOL_VALIDATORS = {
    "va": _HEX8, "rva": _HEX8, "size": re.compile(r"\d*\Z"),
    "kind": re.compile(r"(?:code|vtable|data|table|hint)\Z"), "primary": re.compile(r"[01]\Z"),
    "apply": re.compile(r"[01]\Z"), "name_class": re.compile(r"(?:real|partial|placeholder)\Z"),
    "layout_idx": re.compile(r"\d*\Z"), "proven": re.compile(r"[01]\Z"),
    "fmt": re.compile(r"(?:\d*|scan)\Z"), "object": re.compile(r"[A-Za-z0-9_]*\Z"),
}
OBJECT_VALIDATORS = {
    "layout_idx": re.compile(r"\d+\Z"), "object": re.compile(r"[A-Za-z0-9_]+\Z"),
    "folder": re.compile(r"/BFME2/[^\x00-\x1f]*\Z"), "text_ranges": _RANGES, "rdata_ranges": _RANGES,
    "data_ranges": _RANGES, "bss_ranges": _RANGES, "extent_is_hypothesis": re.compile(r"[01]\Z"),
    "n_verdicts": re.compile(r"\d+\Z"), "PROVEN": re.compile(r"\d+\Z"), "MATCH": re.compile(r"\d+\Z"),
    "PARTIAL": re.compile(r"\d+\Z"), "MISSING": re.compile(r"\d+\Z"), "WRONG": re.compile(r"\d+\Z"),
}


class KitData(object):
    def __init__(self, rows, objects):
        self.rows = rows
        self.objects = objects
        self.obj = {o["object"]: o for o in objects}
        self.folder_set = {o["folder"]: o["object"] for o in objects}
        self.groups = {}
        for r in rows:
            if len(r["name"]) > MAX_NAME or (r["name"] and not _NAME_OK.match(r["name"])) or "|" in r["name"]:
                r["apply"] = "0"
            rva = int(r["rva"], 16)
            g = self.groups.setdefault(rva, [None, None])
            if r["primary"] == "1" and g[0] is None:
                g[0] = r
            if r["apply"] == "1" and g[1] is None:
                g[1] = r
        for rva, g in list(self.groups.items()):
            if g[0] is None:
                g[0] = next(r for r in rows if int(r["rva"], 16) == rva)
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
        spans = []
        for o in objects:
            for f in ("text_ranges", "rdata_ranges", "data_ranges", "bss_ranges"):
                for a, b in parse_ranges(o[f]):
                    if b > a:
                        spans.append((a, b, o["object"]))
        spans.sort()
        self.spans = spans
        self.span_starts = [a for a, _, _ in spans]

    @classmethod
    def load(cls, paths):
        rows = read_tsv(paths["bfme2_symbols.tsv"], SYMBOL_COLUMNS, SYMBOL_VALIDATORS)
        objects = read_tsv(paths["bfme2_objects.tsv"], OBJECT_COLUMNS, OBJECT_VALIDATORS)
        return cls(rows, objects)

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
    for n, p in paths.items():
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
            log("WARNING: %s is not the file this importer was built with" % n)
            if batch_mode() or ida_kernwin.ask_yn(ida_kernwin.ASKBTN_NO,
                                                   "HIDECANCEL\n%s does not belong to this importer. Continue?" % n) != ida_kernwin.ASKBTN_YES:
                raise KitError("TSV/importer mismatch")
    return paths


# --------------------------------------------------------------------------
# Provenance netnode
# --------------------------------------------------------------------------
class State(object):
    def __init__(self, data=None):
        base = {"v": STATE_VERSION, "meta": {}, "ea": {}, "folders": {}, "types": {},
                "pre_user": {}, "marks": [], "bounds": [], "banners": [], "ends": []}
        if data:
            base.update(data)
        if isinstance(base.get("pre_user"), list):
            base["pre_user"] = {k: "" for k in base["pre_user"]}
        self.data = base

    @classmethod
    def load(cls):
        nn = ida_netnode.netnode(NETNODE, 0, True)
        blob = nn.getblob(0, STATE_TAG)
        if blob:
            try:
                return cls(json.loads(zlib.decompress(blob).decode("utf-8")))
            except Exception as exc:
                log("WARNING: unreadable kit state (%s); starting fresh" % exc)
        return cls()

    def save(self):
        raw = zlib.compress(json.dumps(self.data, sort_keys=True, separators=(",", ":")).encode("utf-8"), 9)
        nn = ida_netnode.netnode(NETNODE, 0, True)
        nn.delblob(0, STATE_TAG)
        nn.setblob(raw, 0, STATE_TAG)

    def rec(self, rva):
        return self.data["ea"].setdefault(hx(rva), {})

    @property
    def first_run(self):
        return not self.data["meta"].get("kit_version")


class Counts(dict):
    def bump(self, key, n=1):
        self[key] = self.get(key, 0) + n


class Progress(object):
    def __init__(self):
        self.on = not batch_mode()
        self.cancelled = False
        if self.on:
            ida_kernwin.show_wait_box("HIDECANCEL\nBFME2: preparing")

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


def is_kit_line(line):
    return line == "[BFME2]" or line.startswith("[BFME2] ")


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
        if rc not in (ida_dirtree.DTE_OK,) and errs is None:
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


def verdict_color(row):
    v = row["verdict"]
    if v == "MATCH":
        return COLORS["PROVEN"] if row["proven"] == "1" else COLORS["MATCH"]
    if v == "PARTIAL":
        return COLORS["PARTIAL"]
    if v in ("WRONG_REFERENCE", "MISNAMED"):
        return COLORS["WRONG"]
    return None


# --------------------------------------------------------------------------
# Phases
# --------------------------------------------------------------------------
def phase_pre_user(kit, st, base):
    pre = {}
    for ea, name in idautils.Names():
        rva = ea - base
        if rva in kit.groups:
            continue
        if is_user_name(ea):
            pre[hx(rva)] = name
    st.data["pre_user"] = pre


def phase_functions(kit, st, base, counts, prog):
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
        if fn is None and CREATE_FUNCTIONS and seg.type == ida_segment.SEG_CODE:
            ok = bool(size) and ida_funcs.add_func(ea, ea + size)
            if not ok:
                ok = ida_funcs.add_func(ea)
            counts.bump("funcs_created" if ok else "funcs_create_failed")
            fn = ida_funcs.get_func(ea)
        rec = st.rec(rva)
        rec["s"] = size
        if fn is None:
            continue
        if "fb" not in rec:
            rec["fb"] = [fn.start_ea - base, fn.end_ea - base]
        if fn.start_ea != ea:
            counts.bump("bounds_start_mismatch")
            bounds.append({"rva": hx(rva), "kind": "start", "ida_start": hx(fn.start_ea - base),
                           "ida_end": hx(fn.end_ea - base), "object": row["object"]})
        elif size and fn.end_ea != ea + size:
            counts.bump("bounds_end_mismatch")
            bounds.append({"rva": hx(rva), "kind": "end", "ida_start": hx(fn.start_ea - base),
                           "ida_end": hx(fn.end_ea - base), "ledger_end": hx(rva + size), "object": row["object"]})
    st.data["bounds"] = bounds


def phase_names(kit, st, base, counts, prog, failures):
    flags = ida_name.SN_NOWARN | ida_name.SN_NOCHECK
    for i, rva in enumerate(kit.vas):
        if i % 5000 == 0 and prog.check():
            return
        prim, named = kit.groups[rva]
        ea = base + rva
        if ida_segment.getseg(ea) is None:
            continue
        rec = st.rec(rva)
        rec["l"] = (named or prim)["name"]
        rec["k"] = prim["kind"]
        if prim["object"]:
            rec["o"] = prim["object"]
        want = ""
        if named and (named["name_class"] != "partial" or APPLY_PARTIAL_NAMES):
            want = named["name"]
        cur = ida_name.get_name(ea) or ""
        prev = rec.get("n", "")
        user = is_user_name(ea)
        if want and cur == want:
            rec["n"] = cur
            counts.bump("names_already")
            continue
        if not want:
            if prev and user and cur == prev:
                if ida_name.set_name(ea, "", ida_name.SN_NOWARN):
                    rec["n"] = ""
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
            rec["n"] = ida_name.get_name(ea) or want
            counts.bump(action)
            counts.bump("named_" + named["kind"])
        else:
            counts.bump("names_failed")
            if len(failures) < 25:
                failures.append("%s %s" % (hx(rva), want[:80]))


def build_blocks(kit, base):
    blocks = {}
    for rva in kit.vas:
        prim = kit.groups[rva][0]
        if prim["cmt"]:
            blocks.setdefault(rva, []).extend(prim["cmt"].split("\\n"))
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
        slots = min(int(prim["fmt"]), 1024)
        for i in range(slots):
            a = ea + 4 * i
            ida_bytes.create_dword(a, 4, True)
            ida_offset.op_plain_offset(a, 0, 0)
            blocks.setdefault(rva + 4 * i, []).append("[BFME2] +0x%02X slot %d" % (4 * i, i))
        rec["t"] = "vtable:%d" % slots
        counts.bump("vtables_formatted")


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
            put(strip_block(rold), True)
            counts.bump("v1_repeatable_cleaned")
        st.rec(rva)["c"] = hashlib.sha1("\n".join(lines).encode("utf-8")).hexdigest()[:12]


def phase_colors(kit, st, base, counts):
    for rva in kit.func_rvas:
        ea = base + rva
        fn = ida_funcs.get_func(ea)
        if fn is None or fn.start_ea != ea:
            continue
        rec = st.rec(rva)
        want = verdict_color(kit.code[rva]) if COLOR_BY_VERDICT else None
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


def banner_lines(o, section, a, b, base, n_objects, meta):
    vsha = (meta.get("verdict_sha") or "")[:7]
    tu = o["tu"] or o["path"] or "-"
    hyp = "yes" if o["extent_is_hypothesis"] == "1" else "no"
    delta = o["link_delta"]
    if delta and not delta.startswith("-"):
        delta = "+" + delta
    inv = " INVERSION" if o["link_inversion"] == "1" else ""
    lines = [
        u"; %s[BFME2] OBJ %s/%d  %s  %s  (%s)" % (BOX_TOP, o["layout_idx"], n_objects, o["object"], tu, section),
        u"; %s link=%s%s%s ev=%s conf=%s hypothesis=%s  %s 0x%08X-0x%08X (%s fn, %s B)" % (
            BOX_MID, o["link_index"] or "-", (" d=" + delta) if delta else "", inv, o["ev"] or "-",
            o["conf"] or "-", hyp, section, base + a, base + b, o["owned_functions"], o["owned_bytes"]),
        u"; %s verdicts%s: %s PROVEN %s %s MATCH %s %s PARTIAL %s %s MISSING %s %s WRONG" % (
            BOX_MID, ("@" + vsha) if vsha else "", o["PROVEN"], DOT, o["MATCH"], DOT, o["PARTIAL"], DOT,
            o["MISSING"], DOT, o["WRONG"]),
        u"; %s left=%s  right=%s" % (BOX_MID, o["left_edge"] or "-", o["right_edge"] or "-"),
    ]
    if o["contradictions"] or o["vetoes"]:
        lines.append(u"; %s contradictions=%s  vetoes=%s" % (BOX_MID, o["contradictions"] or "-", o["vetoes"] or "-"))
    lines.append(u"; %s prev: %s   next: %s" % (BOX_BOT, o["prev_obj"] or "-", o["next_obj"] or "-"))
    return lines


def phase_banners(kit, st, base, counts, meta, prog):
    probe = base + (kit.spans[0][0] if kit.spans else 0)
    if not extra_api_ok(probe):
        log("banners: ida_lines.get_extra_cmt does not return text in this IDA; skipped")
        return
    starts, ends = {}, {}
    sections = ((".text", "text_ranges"), (".rdata", "rdata_ranges"), (".data", "data_ranges"), (".bss", "bss_ranges"))
    for o in kit.objects:
        for section, field in sections:
            for a, b in parse_ranges(o[field]):
                ea = base + a
                if ida_segment.getseg(ea) is None:
                    continue
                starts.setdefault(ea, []).extend(banner_lines(o, section, a, b, base, len(kit.objects), meta))
                if o["extent_is_hypothesis"] == "1" and b > a:
                    end_ea = ida_bytes.get_item_head(base + b - 1)
                    ends.setdefault(end_ea, []).append(
                        u"; %s[BFME2] end %s %s 0x%08X (end is a hypothesis)" % (BOX_BOT, o["object"], section, base + b))
    old_starts = {int(k, 16) + base for k in st.data.get("banners", [])}
    old_ends = {int(k, 16) + base for k in st.data.get("ends", [])}
    for i, ea in enumerate(sorted(set(starts) | old_starts)):
        if i % 2000 == 0 and prog.check():
            return
        old = read_extra(ea, ida_lines.E_PREV)
        user, pos = split_kit_lines(old, BANNER_TOPS, BANNER_CONT)
        new = user[:pos] + starts.get(ea, []) + user[pos:]
        counts.bump("banners_written" if write_extra(ea, ida_lines.E_PREV, old, new) else "banners_unchanged")
    for ea in sorted(set(ends) | old_ends):
        old = read_extra(ea, ida_lines.E_NEXT)
        user, pos = split_kit_lines(old, END_TOPS, ())
        new = user[:pos] + ends.get(ea, []) + user[pos:]
        counts.bump("end_markers_written" if write_extra(ea, ida_lines.E_NEXT, old, new) else "end_markers_unchanged")
    st.data["banners"] = sorted(hx(ea - base) for ea in starts)
    st.data["ends"] = sorted(hx(ea - base) for ea in ends)


def phase_fieldparse(kit, st, base, counts):
    tables = [r for r in kit.rows if r["kind"] == "table"]
    if not tables:
        return
    if not type_exists("FieldParse"):
        if idc.parse_decls(FIELDPARSE_DECL, idc.PT_SILENT) != 0:
            log("FieldParse: could not create the local type; tables skipped")
            return
        counts.bump("fieldparse_type_created")
    for r in tables:
        rva = int(r["rva"], 16)
        ea = base + rva
        if ida_segment.getseg(ea) is None:
            continue
        rec = st.rec(rva)
        if ida_nalt.is_userti(ea) and not rec.get("t"):
            counts.bump("tables_user_typed_kept")
            continue
        if r["fmt"].isdigit():
            n = int(r["fmt"])
        else:
            n = 0
            for i in range(512):
                if ida_bytes.get_dword(ea + 16 * i) == 0:
                    n = i + 1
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


def apply_all(kit, st, meta, base):
    counts = Counts()
    failures = []
    prog = Progress()
    try:
        prog.step("waiting for auto-analysis")
        ida_auto.auto_wait()
        if ida_undo is not None:
            try:
                ida_undo.create_undo_point("bfme2_import", "BFME2 kit import")
            except TypeError:
                ida_undo.create_undo_point(b"bfme2_import")
        if st.first_run:
            prog.step("recording names that predate the kit")
            phase_pre_user(kit, st, base)
        prog.step("functions (%d ledger entry points)" % len(kit.func_rvas))
        phase_functions(kit, st, base, counts, prog)
        ida_auto.auto_wait()
        if not prog.check():
            prog.step("names (%d addresses)" % len(kit.vas))
            phase_names(kit, st, base, counts, prog, failures)
        blocks = build_blocks(kit, base) if WRITE_COMMENTS else {}
        if FORMAT_VTABLES and not prog.check():
            prog.step("vtables")
            phase_vtables(kit, st, base, counts, blocks)
        if WRITE_COMMENTS and not prog.check():
            prog.step("comments")
            phase_comments(kit, st, base, counts, blocks, prog)
        if not prog.check():
            prog.step("colours")
            phase_colors(kit, st, base, counts)
        if BUILD_FOLDERS and not prog.check():
            prog.step("folders")
            phase_folders(kit, st, base, counts, prog)
        if WRITE_BANNERS and not prog.check():
            prog.step("banners")
            phase_banners(kit, st, base, counts, meta, prog)
        if FORMAT_FIELDPARSE and not prog.check():
            prog.step("FieldParse tables")
            phase_fieldparse(kit, st, base, counts)
        if st.first_run:
            st.data["types"] = local_type_hashes()
        else:
            cur = local_type_hashes()
            if "FieldParse" in cur:
                st.data["types"]["FieldParse"] = cur["FieldParse"]
        m = st.data["meta"]
        m.update({k: meta.get(k, "") for k in ("kit_version", "map_snapshot", "verdict_sha", "retail_sha256", "main_sha")})
        m["tsv_sha256"] = meta.get("tsv_sha256") or {}
        m["runs"] = int(m.get("runs") or 0) + 1
        st.save()
    finally:
        prog.close()
    if prog.cancelled:
        log("cancelled; the work done so far is recorded and the next run continues it")
    log("=== import summary ===")
    for key in sorted(counts):
        log("  %-28s %d" % (key, counts[key]))
    if st.data["bounds"]:
        log("  IDA disagrees with %d ledger function bounds (first: %s)" % (
            len(st.data["bounds"]), ", ".join(b["rva"] for b in st.data["bounds"][:5])))
    for f in failures:
        log("  set_name failed: " + f)
    return counts


# --------------------------------------------------------------------------
# Interactive UI: chooser, hotkeys, marks, export
# --------------------------------------------------------------------------
def describe(rva):
    kit, base, meta = _UI["kit"], _UI["base"], _UI["meta"]
    row = kit.row_for(rva)
    o = kit.object_for(row and int(row["rva"], 16) or rva)
    name = ida_name.get_name(base + rva) or ""
    lines = ["[BFME2] 0x%08X (rva 0x%08X) %s" % (base + rva, rva, name)]
    if o:
        lines.append("  object  %s %s %s  ev=%s link=%s  %s PROVEN / %s MATCH / %s PARTIAL / %s MISSING" % (
            o["layout_idx"], o["object"], o["tu"] or o["path"], o["ev"] or "-", o["link_index"] or "-",
            o["PROVEN"], o["MATCH"], o["PARTIAL"], o["MISSING"]))
        for label, key in (("prev", "prev_obj"), ("next", "next_obj")):
            n = kit.obj.get(o[key])
            if n:
                lines.append("  %s    %s %s %s" % (label, n["layout_idx"], n["object"], n["tu"] or n["path"]))
    else:
        lines.append("  object  (unassigned)")
    if row:
        v = row["verdict"] or "NO_SOURCE"
        if v == "MATCH" and row["proven"] == "1":
            v = "MATCH* (proven)"
        elif v == "PARTIAL" and row["pct"]:
            v = "PARTIAL %s%%" % row["pct"]
        lines.append("  verdict %s" % v)
        if row["src"] and ":" in row["src"]:
            path, line = row["src"].rsplit(":", 1)
            ref = meta.get("verdict_sha") or meta.get("main_sha") or "main"
            lines.append("  source  %s/blob/%s/src/%s#L%s" % (meta.get("repo_url") or "", ref, path, line))
    return "\n".join(lines)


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


def current_rva():
    ea = ida_kernwin.get_screen_ea()
    fn = ida_funcs.get_func(ea)
    return (fn.start_ea if fn else ea) - _UI["base"]


def where_am_i():
    text = describe(current_rva())
    print(text)
    if copy_to_clipboard(text):
        log("copied to the clipboard")


def next_todo():
    kit, base = _UI["kit"], _UI["base"]
    rva = current_rva()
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
    base = _UI["base"]
    ea = ida_bytes.get_item_head(ida_kernwin.get_screen_ea())
    note = ida_kernwin.ask_str("", 0, "BFME2 %s at 0x%X - note (optional)" % (kind, ea))
    if note is None:
        return
    note = _CTRL.sub(" ", note).strip()[:200]
    idx = ida_lines.E_PREV if kind == "obj_start" else ida_lines.E_NEXT
    old = read_extra(ea, idx)
    tag = MARK_PREFIX + kind
    new = [l for l in old if not l.startswith(tag)] + [("%s %s" % (tag, note)).rstrip()]
    write_extra(ea, idx, old, new)
    st = State.load()
    rva = hx(ea - base)
    st.data["marks"] = [m for m in st.data["marks"] if not (m["rva"] == rva and m["kind"] == kind)]
    st.data["marks"].append({"rva": rva, "kind": kind, "note": note})
    st.save()
    log("marked %s at %s" % (kind, rva))


def export_findings():
    d = kit_dir()
    if d not in sys.path:
        sys.path.insert(0, d)
    import bfme2_export_findings_ida
    bfme2_export_findings_ida.run(interactive=True)


def show_objects():
    kit, base = _UI["kit"], _UI["base"]
    K = ida_kernwin.Choose

    class ObjectsChooser(K):
        def __init__(self):
            cols = [["#", 5 | K.CHCOL_DEC], ["start", 10 | K.CHCOL_HEX], ["end", 10 | K.CHCOL_HEX],
                    ["object", 10], ["tu/path", 40], ["ev", 6], ["conf", 6], ["hyp", 4],
                    ["fns", 5 | K.CHCOL_DEC], ["bytes", 8 | K.CHCOL_DEC], ["P/M/Pa/Mi/W", 16],
                    ["link", 6 | K.CHCOL_DEC], ["dlink", 6], ["inv", 3], ["contradictions", 30]]
            K.__init__(self, "BFME2 Objects", cols)
            self.items, self.eas = [], []
            for o in kit.objects:
                rs = parse_ranges(o["text_ranges"]) or parse_ranges(o["rdata_ranges"]) or [(0, 0)]
                a, b = rs[0][0], rs[-1][1]
                self.eas.append(base + a)
                self.items.append([o["layout_idx"], "%08X" % (base + a), "%08X" % (base + b), o["object"],
                                   o["tu"] or o["path"], o["ev"], o["conf"],
                                   "yes" if o["extent_is_hypothesis"] == "1" else "no",
                                   o["owned_functions"], o["owned_bytes"],
                                   "/".join(o[k] for k in ("PROVEN", "MATCH", "PARTIAL", "MISSING", "WRONG")),
                                   o["link_index"], o["link_delta"], "!" if o["link_inversion"] == "1" else "",
                                   o["contradictions"]])

        def OnGetSize(self):
            return len(self.items)

        def OnGetLine(self, n):
            return self.items[n]

        def OnSelectLine(self, n):
            ida_kernwin.jumpto(self.eas[n])
            return (K.NOTHING_CHANGED,)

    _UI["chooser"] = ObjectsChooser()
    _UI["chooser"].Show()


ACTIONS = (
    ("bfme2:objects", "BFME2 Objects...", show_objects, None),
    ("bfme2:where", "Where am I", where_am_i, "Ctrl-Shift-B"),
    ("bfme2:next", "Next MISSING/PARTIAL in this .obj", next_todo, "Ctrl-Shift-N"),
    ("bfme2:mark_start", "Mark object start here", lambda: mark_boundary("obj_start"), None),
    ("bfme2:mark_end", "Mark object end here", lambda: mark_boundary("obj_end"), None),
    ("bfme2:export", "Export findings...", export_findings, None),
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

    for aid, label, fn, key in ACTIONS:
        ida_kernwin.unregister_action(aid)
        ida_kernwin.register_action(ida_kernwin.action_desc_t(aid, label, Handler(fn), key, label, -1))
        ida_kernwin.attach_action_to_menu("Edit/BFME2/", aid, ida_kernwin.SETMENU_APP)
    log("Edit -> BFME2 ready (Ctrl-Shift-B where am I, Ctrl-Shift-N next to do)")


# --------------------------------------------------------------------------
def main():
    meta = dict(KIT_META)
    if not meta.get("retail_sha256"):
        log("KIT_META is empty: run the generated kit's bfme2_import_ida.py, not the template")
        return None
    if not verify_input(meta):
        return None
    try:
        paths = None
        if LIVE_FETCH:
            try:
                paths, meta = live_fetch(meta)
            except Exception as exc:
                log("LIVE FETCH FAILED (%s); using the local kit files" % (exc,))
        if paths is None:
            paths = local_paths(meta)
        kit = KitData.load(paths)
    except KitError as exc:
        log("ERROR: %s" % exc)
        return None
    base = ida_nalt.get_imagebase()
    _UI.update(kit=kit, base=base, meta=meta)
    st = State.load()
    same = st.data["meta"].get("tsv_sha256") == (meta.get("tsv_sha256") or {}) and not st.first_run
    if UI_ONLY or (same and not batch_mode() and ida_kernwin.ask_yn(
            ida_kernwin.ASKBTN_YES, "HIDECANCEL\nThis kit is already applied.\n\nYes: only restore Edit -> BFME2\n"
                                    "No: apply it again") == ida_kernwin.ASKBTN_YES):
        register_ui()
        return None
    counts = apply_all(kit, st, meta, base)
    register_ui()
    return counts


if __name__ == "__main__":
    main()
