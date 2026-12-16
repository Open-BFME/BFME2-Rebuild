# -*- coding: utf-8 -*-
"""Export what you changed in the IDB since the BFME2 kit import (bfme2-findings/1).

Run it from Edit -> BFME2 -> Export findings..., or File -> Script file... on
this file. It writes bfme2_findings_<map8>_<UTC>.json next to the IDB; drop that
file on a new "IDA/Ghidra findings" issue.

The export is a diff against the baseline the importer stored in the netnode
"$ bfme2.kit", so nothing the kit wrote shows up as yours:

  renames     user names that differ from the ledger name (and names you added)
  moves       functions dragged from one /BFME2/text/ .obj folder to another
  splits      functions in folders you created under /BFME2/text/
  boundaries  Mark object start/end lines, and function bounds you changed
  types       local types that are new or changed since the import
  prototypes  function prototypes you set
  notes       your function comments (only with EXPORT_NOTES = True)

Zero binary bytes by construction: this module never calls an API that reads
program bytes, disassembly or decompiler output (a self-check refuses to run
otherwise), numbers are RVAs and sizes only, and a scrubber drops any hex-dump,
disassembly or decompiler-local line from types and notes, reporting the count.
"""
from __future__ import print_function

import hashlib
import json
import os
import re
import sys
import time
import zlib

try:
    import ida_bytes
    import ida_dirtree
    import ida_funcs
    import ida_kernwin
    import ida_lines
    import ida_nalt
    import ida_name
    import ida_netnode
    import ida_typeinf
    import idautils
    import idc
except ImportError:  # outside IDA; the unit tests install fakes first
    ida_bytes = None

KIT_META = {}  # @@KIT_META@@

EXPORT_NOTES = False      # also export your own function comment lines
NOTE_CAP = 2048
SCHEMA = "bfme2-findings/1"
NETNODE = "$ bfme2.kit"
STATE_TAG = "k"
TEXT_ROOT = "/BFME2/text/"
MARK_PREFIX = "; [BFME2-MARK] "
MAX_EXTRA = 400

# Names of APIs that read program bytes, listings or decompiler output.
FORBIDDEN_NAMES = (
    "get_bytes", "get_byte", "get_word", "get_dword", "get_qword", "get_db_byte",
    "get_original_byte", "get_wide_byte", "get_wide_word", "get_wide_dword", "get_strlit_contents",
    "generate_disasm_line", "generate_disassembly", "GetDisasm", "print_insn_mnem", "print_operand",
    "decode_insn", "ida_ua", "ida_hexrays", "decompile", "tag_remove",
)

_SCRUBBERS = (
    ("hexdump", re.compile(r"(?:\b[0-9A-Fa-f]{2}\b[ \t]+){8,}")),
    ("listing", re.compile(r"(?i)\.(?:text|rdata|data|bss|idata):[0-9a-f]{6,8}")),
    ("disasm", re.compile(
        r"(?i)^\s*(?:[0-9a-f]{6,8}\s+)?(?:mov|movzx|movsx|lea|push|pop|call|jmp|j[a-z]{1,3}|cmp|test|add|sub|"
        r"xor|and|or|imul|idiv|shl|shr|sar|inc|dec|ret|retn|fld|fstp|fild|fmul|fadd)\s+"
        r"(?:e?[abcd]x|e?[sd]i|e?[sb]p|[abcd][lh]|st\(?\d|xmm\d|dword|word|byte|qword|offset|large|\[|"
        r"[0-9a-f]+h\b|0x[0-9a-f]+|(?:sub|loc|off|unk|byte|dword|j)_[0-9a-f]+)")),
    ("hexrays_local", re.compile(r"\bv\d+\b.*=")),
)
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def log(msg):
    print("[BFME2] " + msg)


def hx(v):
    return "0x%08X" % v


# --------------------------------------------------------------------------
# Zero-binary-bytes guarantee
# --------------------------------------------------------------------------
def _code_names(code):
    names = set(code.co_names)
    for const in code.co_consts:
        if hasattr(const, "co_names"):
            names |= _code_names(const)
    return names


def self_check(source=None):
    """Refuse to run if this module's code references any byte/listing/decompiler API."""
    if source is None:
        try:
            with open(__file__, encoding="utf-8") as f:
                source = f.read()
        except (NameError, IOError, OSError):
            source = None
    if source is not None:
        names = _code_names(compile(source, "bfme2_export_findings_ida", "exec"))
    else:
        names = set()
        for obj in list(globals().values()):
            code = getattr(obj, "__code__", None)
            if code is not None:
                names |= _code_names(code)
    bad = sorted(names & set(FORBIDDEN_NAMES))
    if bad:
        raise RuntimeError("zero-binary-bytes self-check failed: " + ", ".join(bad))
    return True


def scrub(text):
    """Drop hex-dump, listing, disassembly and decompiler-local lines; report what went."""
    kept, dropped = [], {}
    for line in (text or "").split("\n"):
        line = _CTRL.sub(" ", line)
        reason = next((name for name, rx in _SCRUBBERS if rx.search(line)), None)
        if reason:
            dropped[reason] = dropped.get(reason, 0) + 1
        else:
            kept.append(line)
    return "\n".join(kept).strip("\n"), dropped


