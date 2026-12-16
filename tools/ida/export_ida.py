#!/usr/bin/env python3
"""Build the BFME2 IDA Pro / Ghidra symbol kit from the repository ledger.

The kit is data only. It is generated from config/map.json, config/symbols.json,
an optional progress verdicts.json and the `// FUNCTION:` annotations under src/.
The generator never opens baseline/game.dat or any other binary, and two runs on
the same inputs produce byte-identical output.

    python3 -B tools/ida/export_ida.py --repo . --out OUT [--verdicts verdicts.json]

Outputs (all LF, no timestamps in data files, manifest.json written last):

    bfme2_symbols.tsv           one row per (address, source) with apply/primary flags
    bfme2_objects.tsv           .obj units in .text layout order with boundary evidence
    bfme2_import_ida.py         IDAPython importer (IDA 7.4 - 9.3+)
    bfme2_export_findings_ida.py  IDB -> bfme2-findings/1 JSON exporter
    bfme2_symbols.idc           chunked, comment-preserving IDC fallback
    bfme2_ghidra_symbols.txt    ImportSymbolsScript.py input (<name> <addr> f|l)
    bfme2_import_ghidra.py      Program Tree fragment builder (one fragment per .obj)
    README.txt
    manifest.json
"""
import argparse
import bisect
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile

KIT_VERSION = "2"
KIT_SCHEMA = "bfme2-ida-kit/2"
IMAGE_BASE = 0x400000
REPO_URL = "https://github.com/Open-BFME/BFME2-Rebuild"

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(HERE, "kit")

# Map roles that are function entry points (add_func + function comment + folder).
FUNC_ROLES = ("owned", "comdat", "initializer", "thunk", "icf_fold", "import_thunk", "terminator")

KIND_RANK = {"code": 0, "vtable": 1, "data": 2, "table": 3, "hint": 4}
CLASS_RANK = {"real": 0, "partial": 1, "placeholder": 2}
CONF_RANK = {"high": 0, "medium": 1, "low": 2}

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
IDC_CHUNK = 800
IDC_MAX_NAME = 511
IDC_MAX_CMT = 1000
NAME_OK = re.compile(r"[\x21-\x7e]{1,511}")

# --------------------------------------------------------------------------
# Placeholder classification (P0-3)
# --------------------------------------------------------------------------
# An identifier token is "address-derived" when it embeds an image address.
_RVA_TOKEN = re.compile(r"(?i)rva_?([0-9a-f]{4,8})")
_PREFIX_TOKEN = re.compile(
    r"(?i)(?:^|_)(?:sub|g|vtbl|dup|lib|loc|off|unk|byte|word|dword|qword|stru|flt|dbl|asc|"
    r"nullsub|uw|j|ji|d|h|m|b|eh|thing)_([0-9a-f]{5,8})(?![0-9a-z])")
_SUFFIX_TOKEN = re.compile(r"(?i)_0*([0-9a-f]{6,8})$")
_HEX_LITERAL = re.compile(r"(?i)0x[0-9a-f]{2,}")
_UNWIND_TOKEN = re.compile(r"(?i)^(?:unwind|uw)@?[0-9a-f]{6,8}$")
_TRAILING_HEX = re.compile(r"([0-9A-Fa-f]+)$")
_TRAILING_UPPER = re.compile(r"[0-9A-F]{6,8}$")
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_SPECIAL_OP = re.compile(r"^\?\?(?:_[0-9A-Z]|[0-9A-Z])")
_NEUTRAL = re.compile(r"^(?:S\d+|_?[A-Z]\d*|[A-Z]{1,2})$")


def _has_digit(s):
    return any(ch.isdigit() for ch in s)


def _camel_hex(tok):
    """`bfmeFillCount82DD70`, `Made002CC64B`: identifier with an upper-case hex address suffix."""
    run = _TRAILING_HEX.search(tok)
    if not run or run.start() == 0:
        return False
    r = run.group(1)
    tail = _TRAILING_UPPER.search(r)
    if not tail:
        return False
    hexpart = tail.group(0)
    prefix = r[:len(r) - len(hexpart)]
    # GUID-like runs (`e44c0d298412`) carry digits in front of the tail: not a camel suffix.
    return sum(ch.isdigit() for ch in hexpart) >= 2 and not _has_digit(prefix)


def is_address_token(tok):
    """True when an identifier token embeds an address (Rva0030B395, g_00BC68F0, ...)."""
    m = _RVA_TOKEN.search(tok)
    if m and _has_digit(m.group(1)):
        return True
    m = _PREFIX_TOKEN.search(tok)
    if m and _has_digit(m.group(1)):
        return True
    if _HEX_LITERAL.search(tok) or _UNWIND_TOKEN.search(tok):
        return True
    m = _SUFFIX_TOKEN.search(tok)
    if m and _has_digit(m.group(1)):
        return True
    return _camel_hex(tok)


def name_tokens(name):
    """Split a (possibly MSVC-mangled) name into qualified-name tokens and type-encoding tokens."""
    q = name or ""
    if q.startswith("?"):
        q = _SPECIAL_OP.sub("", q) if _SPECIAL_OP.match(q) else q[1:]
        cut = q.find("@@")
        head, tail = (q, "") if cut < 0 else (q[:cut], q[cut:])
    else:
        head, tail = q, ""
    return _IDENT.findall(head), _IDENT.findall(tail)


