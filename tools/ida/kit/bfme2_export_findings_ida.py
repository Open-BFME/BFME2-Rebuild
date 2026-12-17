# -*- coding: utf-8 -*-
"""Export what you changed in the IDB since the BFME2 kit import (bfme2-findings/1).

Run it from Edit -> BFME2 -> Export findings..., or File -> Script file... on
this file. It writes bfme2_findings_<map8>_<UTC>.json next to the IDB; drop that
file on a new "IDA/Ghidra findings" issue.

The export is a diff against the baseline the importer stored in the netnode
"$ bfme2.kit", so nothing the kit wrote, and nothing the database already held
before the first Apply, shows up as yours:

  renames     user names that differ from the ledger name (and names you added);
              names that existed before the kit ran, IDA's own j_/_N variants
              of existing names and FLIRT names are skipped
  moves       functions dragged from one /BFME2/text/ .obj folder to another
  splits      functions in folders you created under /BFME2/text/
  assignments explicit .obj or source file (.cpp / .h) assignments recorded via
              Edit -> BFME2 -> Assign to .obj... / Assign to source file...
  boundaries  Mark object start/end lines, and function bounds you changed
              since the kit's baseline
  types       local types that are new or changed since the import
  prototypes  function prototypes you set (pre-existing prototypes and the ones
              IDA derived from a name the kit applied are skipped)
  notes       your function comments (only with EXPORT_NOTES = True)

run(include_pre_existing=True) also exports names and prototypes you had typed
before the first Apply (flagged "pre_kit": true). The "skipped" block counts
everything left out and why.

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
try:
    import ida_dirtree
except ImportError:  # IDA 7.4 - 7.6 or outside IDA
    ida_dirtree = None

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
    ("hexrays_local", re.compile(r"(?:^|[;\s])v\d+\s*=\s*(?!\d+\s*,)")),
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
    nn = ida_netnode.netnode(NETNODE, 0, False)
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


def proto_hash(ea):
    get_type = getattr(idc, "get_type", None)
    decl = (get_type(ea) if get_type else None) or ida_typeinf.print_type(ea, ida_typeinf.PRTYPE_1LINE) or ""
    return hashlib.sha1(decl.encode("utf-8")).hexdigest()[:16]


_AUTO_SUFFIX = re.compile(r"^(.+?)_\d+$")


def auto_variant_base(name):
    """`j_malloc`, `malloc_0`, `j_abs_0` -> the name IDA derived them from; None for anything else."""
    base = name
    while base.startswith("j_") and len(base) > 2:
        base = base[2:]
    m = _AUTO_SUFFIX.match(base)
    if m:
        base = m.group(1)
    return base if base != name else None


# --------------------------------------------------------------------------
# Collection
# --------------------------------------------------------------------------
def _has_baseline(state):
    """True when Apply has recorded a pre-kit snapshot (or legacy v2 Apply state)."""
    if not state:
        return False
    meta = state.get("meta") or {}
    if meta.get("snapshotted"):
        return True
    # Legacy v2 databases had no `snapshotted` flag, only `runs` / `pre_user` / `ea`.
    return bool(meta.get("runs") or state.get("ea") or state.get("pre_names") is not None or state.get("pre_user") is not None)


HEADER_EXTS = (".h", ".hh", ".hpp", ".hxx", ".inl", ".inc")
SOURCE_EXTS = (".cpp", ".c", ".cc", ".cxx", ".m", ".mm", ".asm", ".s")
_RVA_RX = re.compile(r"^0x[0-9A-Fa-f]{1,8}\Z")


def classify_source_kind(path, explicit=None):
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


def _collect_assignments(state, ea_map, note_scrub):
    out = []
    raw = state.get("assignments") or {}
    if not isinstance(raw, dict):
        return out
    for key in sorted(raw):
        entry = raw.get(key)
        if not isinstance(entry, dict) or not _RVA_RX.match(str(key)):
            continue
        rva = hx(int(str(key), 16))
        obj_raw = _CTRL.sub(" ", str(entry.get("object") or "")).strip()[:160]
        src_raw = _CTRL.sub(" ", str(entry.get("source_file") or "")).strip().replace("\\", "/")[:260]
        obj_val, dropped = scrub(obj_raw)
        note_scrub("assignments", dropped)
        src_val, dropped = scrub(src_raw)
        note_scrub("assignments", dropped)
        if not obj_val and not src_val:
            continue
        rec_base = ea_map.get(rva) or {}
        kind = entry.get("kind")
        if kind not in ("code", "data"):
            kind = "code" if rec_base.get("k") == "code" else "data"
        item = {
            "rva": rva,
            "kind": kind,
            "prev_object": _CTRL.sub(" ", str(entry.get("prev_object") if "prev_object" in entry else rec_base.get("o", ""))).strip()[:160],
            "prev_source_file": _CTRL.sub(" ", str(entry.get("prev_source_file") or "")).strip().replace("\\", "/")[:260],
            "source": "human",
        }
        if obj_val:
            item["object"] = obj_val
        if src_val:
            item["source_file"] = src_val
            item["source_kind"] = classify_source_kind(src_val, entry.get("source_kind"))
        note_raw = _CTRL.sub(" ", str(entry.get("note") or "")).strip()[:NOTE_CAP]
        if note_raw:
            note_val, dropped = scrub(note_raw)
            note_scrub("assignments", dropped)
            if note_val:
                item["note"] = note_val
        out.append(item)
    return sorted(out, key=lambda r: r["rva"])


def collect(state, base, include_pre_existing=False):
    state = state or {}
    has_base = _has_baseline(state)
    ea_map = state.get("ea", {})
    pre_names = state.get("pre_names")
    if pre_names is None:  # v2 baseline: only user names outside the ledger were recorded
        legacy = state.get("pre_user") or {}
        pre_names = {k: v for k, v in (legacy.items() if isinstance(legacy, dict) else ((k, None) for k in legacy))}
    pre_protos = state.get("pre_protos") or {}
    pre_bounds = state.get("pre_bounds") or {}
    post_bounds = state.get("post_bounds") or {}
    folders = state.get("folders", {})
    scrubbed, skipped = {}, {}

    def note_scrub(kind, dropped):
        for _reason, n in dropped.items():
            scrubbed[kind] = scrubbed.get(kind, 0) + n

    def skip(reason):
        skipped[reason] = skipped.get(reason, 0) + 1

    assignments = _collect_assignments(state, ea_map, note_scrub)

    # Marks/assignments-only explorer mode (marked/assigned before any Apply, and not include_pre_existing):
    # never dump pre-existing IDB names, prototypes or types without a snapshot baseline (P0).
    if not has_base and not include_pre_existing:
        boundaries = []
        for m in state.get("marks", []):
            ea = base + int(m["rva"], 16)
            idx = ida_lines.E_PREV if m["kind"] == "obj_start" else ida_lines.E_NEXT
            if any(l.startswith(MARK_PREFIX + m["kind"]) for l in read_extra(ea, idx)):
                boundaries.append({"rva": m["rva"], "kind": m["kind"], "note": m.get("note", ""), "source": "human"})
        return {
            "renames": [], "moves": [], "splits": [], "assignments": assignments,
            "boundaries": sorted(boundaries, key=lambda r: (r["rva"], r["kind"])),
            "types": [], "prototypes": [], "notes": [],
            "scrubbed": dict(sorted(scrubbed.items())), "skipped": {"no_apply_baseline": 1},
        }

    # Only compare IDA auto-variants (j_* / *_N) against pre-existing & kit names, NOT newly typed user names!
    known = {v for v in pre_names.values() if v}
    for rec in ea_map.values():
        for fld in ("n", "l"):
            if rec.get(fld):
                known.add(rec[fld])

    def ida_variant(name, ea):
        b = auto_variant_base(name)
        return b is not None and b in known

    def human_name(key, ea, cur, rec):
        """None if CUR is the user's own edit worth exporting, else the reason it is not."""
        if not cur or not is_user_name(ea):
            return "dummy"
        if rec is not None and (cur == rec.get("n") or cur == rec.get("l")):
            return "kit"
        pre = pre_names.get(key)
        was_pre = (key in pre_names and pre in (None, cur)) or (rec is not None and cur == rec.get("u"))
        if is_lib(ea):
            # Skip untouched FLIRT library names; export if the analyst renamed a false-positive FLIRT function.
            if was_pre or not has_base:
                return "flirt"
        if was_pre:
            return None if include_pre_existing else "pre_existing"
        if ida_variant(cur, ea) and not include_pre_existing:
            return "ida_auto_variant"
        return None

    renames = []
    for key, rec in ea_map.items():
        ea = base + int(key, 16)
        cur = ida_name.get_name(ea) or ""
        why = human_name(key, ea, cur, rec)
        if why:
            if why != "dummy" and why != "kit":
                skip("renames_" + why)
            continue
        renames.append({"rva": key, "kind": rec.get("k", "code"), "old": rec.get("l", ""), "new": cur,
                        "demangled": demangle(cur), "pre_kit": cur == pre_names.get(key) or cur == rec.get("u")})
    for ea, name in idautils.Names():
        if ea < base:
            continue
        key = hx(ea - base)
        if key in ea_map:
            continue
        why = human_name(key, ea, name, None)
        if why:
            if why != "dummy":
                skip("renames_" + why)
            continue
        fn = ida_funcs.get_func(ea)
        renames.append({"rva": key, "kind": "code" if fn and fn.start_ea == ea else "data", "old": "",
                        "new": name, "demangled": demangle(name),
                        "pre_kit": (not has_base) or (pre_names.get(key) == name)})

    moves, split_members, boundaries, prototypes, notes = [], {}, [], [], []
    dt = ida_dirtree.get_std_dirtree(ida_dirtree.DIRTREE_FUNCS) if ida_dirtree is not None else None
    for fea in idautils.Functions():
        if fea < base:
            continue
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
        baseline = post_bounds.get(key) or rec.get("fb") or pre_bounds.get(key)
        if baseline is not None and fn is not None:
            now = [fn.start_ea - base, fn.end_ea - base]
            if now != list(baseline):
                b = {"rva": key, "kind": "func_bounds", "ida_start": hx(now[0]), "ida_end": hx(now[1]),
                     "source": "human"}
                if rec.get("s"):
                    b["ledger_end"] = hx(int(key, 16) + int(rec["s"]))
                boundaries.append(b)
        if ida_nalt.is_userti(fea):
            h = proto_hash(fea)
            if h == rec.get("pt") or rec.get("t"):
                skip("prototypes_kit")
            elif h == pre_protos.get(key) and not include_pre_existing:
                skip("prototypes_pre_existing")
            else:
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
    if has_base:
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
        "assignments": assignments,
        "boundaries": sorted(boundaries, key=lambda r: (r["rva"], r["kind"])),
        "types": sorted(types, key=lambda r: r["name"]),
        "prototypes": sorted(prototypes, key=lambda r: r["rva"]),
        "notes": sorted(notes, key=lambda r: r["rva"]),
        "scrubbed": dict(sorted(scrubbed.items())),
        "skipped": dict(sorted(skipped.items())),
    }