# --------------------------------------------------------------------------
# Baseline
# --------------------------------------------------------------------------
def load_state():
    nn = ida_netnode.netnode(NETNODE, 0, True)
    blob = nn.getblob(0, STATE_TAG)
    if not blob:
        return None
    return json.loads(zlib.decompress(blob).decode("utf-8"))


def save_state(data):
    raw = zlib.compress(json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8"), 9)
    nn = ida_netnode.netnode(NETNODE, 0, True)
    nn.delblob(0, STATE_TAG)
    nn.setblob(raw, 0, STATE_TAG)


def is_user_name(ea):
    return bool(ida_bytes.has_user_name(ida_bytes.get_full_flags(ea)))


def is_lib(ea):
    fn = ida_funcs.get_func(ea)
    return bool(fn and fn.start_ea == ea and (fn.flags & ida_funcs.FUNC_LIB))


def demangle(name):
    try:
        return ida_name.demangle_name(name, 0) or ""
    except Exception:
        return ""


def dt_parent(dt, ea):
    cur = dt.find_entry(ida_dirtree.direntry_t(ea, False))
    if not cur.valid():
        return None
    return dt.get_abspath(dt.get_parent_cursor(cur)) or "/"


def read_extra(ea, base_idx):
    out = []
    for i in range(MAX_EXTRA):
        s = ida_lines.get_extra_cmt(ea, base_idx + i)
        if not isinstance(s, str):
            break
        out.append(s)
    return out


def local_types():
    out = {}
    try:
        limit = ida_typeinf.get_ordinal_limit(None)
    except AttributeError:
        limit = ida_typeinf.get_ordinal_qty(None) + 1
    for o in range(1, limit):
        name = ida_typeinf.get_numbered_type_name(None, o)
        if name:
            out[name] = o
    return out


def is_kit_line(line):
    return line == "[BFME2]" or line.startswith("[BFME2] ")


# --------------------------------------------------------------------------
# Collection
# --------------------------------------------------------------------------
def collect(state, base):
    ea_map = state.get("ea", {})
    pre_user = state.get("pre_user") or {}
    if isinstance(pre_user, list):
        pre_user = {k: None for k in pre_user}
    folders = state.get("folders", {})
    scrubbed = {}

    def note_scrub(kind, dropped):
        for _reason, n in dropped.items():
            scrubbed[kind] = scrubbed.get(kind, 0) + n

    renames = []
    for key, rec in ea_map.items():
        ea = base + int(key, 16)
        cur = ida_name.get_name(ea) or ""
        if not cur or not is_user_name(ea) or is_lib(ea):
            continue
        if cur == rec.get("n") or cur == rec.get("l"):
            continue
        renames.append({"rva": key, "kind": rec.get("k", "code"), "old": rec.get("l", ""), "new": cur,
                        "demangled": demangle(cur), "pre_kit": cur == rec.get("u")})
    for ea, name in idautils.Names():
        key = hx(ea - base)
        if key in ea_map or not is_user_name(ea) or is_lib(ea):
            continue
        if key in pre_user and pre_user[key] in (None, name):
            continue
        fn = ida_funcs.get_func(ea)
        renames.append({"rva": key, "kind": "code" if fn and fn.start_ea == ea else "data", "old": "",
                        "new": name, "demangled": demangle(name), "pre_kit": False})

    moves, split_members, boundaries, prototypes, notes = [], {}, [], [], []
    dt = ida_dirtree.get_std_dirtree(ida_dirtree.DIRTREE_FUNCS)
    for fea in idautils.Functions():
        key = hx(fea - base)
        rec = ea_map.get(key, {})
        parent = dt_parent(dt, fea) if dt is not None else None
        if parent and parent.startswith(TEXT_ROOT) and parent != rec.get("f"):
            if parent in folders:
                moves.append({"rva": key, "from": rec.get("o", ""), "to": folders[parent],
                              "to_folder": parent[len(TEXT_ROOT):]})
            else:
                split_members.setdefault(parent, []).append(key)
        fn = ida_funcs.get_func(fea)
        if "fb" in rec and fn is not None:
            now = [fn.start_ea - base, fn.end_ea - base]
            if now != rec["fb"]:
                b = {"rva": key, "kind": "func_bounds", "ida_start": hx(now[0]), "ida_end": hx(now[1]),
                     "source": "human"}
                if rec.get("s"):
                    b["ledger_end"] = hx(int(key, 16) + int(rec["s"]))
                boundaries.append(b)
        if ida_nalt.is_userti(fea):
            decl = ida_typeinf.print_type(fea, ida_typeinf.PRTYPE_1LINE | ida_typeinf.PRTYPE_SEMI) or ""
            decl, dropped = scrub(decl)
            note_scrub("prototypes", dropped)
            if decl:
                prototypes.append({"rva": key, "decl": decl})
        if EXPORT_NOTES and fn is not None:
            text = "\n".join(l for rep in (False, True) for l in (ida_funcs.get_func_cmt(fn, rep) or "").split("\n")
                             if l.strip() and not is_kit_line(l))
            text, dropped = scrub(text)
            note_scrub("notes", dropped)
            if text:
                notes.append({"rva": key, "text": text[:NOTE_CAP]})

    splits = []
    for folder in sorted(split_members):
        parent = folder.rsplit("/", 1)[0]
        entry = {"folder": folder[len(TEXT_ROOT):], "rvas": sorted(split_members[folder])}
        if parent in folders:
            entry["within"] = folders[parent]
        splits.append(entry)

    for m in state.get("marks", []):
        ea = base + int(m["rva"], 16)
        idx = ida_lines.E_PREV if m["kind"] == "obj_start" else ida_lines.E_NEXT
        if any(l.startswith(MARK_PREFIX + m["kind"]) for l in read_extra(ea, idx)):
            boundaries.append({"rva": m["rva"], "kind": m["kind"], "note": m.get("note", ""), "source": "human"})

    types = []
    baseline = state.get("types", {})
    for name, ordinal in sorted(local_types().items()):
        decl = idc.print_decls(str(ordinal), ida_typeinf.PDF_DEF_FWD | ida_typeinf.PDF_DEF_BASE) or ""
        plain = idc.print_decls(str(ordinal), 0) or ""
        sha = hashlib.sha1(plain.encode("utf-8")).hexdigest()
        if baseline.get(name) == sha:
            continue
        decl, dropped = scrub(decl)
        note_scrub("types", dropped)
        types.append({"name": name, "decl": decl, "sha1": sha})

    return {
        "renames": sorted(renames, key=lambda r: (r["rva"], r["new"])),
        "moves": sorted(moves, key=lambda r: r["rva"]),
        "splits": splits,
        "boundaries": sorted(boundaries, key=lambda r: (r["rva"], r["kind"])),
        "types": sorted(types, key=lambda r: r["name"]),
        "prototypes": sorted(prototypes, key=lambda r: r["rva"]),
        "notes": sorted(notes, key=lambda r: r["rva"]),
        "scrubbed": dict(sorted(scrubbed.items())),
    }


def input_sha256():
    raw = ida_nalt.retrieve_input_file_sha256()
    if isinstance(raw, (bytes, bytearray)) and len(raw) == 32:
        return bytes(raw).hex()
    if isinstance(raw, (bytes, bytearray)):
        raw = bytes(raw).decode("ascii", "replace")
    return (raw or "").strip().lower()


def build_document(state, base):
    meta = state.get("meta", {})
    doc = {
        "schema": SCHEMA,
        "kit": {"version": meta.get("kit_version", ""), "map_snapshot": meta.get("map_snapshot", ""),
                "verdict_sha": meta.get("verdict_sha", ""),
                "ida_bound_disagreements": len(state.get("bounds", []))},
        "retail_sha256": input_sha256(),
        "imagebase_seen": "0x%X" % base,
        "ida": ida_kernwin.get_kernel_version(),
        "author": meta.get("author", ""),
    }
    doc.update(collect(state, base))
    return doc


def dumps(doc):
    return json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=False) + "\n"