def placeholder_class(name, evidence=""):
    """Classify a ledger name as "real", "partial" or "placeholder".

    placeholder: no name, `?:placeholder` evidence, or every meaningful identifier of the
                 qualified name is address-derived (??_7Rva..., g_00..., _vtbl_..., uw_...).
    partial:     a real identifier next to an address-derived one
                 (?getPristine...@Rva000C4069@@, ?rva0001BC90@ios_base@_STL@@).
    real:        no address-derived identifier anywhere.
    """
    if not name or "?:placeholder" in (evidence or "") or _UNWIND_TOKEN.match(name):
        return "placeholder"
    head, tail = name_tokens(name)
    addr = [t for t in head if is_address_token(t)]
    if addr and head and head[0] in addr and _SPECIAL_OP.match(name):
        # ctor/dtor/vtable/RTTI names: the class is the whole identity.
        return "placeholder"
    if not addr:
        return "partial" if any(is_address_token(t) for t in tail) else "real"
    meaningful = [t for t in head if t not in addr and not _NEUTRAL.match(t)]
    return "partial" if meaningful else "placeholder"


def name_is_valid(name):
    return bool(name) and NAME_OK.fullmatch(name) is not None and "|" not in name


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


def clean(value, limit=None):
    """TSV-safe text: no control characters (blocks IDA colour-tag injection), no tabs."""
    s = "" if value is None else str(value)
    s = _CTRL.sub(" ", s)
    if limit is not None and len(s) > limit:
        s = s[:limit - 3] + "..."
    return s


def hx(v):
    return "0x%08X" % v


def parse_ranges(text):
    out = []
    for part in (text or "").split(";"):
        part = part.strip()
        if not part or "-" not in part:
            continue
        a, b = part.split("-", 1)
        try:
            out.append((int(a, 16), int(b, 16)))
        except ValueError:
            continue
    return out


def int_or_none(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def git(repo, *args, check=True):
    proc = subprocess.run(["git", "-C", repo] + list(args), stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE)
    if check and proc.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), proc.stderr.decode("utf-8", "replace").strip()))
    return proc.returncode, proc.stdout.decode("utf-8", "replace")


def short_src(path):
    return path[4:] if path.startswith("src/") else path


def folder_safe(text):
    s = re.sub(r"[\\/]+", "_", clean(text))
    return re.sub(r"\s+", " ", s).strip() or "_"


def abbreviate(names, cap=3):
    names = [n for n in names if n]
    if len(names) <= cap:
        return ",".join(names)
    return ",".join(names[:cap]) + ",+%d" % (len(names) - cap)


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
def load_inputs(repo, verdicts_path=None):
    with open(os.path.join(repo, "config", "map.json"), encoding="utf-8") as f:
        m = json.load(f)
    with open(os.path.join(repo, "config", "symbols.json"), encoding="utf-8") as f:
        s = json.load(f)
    if m.get("snapshot") != s.get("map_snapshot"):
        raise SystemExit("map.json snapshot %r != symbols.json map_snapshot %r"
                         % (m.get("snapshot"), s.get("map_snapshot")))
    retail = s.get("retail_sha256") or ""
    if not re.fullmatch(r"[0-9a-f]{64}", retail):
        raise SystemExit("symbols.json retail_sha256 is missing or malformed: %r" % retail)
    v = None
    if verdicts_path:
        with open(verdicts_path, encoding="utf-8") as f:
            v = json.load(f)
        if not re.fullmatch(r"[0-9a-f]{40}", v.get("sha") or ""):
            raise SystemExit("verdicts.json has no 40-hex 'sha'")
    return m, s, v


def build_src_index(repo, ref):
    """rva -> (path under src/, line) from `// FUNCTION: BFME2 0x...` annotations at `ref`."""
    rc, out = git(repo, "grep", "-n", "-I", "FUNCTION: BFME2 0x", ref, "--", "src", check=False)
    if rc not in (0, 1):
        return None, 0
    index, dups = {}, 0
    pat = re.compile(r"^[^:]*:(src/.+?):(\d+):.*?FUNCTION: BFME2 0x([0-9A-Fa-f]+)")
    for line in sorted(out.splitlines()):
        m = pat.match(line)
        if not m:
            continue
        rva = int(m.group(3), 16)
        loc = (m.group(1), int(m.group(2)))
        if rva in index:
            dups += 1
            index[rva] = min(index[rva], loc)
        else:
            index[rva] = loc
    return index, dups


def resolve_git_context(repo, verdict_sha, ancestry_override):
    _, main_sha = git(repo, "rev-parse", "HEAD")
    main_sha = main_sha.strip()
    _, when = git(repo, "log", "-1", "--format=%ct", "HEAD")
    import datetime
    committed = datetime.datetime.fromtimestamp(int(when.strip()), datetime.timezone.utc)
    ctx = {"main_sha": main_sha, "main_committed_utc": committed.strftime("%Y-%m-%dT%H:%M:%SZ")}
    ancestry = None
    if verdict_sha:
        _, shallow = git(repo, "rev-parse", "--is-shallow-repository", check=False)
        if ancestry_override:
            ancestry = ancestry_override
        elif shallow.strip() != "true":
            rc, _ = git(repo, "merge-base", "--is-ancestor", verdict_sha, "HEAD", check=False)
            if rc == 0:
                _, lag = git(repo, "rev-list", "--count", verdict_sha + "..HEAD")
                ancestry = "ancestor:%d" % int(lag.strip())
            elif rc == 1:
                raise SystemExit("verdict sha %s is not an ancestor of HEAD" % verdict_sha)
        else:
            ancestry = "unknown:shallow"
    ctx["verdict_ancestry"] = ancestry
    return ctx


# --------------------------------------------------------------------------
# Objects (layout order)
# --------------------------------------------------------------------------
def object_layout(m):
    objects = m["objects"]

    def key(o):
        text = parse_ranges(o.get("text_ranges"))
        if text:
            return (0, min(a for a, _ in text), o["object_id"])
        other = []
        for f in ("rdata_ranges", "data_ranges", "bss_ranges"):
            other += parse_ranges(o.get(f))
        if other:
            return (1, min(a for a, _ in other), o["object_id"])
        return (2, 0, o["object_id"])

    return sorted(objects, key=key)