def input_sha256():
    raw = ida_nalt.retrieve_input_file_sha256()
    if isinstance(raw, (bytes, bytearray)) and len(raw) == 32:
        return bytes(raw).hex()
    if isinstance(raw, (bytes, bytearray)):
        raw = bytes(raw).decode("ascii", "replace")
    return (raw or "").strip().lower()


def build_document(state, base, include_pre_existing=False):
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
    doc["include_pre_existing"] = bool(include_pre_existing)
    doc.update(collect(state, base, include_pre_existing))
    return doc


def dumps(doc):
    return json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=False) + "\n"


def run(interactive=None, out_dir=None, now=None, include_pre_existing=False):
    self_check()
    if interactive is None:
        interactive = not ida_kernwin.cvar.batch
    state = load_state()
    if not state:
        if include_pre_existing:
            state = {"meta": dict(KIT_META), "ea": {}, "marks": [], "assignments": {}, "folders": {},
                     "bounds": [], "types": {}}
        else:
            log("no kit baseline in this IDB; run Edit -> BFME2 -> Apply Annotations first, "
                "or use 'Export findings (incl. my pre-existing names)...' to export your existing IDB names")
            return None
    meta = state.setdefault("meta", {})
    if interactive and "author" not in meta:
        handle = ida_kernwin.ask_str("", 0, "GitHub handle for credit (optional, asked once)")
        if handle is not None:
            meta["author"] = re.sub(r"[^A-Za-z0-9-]", "", handle)[:39]
            if _has_baseline(state) or state.get("marks") or state.get("assignments"):
                save_state(state)
    base = ida_nalt.get_imagebase()
    doc = build_document(state, base, include_pre_existing)
    stamp = time.strftime("%Y%m%dT%H%MZ", time.gmtime(now))
    name = "bfme2_findings_%s_%s.json" % ((meta.get("map_snapshot") or "nomap")[:8], stamp)
    if out_dir is None:
        out_dir = os.path.dirname(idc.get_idb_path()) or os.getcwd()
    path = os.path.join(out_dir, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dumps(doc))
    counts = ", ".join("%d %s" % (len(doc[k]), k) for k in
                       ("renames", "moves", "splits", "assignments", "boundaries", "types", "prototypes", "notes"))
    log("findings: %s" % counts)
    if doc["scrubbed"]:
        log("scrubbed lines (dropped, not exported): %s" % doc["scrubbed"])
    if doc["skipped"]:
        log("not yours, so not exported: %s" % doc["skipped"])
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