def run(interactive=None, out_dir=None, now=None):
    self_check()
    if interactive is None:
        interactive = not ida_kernwin.cvar.batch
    state = load_state()
    if not state:
        log("no kit baseline in this IDB; run bfme2_import_ida.py first")
        return None
    meta = state.setdefault("meta", {})
    if interactive and "author" not in meta:
        handle = ida_kernwin.ask_str("", 0, "GitHub handle for credit (optional, asked once)")
        meta["author"] = re.sub(r"[^A-Za-z0-9-]", "", handle or "")[:39]
        save_state(state)
    base = ida_nalt.get_imagebase()
    doc = build_document(state, base)
    stamp = time.strftime("%Y%m%dT%H%MZ", time.gmtime(now))
    name = "bfme2_findings_%s_%s.json" % ((meta.get("map_snapshot") or "nomap")[:8], stamp)
    if out_dir is None:
        out_dir = os.path.dirname(idc.get_idb_path()) or os.getcwd()
    path = os.path.join(out_dir, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dumps(doc))
    counts = ", ".join("%d %s" % (len(doc[k]), k) for k in
                       ("renames", "moves", "splits", "boundaries", "types", "prototypes", "notes"))
    log("findings: %s" % counts)
    if doc["scrubbed"]:
        log("scrubbed lines (dropped, not exported): %s" % doc["scrubbed"])
    log("wrote %s" % path)
    log("attach it to %s/issues/new?template=ida-findings.yml" % (
        KIT_META.get("repo_url") or "https://github.com/Open-BFME/BFME2-Rebuild"))
    if interactive and sys.platform == "win32":
        try:
            os.startfile(out_dir)
        except OSError:
            pass
    return path


if __name__ == "__main__":
    run()