def object_folder(o, idx):
    path = o.get("path") or ""
    if path.startswith("import/"):
        dll = path[len("import/"):].split("!", 1)[0]
        return "/BFME2/imports/" + folder_safe(dll)
    band = (idx // 100) * 100
    base = os.path.basename((o.get("tu") or path or o["object_id"]).replace("\\", "/"))
    return "/BFME2/text/%04d-%04d/%04d %s %s" % (band, band + 99, idx, o["object_id"], folder_safe(base))


# --------------------------------------------------------------------------
# Builder
# --------------------------------------------------------------------------
class Kit:
    def __init__(self, m, s, v, src_index, ctx):
        self.m, self.s, self.v = m, s, v
        self.src_index = src_index or {}
        self.ctx = ctx
        self.stats = {}
        self.objects = {o["object_id"]: o for o in m["objects"]}
        self.layout = object_layout(m)
        self.layout_idx = {o["object_id"]: i for i, o in enumerate(self.layout)}
        self.verdict_sha = (v or {}).get("sha", "")
        self._index_rows()
        self._index_ranges()
        self._index_verdicts()
        self._index_data_items()

    # ---- indexes -------------------------------------------------------
    def _index_rows(self):
        rows = sorted(self.m["rows"], key=lambda r: int(r["rva"], 16))
        self.rows = rows
        self.row_starts = [int(r["rva"], 16) for r in rows]

    def row_containing(self, rva):
        i = bisect.bisect_right(self.row_starts, rva) - 1
        if i < 0:
            return None
        r = self.rows[i]
        start = self.row_starts[i]
        size = int_or_none(r.get("size")) or 0
        return r if start <= rva < start + max(size, 1) else None

    def _index_ranges(self):
        spans = []
        for o in self.layout:
            for f in ("text_ranges", "rdata_ranges", "data_ranges", "bss_ranges"):
                for a, b in parse_ranges(o.get(f)):
                    if b > a:
                        spans.append((a, b, o["object_id"]))
        spans.sort()
        self.spans = spans
        self.span_starts = [a for a, _, _ in spans]

    def object_at(self, rva):
        i = bisect.bisect_right(self.span_starts, rva) - 1
        while i >= 0:
            a, b, oid = self.spans[i]
            if a <= rva < b:
                return oid
            if b <= rva and a < rva - 0x100000:
                break
            i -= 1
        return ""

    def _index_verdicts(self):
        self.verdict = {}
        self.tu_mismatch = 0
        if not self.v:
            return
        for tu, payload in sorted(self.v.get("tus", {}).items()):
            proven = {int(k, 16) for k in payload.get("proven", [])}
            for k, val in payload.get("rows", {}).items():
                rva = int(k, 16)
                status = val[0] if isinstance(val, list) and val else str(val)
                pct = val[1] if isinstance(val, list) and len(val) > 1 else ""
                self.verdict[rva] = (status, pct, rva in proven, tu)

    def _index_data_items(self):
        di = {}
        for item in self.s.get("data_items", []):
            try:
                rva = int(item.get("rva") or "", 16)
            except ValueError:
                continue
            cur = di.get(rva)
            if cur is None or (not cur.get("owner_object") and item.get("owner_object")):
                di[rva] = item
        self.data_items = di

    @staticmethod
    def valid_object(oid):
        return oid not in ("", "unknown", None)

    def owner_of(self, rva):
        """(object, how) for a data address; resolves `code:0x...` owners via map rows (P1-4)."""
        item = self.data_items.get(rva)
        owner = (item or {}).get("owner_object") or ""
        if owner.startswith("code:"):
            try:
                crow = self.row_containing(int(owner[5:], 16))
            except ValueError:
                crow = None
            obj = crow.get("object") if crow else ""
            if self.valid_object(obj):
                return obj, "via-code"
            return "", "via-code-unresolved"
        if owner and owner in self.objects:
            return owner, "direct"
        obj = self.object_at(rva)
        return (obj, "range") if obj else ("", "")

    def owner_via_ctor(self, cands):
        """Vtable owner from the constructors that store it (owner_ctor_rvas)."""
        for _name, e in cands:
            for part in (e.get("owner_ctor_rvas") or "").split("|"):
                try:
                    crow = self.row_containing(int(part, 16))
                except ValueError:
                    continue
                obj = crow.get("object") if crow else ""
                if self.valid_object(obj):
                    return obj, "via-ctor"
        return "", ""

    # ---- symbol rows ---------------------------------------------------
    def _base_row(self, rva, kind, name, cls, obj, section, size, role, conf):
        status, pct, proven, _ = self.verdict.get(rva, ("", "", False, ""))
        src = ""
        if rva in self.src_index:
            p, line = self.src_index[rva]
            src = "%s:%d" % (short_src(p), line)
        return {
            "va": hx(IMAGE_BASE + rva), "rva": hx(rva), "_rva": rva, "section": section,
            "size": "" if size in (None, "") else str(size), "kind": kind,
            "kind_rank": str(KIND_RANK[kind]), "primary": "0", "apply": "0",
            "name_class": cls, "role": role, "name": name, "object": obj or "",
            "raw_object": "", "owner": "", "layout_idx": "", "verdict": status,
            "pct": "" if pct in (None, "") else str(pct), "proven": "1" if proven else "0",
            "src": src, "conf": conf or "", "fmt": "", "cmt": "", "_notes": [], "_evidence": "",
        }

    def code_rows(self):
        out = []
        st = {"code_rows": 0, "raw_object_differs": 0}
        for r in self.rows:
            role = r.get("role") or ""
            name = (r.get("name") or "").strip()
            if role not in FUNC_ROLES and not name:
                continue
            rva = int(r["rva"], 16)
            ev = r.get("name_evidence") or ""
            cls = placeholder_class(name, ev)
            obj = r.get("object") or ""
            obj = obj if self.valid_object(obj) else ""
            row = self._base_row(rva, "code", name, cls, obj, r.get("section") or ".text",
                                 r.get("size"), role, r.get("confidence"))
            raw = r.get("object_id") or ""
            if raw and raw != (r.get("object") or ""):
                row["raw_object"] = raw
                st["raw_object_differs"] += 1
            row["owner"] = "row"
            row["apply"] = "1" if cls != "placeholder" and name else "0"
            aka = [n for n in (r.get("accepted_names") or []) if n and n != name]
            if aka:
                row["_notes"].append("aka=" + abbreviate(aka))
            grade = r.get("placement_grade") or ""
            if grade:
                row["_notes"].append("grade=" + grade)
            row["_evidence"] = ev
            out.append(row)
            st["code_rows"] += 1
        self.stats.update(st)
        return out

    def vtable_rows(self):
        by_rva = {}
        for name, entries in sorted(self.s.get("vtables", {}).items()):
            for e in entries or []:
                try:
                    rva = int(e.get("rva") or "", 16)
                except ValueError:
                    continue
                by_rva.setdefault(rva, []).append((name, e))
        out = []
        collisions = 0
        for rva in sorted(by_rva):
            cands = by_rva[rva]
            if len(cands) > 1:
                collisions += 1

            def rank(c):
                name, e = c
                ev = e.get("evidence") or ""
                return (CLASS_RANK[placeholder_class(name)], CONF_RANK.get(e.get("confidence"), 3),
                        1 if "disagrees" in ev else 0, name)

            cands.sort(key=rank)
            obj, how = self.owner_of(rva)
            if not obj:
                obj, how = self.owner_via_ctor(cands)
            for i, (name, e) in enumerate(cands):
                cls = placeholder_class(name)
                slots = int_or_none(e.get("slots")) or 0
                ev = e.get("evidence") or ""
                row = self._base_row(rva, "vtable", name, cls, obj, ".rdata",
                                     slots * 4 if slots else "", "vtable", e.get("confidence"))
                row["owner"] = how
                row["_evidence"] = ev
                if i == 0:
                    row["apply"] = "1" if cls != "placeholder" else "0"
                    if e.get("confidence") in ("high", "medium") and "disagrees" not in ev and slots:
                        row["fmt"] = str(slots)
                    others = [n for n, _ in cands[1:]]
                    if others:
                        row["_notes"].append("aka=" + abbreviate(others))
                else:
                    row["_notes"].append("shadowed-by=" + cands[0][0])
                if e.get("alias_of"):
                    row["_notes"].append("alias_of=" + e["alias_of"])
                if e.get("owner_class"):
                    row["_notes"].append("class=" + e["owner_class"])
                out.append(row)
        self.stats["vtable_rvas"] = len(by_rva)
        self.stats["vtable_name_collisions"] = collisions
        return out

    def data_rows(self):
        out = []
        st = {"data_proven": 0, "data_unproven_hints": 0, "data_multi_proven": 0}
        for name, payload in sorted(self.s.get("symbols", {}).items()):
            cands = payload.get("candidates", []) if isinstance(payload, dict) else []
            proven = sorted({int(c["rva"], 16): c for c in cands if c.get("proven") and c.get("rva")}.items())
            cls = placeholder_class(name)
            if len(proven) > 1:
                st["data_multi_proven"] += 1
            for i, (rva, c) in enumerate(proven):
                obj, how = self.owner_of(rva)
                di = self.data_items.get(rva) or {}
                row = self._base_row(rva, "data", name, cls, obj, di.get("section") or "",
                                     c.get("size") or di.get("size"), c.get("kind") or "named-data",
                                     c.get("confidence") or "high")
                row["owner"] = how
                row["_evidence"] = "%s:%s" % (c.get("evidence_class", ""), c.get("why", ""))
                if i == 0:
                    row["apply"] = "1" if cls != "placeholder" else "0"
                else:
                    row["_notes"].append("icf-dup-of=" + hx(proven[0][0]))
                if c.get("import_identity"):
                    row["_notes"].append("import=" + c["import_identity"])
                out.append(row)
                st["data_proven"] += 1
            if proven:
                continue
            for c in sorted(cands, key=lambda c: c.get("rva") or ""):
                try:
                    rva = int(c.get("rva") or "", 16)
                except ValueError:
                    continue
                obj, how = self.owner_of(rva)
                di = self.data_items.get(rva) or {}
                row = self._base_row(rva, "hint", name, cls, obj, di.get("section") or "",
                                     c.get("size") or di.get("size"), c.get("kind") or "named-data",
                                     c.get("confidence") or "low")
                row["owner"] = how
                row["_evidence"] = "%s:%s" % (c.get("evidence_class", ""), c.get("why", ""))
                row["_notes"].append("hint=unproven " + c.get("evidence_class", "?"))
                out.append(row)
                st["data_unproven_hints"] += 1
        self.stats.update(st)
        return out

    def table_rows(self):
        out = []
        seen = {}
        unnamed = 0
        for key in sorted(self.s.get("typed_tables", {}), key=lambda k: int(k, 16)):
            entries = self.s["typed_tables"][key]
            if not entries:
                continue
            e = entries[0]
            rva = int(key, 16)
            raw = (e.get("name") or "").strip()
            ident = re.sub(r"[^A-Za-z0-9_]", "_", raw)
            if ident:
                n = seen.get(ident, 0) + 1
                seen[ident] = n
                name = "g_fieldParse_%s" % ident + ("" if n == 1 else "_%d" % n)
            else:
                name = ""
                unnamed += 1
            obj, how = self.owner_of(rva)
            di = self.data_items.get(rva) or {}
            size = int_or_none(di.get("size"))
            count = size // 16 if size and size % 16 == 0 else 0
            row = self._base_row(rva, "table", name, "real" if name else "placeholder", obj,
                                 di.get("section") or ".rdata", size, "field_parse_table", "high")
            row["owner"] = how
            row["apply"] = "1" if name else "0"
            row["fmt"] = str(count) if count else "scan"
            row["_evidence"] = e.get("name_evidence") or ""
            row["_notes"].append("table=" + (raw or "unnamed"))
            if e.get("build_field_parse"):
                row["_notes"].append("built_by=" + e["build_field_parse"])
            out.append(row)
        self.stats["typed_tables"] = len(out)
        self.stats["typed_tables_unnamed"] = unnamed
        self.stats["typed_tables_suffixed"] = sum(n - 1 for n in seen.values())
        return out

    # ---- resolution ------------------------------------------------------
    def resolve(self, rows):
        """Per-VA priority, single applied name per VA, globally unique names (P0-1, P0-2)."""
        by_va = {}
        for r in rows:
            by_va.setdefault(r["_rva"], []).append(r)
        used = {}
        st = {"shadowed_names": 0, "dup_names": 0, "invalid_names": 0}
        for rva in sorted(by_va):
            group = sorted(by_va[rva], key=lambda r: (int(r["kind_rank"]), r["name"]))
            group[0]["primary"] = "1"
            winner = None
            for r in group:
                if r["kind"] == "hint":
                    r["apply"] = "0"
                if r["apply"] != "1":
                    continue
                if not name_is_valid(r["name"]):
                    r["apply"] = "0"
                    r["_notes"].append("skipped=invalid-name")
                    st["invalid_names"] += 1
                    continue
                if winner is not None:
                    r["apply"] = "0"
                    if r["name"] != winner["name"]:
                        r["_notes"].append("shadowed-by=" + winner["name"])
                        st["shadowed_names"] += 1
                    continue
                if r["name"] in used:
                    r["apply"] = "0"
                    r["_notes"].append("dup-name-of=" + hx(used[r["name"]]))
                    st["dup_names"] += 1
                    continue
                winner = r
                used[r["name"]] = rva
            prim = group[0]
            if winner is not None and winner is not prim:
                prim["_notes"].append("named-from=" + winner["kind"])
        self.stats.update(st)
        return by_va

    def finish_rows(self, rows):
        vsha = self.verdict_sha[:7]
        for r in rows:
            r["layout_idx"] = str(self.layout_idx[r["object"]]) if r["object"] in self.layout_idx else ""
            obj = r["object"] or "-"
            o = self.objects.get(r["object"]) or {}
            tu = o.get("tu") or o.get("path") or "-"
            parts = ["[BFME2] %s obj=%s" % (r["kind"], obj)]
            if r["layout_idx"]:
                parts.append("#%s" % r["layout_idx"])
            parts.append("tu=%s" % short_src(tu.replace("\\", "/")))
            parts.append("ev=%s" % (o.get("path_evidence") or "-"))
            if r["raw_object"]:
                parts.append("raw=%s" % r["raw_object"])
            if r["owner"] and r["owner"] not in ("row", "direct"):
                parts.append("owner=%s" % r["owner"])
            if r["kind"] == "code":
                parts.append("role=%s" % r["role"])
                if r["verdict"]:
                    v = r["verdict"]
                    if v == "MATCH" and r["proven"] == "1":
                        v = "MATCH*"
                    elif v == "PARTIAL" and r["pct"]:
                        v = "PARTIAL %s%%" % r["pct"]
                    elif v == "WRONG_REFERENCE":
                        v = "WRONG_REF"
                    parts.append("ver=%s" % v)
                elif self.v is not None and r["role"] in FUNC_ROLES:
                    parts.append("ver=NO_SOURCE")
            line1 = " ".join(parts)
            line2 = []
            if r["src"]:
                line2.append("src=%s%s" % (r["src"], ("@" + vsha) if vsha else ""))
            if r["apply"] != "1" and r["name"]:
                line2.append("ledger=%s" % r["name"])
            if r["name_class"] == "partial" and r["apply"] == "1":
                line2.append("name=partial")
            line2 += r["_notes"]
            ev = r["_evidence"]
            if ev:
                line2.append("why=%s" % clean(ev, 160))
            lines = [line1]
            if line2:
                lines.append("[BFME2] " + " ".join(line2))
            r["cmt"] = "\\n".join(clean(l.replace("\\", "/"), 600) for l in lines)
            r["name"] = clean(r["name"])
        return rows

    # ---- objects -------------------------------------------------------
    def object_rows(self):
        counts = {}
        for rva, (status, _pct, proven, _tu) in self.verdict.items():
            row = self.row_containing(rva)
            obj = row.get("object") if row else ""
            if not self.valid_object(obj):
                continue
            c = counts.setdefault(obj, {"n": 0, "PROVEN": 0, "MATCH": 0, "PARTIAL": 0, "MISSING": 0, "WRONG": 0})
            c["n"] += 1
            if status in c:
                c[status] += 1
            elif status in ("WRONG_REFERENCE", "MISNAMED"):
                c["WRONG"] += 1
            if proven:
                c["PROVEN"] += 1
            ot = (self.objects.get(obj) or {}).get("tu")
            if ot and ot != _tu:
                self.tu_mismatch += 1
        out = []
        prev_link = None
        inversions = 0
        for i, o in enumerate(self.layout):
            link = int_or_none(o.get("link_index"))
            delta, inv = "", "0"
            if link is not None:
                if prev_link is not None:
                    delta = str(link - prev_link)
                    if link < prev_link:
                        inv = "1"
                        inversions += 1
                prev_link = link
            c = counts.get(o["object_id"], {})
            out.append({
                "layout_idx": str(i), "object": o["object_id"], "folder": object_folder(o, i),
                "tu": clean(short_src((o.get("tu") or o.get("path") or "").replace("\\", "/"))),
                "path": clean(o.get("path")), "library": clean(o.get("library")),
                "ev": clean(o.get("path_evidence")), "conf": clean(o.get("confidence")),
                "link_index": "" if link is None else str(link), "link_delta": delta,
                "link_inversion": inv,
                "extent_is_hypothesis": "1" if o.get("extent_is_hypothesis") else "0",
                "left_edge": clean(o.get("left_edge"), 300), "right_edge": clean(o.get("right_edge"), 300),
                "contradictions": clean(o.get("contradictions"), 300), "vetoes": clean(o.get("vetoes"), 300),
                "owned_functions": str(o.get("owned_functions") or 0),
                "owned_bytes": str(o.get("owned_bytes") or 0), "text_rows": clean(o.get("text_rows")),
                "n_verdicts": str(c.get("n", 0)), "PROVEN": str(c.get("PROVEN", 0)),
                "MATCH": str(c.get("MATCH", 0)), "PARTIAL": str(c.get("PARTIAL", 0)),
                "MISSING": str(c.get("MISSING", 0)), "WRONG": str(c.get("WRONG", 0)),
                "prev_obj": self.layout[i - 1]["object_id"] if i else "",
                "next_obj": self.layout[i + 1]["object_id"] if i + 1 < len(self.layout) else "",
                "text_ranges": clean(o.get("text_ranges")), "textx_ranges": clean(o.get("textx_ranges")),
                "rdata_ranges": clean(o.get("rdata_ranges")), "data_ranges": clean(o.get("data_ranges")),
                "bss_ranges": clean(o.get("bss_ranges")), "xcu_slots": clean(o.get("xcu_slots")),
            })
        self.stats["objects"] = len(out)
        self.stats["link_inversions"] = inversions
        self.stats["objects_without_link_index"] = sum(1 for o in out if not o["link_index"])
        self.stats["verdict_tu_mismatches"] = self.tu_mismatch
        return out


# --------------------------------------------------------------------------
# Writers
# --------------------------------------------------------------------------
def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_tsv(path, columns, rows):
    lines = ["\t".join(columns)]
    for r in rows:
        lines.append("\t".join(clean(r.get(c, "")) for c in columns))
    write_text(path, "\n".join(lines) + "\n")
    return len(rows)


def idc_escape(s):
    s = s.encode("ascii", "replace").decode("ascii")
    return s.replace("\\", "\\\\").replace('"', '\\"')


def build_idc(groups, meta):
    """Chunked IDC: one call per EA, <= IDC_CHUNK calls per static part, comments preserved."""
    calls, skipped_long = [], 0
    for rva in sorted(groups):
        group = groups[rva]
        prim = next(r for r in group if r["primary"] == "1")
        named = next((r for r in group if r["apply"] == "1"), None)
        name = named["name"] if named else ""
        if name and (len(name) > IDC_MAX_NAME or not name_is_valid(name)):
            name = ""
            skipped_long += 1
        cmt = prim["cmt"].replace("\\n", "\n")
        if len(cmt) > IDC_MAX_CMT:
            cmt = cmt[:IDC_MAX_CMT - 3] + "..."
        is_func = 1 if prim["kind"] == "code" and prim["role"] in FUNC_ROLES else 0
        size = int_or_none(prim["size"]) or 0
        calls.append('  bfme2_apply(0x%08X + delta, "%s", "%s", %d, %d);'
                     % (IMAGE_BASE + rva, idc_escape(name), idc_escape(cmt).replace("\n", "\\n"), is_func, size))
    parts = [calls[i:i + IDC_CHUNK] for i in range(0, len(calls), IDC_CHUNK)]
    out = [
        "// BFME2-Rebuild IDC fallback (kit v%s, map %s, verdicts %s)." % (
            KIT_VERSION, meta["map_snapshot"][:12], (meta["verdict_sha"] or "none")[:12]),
        "// Data only. Applies ledger names to dummy-named addresses only and appends one",
        "// [BFME2] block to existing non-repeatable comments; user names and comments stay.",
        "// Re-running does not rename what an earlier run named; use bfme2_import_ida.py for upgrades.",
        "#include <idc.idc>",
        "",
        "static bfme2_named_by_user(ea) {",
        "  auto f = get_full_flags(ea);",
        "  return (f & FF_NAME) != 0 && (f & FF_LABL) == 0;",
        "}",
        "",
        "static bfme2_apply(ea, name, cmt, is_func, size) {",
        "  auto old;",
        "  if (is_func && get_func_attr(ea, FUNCATTR_START) == BADADDR && size > 0) {",
        "    add_func(ea, ea + size);",
        "  }",
        "  if (name != \"\" && !bfme2_named_by_user(ea)) {",
        "    set_name(ea, name, SN_NOWARN | SN_NOCHECK);",
        "  }",
        "  if (cmt == \"\") return;",
        "  if (is_func && get_func_attr(ea, FUNCATTR_START) == ea) {",
        "    old = get_func_cmt(ea, 0);",
        "    if (strstr(old, \"[BFME2]\") == -1) {",
        "      if (old == \"\") set_func_cmt(ea, cmt, 0); else set_func_cmt(ea, old + \"\\n\" + cmt, 0);",
        "    }",
        "  } else {",
        "    old = get_cmt(ea, 0);",
        "    if (strstr(old, \"[BFME2]\") == -1) {",
        "      if (old == \"\") set_cmt(ea, cmt, 0); else set_cmt(ea, old + \"\\n\" + cmt, 0);",
        "    }",
        "  }",
        "}",
        "",
    ]
    for i, chunk in enumerate(parts):
        out.append("static part_%04d(delta) {" % i)
        out.extend(chunk)
        out.append("}")
        out.append("")
    out.append("static main() {")
    out.append("  auto delta = get_imagebase() - 0x%X;" % IMAGE_BASE)
    out.append("  auto_wait();")
    out.append('  msg("[BFME2] IDC fallback: %d addresses in %d parts\\n");' % (len(calls), len(parts)))
    for i in range(len(parts)):
        out.append("  part_%04d(delta);" % i)
        if i % 10 == 9 or i == len(parts) - 1:
            out.append('  msg("[BFME2] %d/%d parts done\\n");' % (i + 1, len(parts)))
    out.append("}")
    return "\n".join(out) + "\n", len(calls), len(parts), skipped_long


def build_ghidra_symbols(groups):
    lines, skipped = [], 0
    for rva in sorted(groups):
        named = next((r for r in groups[rva] if r["apply"] == "1"), None)
        if not named:
            continue
        name = named["name"]
        if not name_is_valid(name) or any(ch.isspace() for ch in name):
            skipped += 1
            continue
        flag = "f" if named["kind"] == "code" and named["role"] in FUNC_ROLES else "l"
        lines.append("%s %08X %s" % (name, IMAGE_BASE + rva, flag))
    return "\n".join(lines) + "\n", len(lines), skipped


def render_template(name, meta):
    with open(os.path.join(TEMPLATE_DIR, name), encoding="utf-8") as f:
        text = f.read()
    marker = "KIT_META = {}  # @@KIT_META@@"
    if marker not in text:
        raise SystemExit("template %s lacks the KIT_META marker" % name)
    return text.replace(marker, "KIT_META = " + json.dumps(meta, sort_keys=True))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


README = """BFME2-Rebuild IDA Pro / Ghidra kit v{kit}
==========================================
Data only: no bytes of game.dat are included. Built from config/map.json and
config/symbols.json (map {snap12}) at {main12}, verdicts at {vsha12}.
Every file is listed with its SHA-256 in manifest.json.

IDA Pro 7.4 - 9.3+
------------------
1. Open the retail BFME II 1.06 game.dat (SHA-256 {retail12}...) and let
   auto-analysis finish.
2. File -> Script file... -> bfme2_import_ida.py (keep the TSVs beside it).
   The importer refuses a different binary. Running it again is safe: it
   upgrades only names, comments, folders and colours it applied itself.
3. Functions window -> right-click -> Show folders. /BFME2/text/ lists every
   .obj in .text layout order ("NNNN <object> <file>"); /BFME2/imports/ holds
   import thunks and /BFME2/unassigned/ the gap rows.
4. Edit -> BFME2:
     Objects chooser             all .obj units with verdict counts
     Where am I    Ctrl-Shift-B  object, neighbours, verdict, GitHub link
     Next to do    Ctrl-Shift-N  next MISSING/PARTIAL function in this .obj
     Mark object start / end     records a boundary finding
     Export findings...          writes bfme2_findings_*.json
   Run the importer again after reopening the IDB to restore the menu.

What it applies: {code_named:,} code names, {vt_named:,} vtable names,
{data_named:,} proven data names and {tables_named:,} FieldParse tables.
Unproven data candidates ({hints:,}) and placeholder names ({placeholders:,})
are comments only. Names with a real identifier on a placeholder class
({partial:,}) are applied by default; set APPLY_PARTIAL_NAMES = False to skip.

Sharing what you found
----------------------
Rename functions, drag them between .obj folders, create new folders under
/BFME2/text/<band>/ for objects that should be split, mark boundaries and edit
local types. Then Edit -> BFME2 -> Export findings... and drop the JSON on a
new "IDA/Ghidra findings" issue: {repo}/issues/new?template=ida-findings.yml
The export holds names, RVAs, folder moves, types and prototypes. It never
contains bytes or disassembly.

Other files
-----------
bfme2_symbols.tsv          every symbol row (apply=1 rows are what the importer names)
bfme2_objects.tsv          .obj units in .text layout order with boundary evidence
bfme2_symbols.idc          IDC fallback for IDA without Python (names dummy-named
                           addresses only and never removes your comments)
bfme2_ghidra_symbols.txt   Ghidra: Script Manager -> ImportSymbolsScript.py
bfme2_import_ghidra.py     Ghidra: builds a "BFME2 objects" Program Tree with one
                           fragment per .obj (asks for bfme2_objects.tsv)
"""


def assemble(m, s, v, src_index, ctx):
    """Join the ledger into symbol rows (sorted) and object rows (layout order)."""
    kit = Kit(m, s, v, src_index, ctx)
    rows = kit.code_rows() + kit.vtable_rows() + kit.data_rows() + kit.table_rows()
    groups = kit.resolve(rows)
    kit.finish_rows(rows)
    rows.sort(key=lambda r: (r["_rva"], int(r["kind_rank"]), r["name"]))
    objects = kit.object_rows()
    return kit, rows, groups, objects


def build_kit(repo, out, verdicts_path=None, ancestry_override=None, zip_path=None):
    m, s, v = load_inputs(repo, verdicts_path)
    vsha = (v or {}).get("sha", "")
    src_ref = vsha or "HEAD"
    src_index, src_dups = build_src_index(repo, src_ref)
    src_note = src_ref
    if src_index is None and vsha:
        src_index, src_dups = build_src_index(repo, "HEAD")
        src_note = "HEAD (verdict sha %s not available locally)" % vsha[:12]
    if src_index is None:
        src_index, src_dups = {}, 0
        src_note = "none"
    if src_note == "HEAD":
        _, head = git(repo, "rev-parse", "HEAD")
        src_note = head.strip()
    ctx = resolve_git_context(repo, vsha, ancestry_override)

    kit, rows, groups, objects = assemble(m, s, v, src_index, ctx)
    st = kit.stats
    applied = [r for r in rows if r["apply"] == "1"]
    st["symbol_rows"] = len(rows)
    st["symbol_vas"] = len(groups)
    st["applied_names"] = len(applied)
    for k in ("code", "vtable", "data", "table"):
        st["applied_" + k] = sum(1 for r in applied if r["kind"] == k)
    st["applied_partial"] = sum(1 for r in applied if r["name_class"] == "partial")
    st["placeholder_rows"] = sum(1 for r in rows if r["name_class"] == "placeholder" and r["name"])
    for c in ("real", "partial", "placeholder"):
        st["class_" + c] = sum(1 for r in rows if r["name_class"] == c and r["name"])
    st["unproven_hint_rows_applied"] = sum(1 for r in applied if r["kind"] == "hint")
    st["src_index_rvas"] = len(src_index)
    st["src_index_duplicates"] = src_dups
    st["verdict_rows"] = len(kit.verdict)
    st["verdict_rows_with_src"] = sum(1 for r in kit.verdict if r in src_index)

    meta = {
        "kit_version": KIT_VERSION, "map_snapshot": m["snapshot"], "verdict_sha": vsha,
        "retail_sha256": s["retail_sha256"], "main_sha": ctx["main_sha"], "repo_url": REPO_URL,
        "image_base": IMAGE_BASE,
    }

    os.makedirs(out, exist_ok=True)
    files = {}

    def emit(name, text=None, rows_count=None):
        path = os.path.join(out, name)
        if text is not None:
            write_text(path, text)
        files[name] = {"sha256": sha256_file(path), "bytes": os.path.getsize(path), "rows": rows_count}

    write_tsv(os.path.join(out, "bfme2_symbols.tsv"), SYMBOL_COLUMNS, rows)
    emit("bfme2_symbols.tsv", rows_count=len(rows))
    write_tsv(os.path.join(out, "bfme2_objects.tsv"), OBJECT_COLUMNS, objects)
    emit("bfme2_objects.tsv", rows_count=len(objects))

    meta["tsv_sha256"] = {n: files[n]["sha256"] for n in ("bfme2_symbols.tsv", "bfme2_objects.tsv")}

    idc, idc_calls, idc_parts, idc_skipped = build_idc(groups, meta)
    st.update({"idc_calls": idc_calls, "idc_parts": idc_parts, "idc_names_skipped": idc_skipped})
    emit("bfme2_symbols.idc", idc, idc_calls)

    ghidra, g_rows, g_skipped = build_ghidra_symbols(groups)
    st.update({"ghidra_symbols": g_rows, "ghidra_symbols_skipped": g_skipped})
    emit("bfme2_ghidra_symbols.txt", ghidra, g_rows)

    for name in ("bfme2_import_ida.py", "bfme2_export_findings_ida.py", "bfme2_import_ghidra.py"):
        emit(name, render_template(name, meta))

    emit("README.txt", README.format(
        kit=KIT_VERSION, snap12=m["snapshot"][:12], main12=ctx["main_sha"][:12],
        vsha12=(vsha or "none")[:12], retail12=s["retail_sha256"][:12], repo=REPO_URL,
        code_named=st["applied_code"], vt_named=st["applied_vtable"], data_named=st["applied_data"],
        tables_named=st["typed_tables"], hints=st["data_unproven_hints"],
        placeholders=st["placeholder_rows"], partial=st["applied_partial"]))

    manifest = {
        "schema": KIT_SCHEMA, "kit_version": KIT_VERSION, "main_sha": ctx["main_sha"],
        "main_committed_utc": ctx["main_committed_utc"], "map_snapshot": m["snapshot"],
        "verdict_sha": vsha, "verdict_ancestry": ctx["verdict_ancestry"], "src_index_ref": src_note,
        "retail_sha256": s["retail_sha256"], "stats": dict(sorted(st.items())),
        "files": dict(sorted(files.items())),
    }
    write_text(os.path.join(out, "manifest.json"), json.dumps(manifest, indent=1, sort_keys=True) + "\n")

    if zip_path:
        write_zip(out, zip_path)
    return manifest


def write_zip(out, zip_path):
    """Deterministic zip: fixed timestamps, sorted members, fixed permissions."""
    names = sorted(n for n in os.listdir(out) if os.path.isfile(os.path.join(out, n)))
    os.makedirs(os.path.dirname(os.path.abspath(zip_path)), exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            info = zipfile.ZipInfo("bfme2_ida_kit/" + n, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(os.path.join(out, n), "rb") as f:
                z.writestr(info, f.read())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", default=".", help="repository root (default: .)")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--verdicts", help="progress verdicts.json (origin/progress:worklist/inputs/verdicts.json)")
    ap.add_argument("--verdict-ancestry", help="record this ancestry note when the clone is shallow")
    ap.add_argument("--zip", help="also write a deterministic zip of the kit here")
    args = ap.parse_args(argv)
    manifest = build_kit(os.path.abspath(args.repo), args.out, args.verdicts, args.verdict_ancestry, args.zip)
    json.dump(manifest["stats"], sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
