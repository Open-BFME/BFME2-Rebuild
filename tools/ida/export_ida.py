#!/usr/bin/env python3
"""Build the BFME2 IDA Pro / Ghidra symbol kit from the repository ledger.

The kit is data only. It is generated from config/map.json, config/symbols.json,
an optional progress verdicts.json, the `// FUNCTION:` and `// cl:` lines under
src/, the lexical debt inventory (tools/gates/debt_inventory.py) and, when the
checkout has it, the Zero Hour reference tree under reference/. The generator
never opens baseline/game.dat or any other binary, and two runs on the same
inputs produce byte-identical output.

    python3 -B tools/ida/export_ida.py --repo . --out OUT [--verdicts verdicts.json]

Outputs (all LF, no timestamps in data files, manifest.json written last):

    bfme2_symbols.tsv           one row per distinct (address, ledger name) with apply/primary flags
    bfme2_objects.tsv           .obj units in .text layout order with boundary evidence and flags
    bfme2_suspects.tsv          one row per placement witness (ZH!=, ZHVOTE, HELD, ALT, OWN!=, CL!=, XCU?)
    bfme2_import_ida.py         IDAPython explorer (read-only on launch) + opt-in annotator (IDA 7.4 - 9.3+)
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
from collections import Counter

KIT_VERSION = "2.1"
KIT_SCHEMA = "bfme2-ida-kit/2.1"
IMAGE_BASE = 0x400000
RETAIL_SHA256 = "f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640"
RETAIL_MD5 = "34391b253b0ee12d6cec1178f46d3bf9"
REPO_URL = "https://github.com/Open-BFME/BFME2-Rebuild"
ZH_ROOT = "reference/CnC_Generals_Zero_Hour/GeneralsMD/Code"

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(HERE, "kit")

# Map roles that are function entry points (add_func + function comment + folder).
FUNC_ROLES = ("owned", "comdat", "initializer", "thunk", "icf_fold", "import_thunk", "terminator")

KIND_RANK = {"code": 0, "vtable": 1, "data": 2, "table": 3, "hint": 4}
CLASS_RANK = {"real": 0, "partial": 1, "placeholder": 2}
CONF_RANK = {"high": 0, "medium": 1, "low": 2}
ASSIGNMENTS = ("unassigned", "provisional", "assigned_in_repo")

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
SUSPECT_FLAGS = ("ZH!=", "ZHVOTE", "HELD", "ALT", "OWN!=", "CL!=", "XCU?")
LOOK_ORDER = ("casts", "void*", "raw-off", "enum#", "addr-name", "forcer", "m_unk")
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


def basename(path):
    return (path or "").replace("\\", "/").rsplit("/", 1)[-1]


def derive_lib(o):
    """Library family from the object path (only 179 objects carry `library`)."""
    path = (o.get("path") or "").replace("\\", "/")
    if not path or path.startswith("invented/"):
        return ""
    if path.startswith("import/"):
        return "import"
    parts = path.split("/")
    if parts[0] == "Code" and len(parts) > 1:
        if parts[1] == "Libraries" and len(parts) > 3:
            return parts[3]
        return parts[1]
    head = parts[0]
    low = head.lower()
    for prefix, lib in (("gamespy", "GameSpy"), ("lua", "lua"), ("zlib", "zlib"), ("lzhl", "lzhl"),
                        ("stlport", "STLport"), ("wwvegas", "WWVegas"), ("nbench", "nbench"), ("fesl", "fesl")):
        if low.startswith(prefix):
            return lib
    return head


def unk_object(o):
    tu = (o.get("tu") or "").replace("\\", "/")
    return tu.startswith("src/unk/") or (o.get("path") or "").startswith("invented/")


# --------------------------------------------------------------------------
# IDA comment text. bfme2_import_ida.py carries a byte-identical copy of this
# block (between the BEGIN/END markers) so the TSV ships fields, not comments.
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
    """(rva -> (path, line), duplicate count, path -> sorted [(line, rva)]) from `// FUNCTION:` at `ref`."""
    rc, out = git(repo, "grep", "-n", "-I", "FUNCTION: BFME2 0x", ref, "--", "src", check=False)
    if rc not in (0, 1):
        return None, 0, {}
    index, dups, per_file = {}, 0, {}
    pat = re.compile(r"^[^:]*:(src/.+?):(\d+):.*?FUNCTION: BFME2 0x([0-9A-Fa-f]+)")
    for line in sorted(out.splitlines()):
        m = pat.match(line)
        if not m:
            continue
        rva = int(m.group(3), 16)
        loc = (m.group(1), int(m.group(2)))
        per_file.setdefault(loc[0], []).append((loc[1], rva))
        if rva in index:
            dups += 1
            index[rva] = min(index[rva], loc)
        else:
            index[rva] = loc
    for anns in per_file.values():
        anns.sort()
    return index, dups, per_file


def build_cl_index(repo, ref):
    """(tu -> effective /O1|/O2, set of src paths) from `// cl:` lines at `ref` (judge BASE ends in -O1)."""
    rc, listing = git(repo, "ls-tree", "-r", "--name-only", ref, "--", "src", check=False)
    if rc != 0:
        return {}
    files = [p for p in listing.splitlines() if p.lower().endswith((".cpp", ".c"))]
    lines = {}
    rc, out = git(repo, "grep", "-n", "-I", "-e", "^// cl:", ref, "--", "src", check=False)
    pat = re.compile(r"^[^:]*:(src/.+?):(\d+):(// cl:.*)$")
    for raw in out.splitlines() if rc == 0 else ():
        m = pat.match(raw)
        if m:
            lines.setdefault(m.group(1), []).append((int(m.group(2)), m.group(3)))
    result = {}
    for path in files:
        opt = "O1"
        for _no, text in sorted(lines.get(path, ())):
            for tok in text[len("// cl:"):].split():
                t = tok.lstrip("/-")
                if t in ("O1", "O2"):
                    opt = t
        result[path] = "/" + opt
    return result


def retail_shape(profile):
    """/O1 or /O2 when the retail flag_profile fixes both alignment and EH form (else "")."""
    f = dict(p.split("=", 1) for p in (profile or "").split(";") if "=" in p)
    if f.get("opt") in ("/O1", "/O2"):
        return f["opt"]
    if f.get("align") == "A" and f.get("ehform") == "inline":
        return "/O2"
    if f.get("align") == "U" and f.get("ehform") == "EH_prolog":
        return "/O1"
    return ""


# ---- Zero Hour comparison index --------------------------------------------
_ZH_DEF = re.compile(r"^(?P<pre>[^;=(){}\"/#]*?)(?P<scope>(?:[A-Za-z_]\w*\s*::\s*)+)(?P<meth>~?\s*[A-Za-z_]\w*)\s*\(")
_ZH_SKIP = frozenset(("return", "else", "if", "while", "for", "switch", "case", "delete", "new", "throw", "do",
                      "goto", "sizeof", "typedef", "using", "namespace", "friend"))


def build_zh_index(repo):
    """(Class, method) -> sorted [(path under GeneralsMD/Code, line)] for Zero Hour definitions (Tools/ excluded)."""
    root = os.path.join(repo, *ZH_ROOT.split("/"))
    index, nfiles = {}, 0
    if not os.path.isdir(root):
        return index, nfiles
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d.lower() != "tools")
        for fn in sorted(filenames):
            if not fn.lower().endswith(".cpp"):
                continue
            path = os.path.join(dirpath, fn)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            nfiles += 1
            with open(path, "rb") as f:
                text = f.read().decode("latin-1")
            for no, line in enumerate(text.split("\n"), 1):
                if not line or line[0] in " \t/#*{}":
                    continue
                m = _ZH_DEF.match(line)
                if not m or line.rstrip().endswith(";"):
                    continue
                pre = m.group("pre").split()
                if pre and pre[0] in _ZH_SKIP:
                    continue
                scope = [p.strip() for p in m.group("scope").split("::") if p.strip()]
                meth = m.group("meth").replace(" ", "").replace("\t", "")
                index.setdefault((scope[-1], meth), []).append((rel, no))
    for locs in index.values():
        locs.sort()
    return index, nfiles


def zh_key(name):
    """(Class, method) for a mangled member function name, else None (free functions, templates, operators)."""
    if not name or not name.startswith("?"):
        return None
    if name.startswith(("??0", "??1")):
        cls = name[3:].split("@@", 1)[0].split("@")[0]
        meth = cls if name[2] == "0" else "~" + cls
    elif name.startswith("??"):
        return None
    else:
        parts = name[1:].split("@@", 1)[0].split("@")
        if len(parts) < 2:
            return None
        meth, cls = parts[0], parts[1]
    if not _IDENT.fullmatch(cls or "") or not _IDENT.fullmatch(meth.lstrip("~") or ""):
        return None
    if is_address_token(cls) or is_address_token(meth.lstrip("~")):
        return None
    return cls, meth


# ---- lexical debt ("look") --------------------------------------------------
_LOOK_KIND = {
    "c_pointer_cast": "casts", "cast_call_result": "casts", "named_pointer_cast": "casts",
    "cast_helper_call": "casts", "reinterpret_cast": "casts", "reference_cast": "casts",
    "cast_macro_call": "casts", "pointer_typedef_cast": "casts", "cast_wrapper_macro": "casts",
    "template_cast_wrapper": "casts", "void_pointer": "void*", "void_alias": "void*",
    "this_arithmetic": "raw-off", "member_address_arithmetic": "raw-off",
}
_LOOK_COHORT = {"enum_cast": "enum#", "address_identifier": "addr-name", "emission_forcer": "forcer"}
_WORD = re.compile(r"\b[A-Za-z_]\w*\b")
_XCU_SLOT = re.compile(r"(\.CRT\$XC\w*) slot (0x[0-9A-Fa-f]+)")
_LOOK_CACHE = {}


def look_label(row):
    """Short debt label for one debt_inventory row; None for file-level or excluded cohorts (hex_comment...)."""
    if row.cohort == "stand_in":
        return _LOOK_KIND.get(row.kind)
    if row.cohort == "fieldparse":
        return "raw-off" if row.kind in ("bare", "arithmetic") else None
    return _LOOK_COHORT.get(row.cohort)


def function_groups(per_file, texts):
    """path -> (sorted annotation lines, rva-by-line, rva -> body leader rva) with stacked annotations shared."""
    out = {}
    for path, anns in per_file.items():
        lines = (texts.get(path) or "").split("\n")
        leader = {}
        nxt = None
        for i in range(len(anns) - 1, -1, -1):
            line, rva = anns[i]
            end = anns[i + 1][0] if i + 1 < len(anns) else len(lines) + 1
            body = any(lines[k - 1].strip() and not lines[k - 1].lstrip().startswith("//")
                       for k in range(line + 1, min(end, len(lines) + 1)))
            leader[rva] = rva if body or nxt is None else nxt
            nxt = leader[rva]
        out[path] = ([l for l, _ in anns], [r for _, r in anns], leader)
    return out


def build_look_index(repo, ref, per_file):
    """rva -> Counter(label) over `// FUNCTION:` bodies at `ref` (debt_inventory cohorts + m_unk uses)."""
    key = (os.path.abspath(repo), ref)
    if key in _LOOK_CACHE:
        return _LOOK_CACHE[key]
    gates = os.path.join(repo, "tools", "gates")
    if not os.path.isfile(os.path.join(gates, "debt_inventory.py")):
        return {}, "absent"
    if gates not in sys.path:
        sys.path.insert(0, gates)
    try:
        import debt_inventory as D
    except Exception as exc:  # pragma: no cover - import error surfaces as a manifest note
        return {}, "import failed: %s" % exc
    files = D.git_tree_files(repo, ref)
    inv = D.inventory(files)
    groups = function_groups(per_file, files)
    counts = {}

    def bump(path, line, label, n=1):
        g = groups.get(path)
        if not g:
            return
        i = bisect.bisect_right(g[0], line) - 1
        if i < 0:
            return
        rva = g[2][g[1][i]]
        counts.setdefault(rva, Counter())[label] += n

    for row in inv.rows:
        label = look_label(row)
        if label:
            bump(row.path, row.line, label)
    for path, (lines_at, rvas, _leader) in groups.items():
        text = (files.get(path) or "").split("\n")
        for i, start in enumerate(lines_at):
            end = lines_at[i + 1] if i + 1 < len(lines_at) else len(text) + 1
            n = 0
            for k in range(start + 1, min(end, len(text) + 1)):
                code = text[k - 1].split("//", 1)[0]
                for w in _WORD.findall(code):
                    if D.is_offset_shaped(w) and (w.startswith("m_") or _has_digit(w)):
                        n += 1
            if n:
                bump(path, start, "m_unk", n)
    out = {}
    for path, (_lines_at, rvas, leader) in groups.items():
        for rva in rvas:
            c = counts.get(leader[rva])
            if c:
                out[rva] = c
    result = (out, "tools/gates/debt_inventory.py@%s" % ref)
    _LOOK_CACHE[key] = result
    return result


def look_text(counter):
    return ",".join("%s:%d" % (k, counter[k]) for k in LOOK_ORDER if counter.get(k))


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
def object_layout(objects):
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


def find_twins(objects, rows):
    """retained:O... -> [(proposal id, owns rows)] for the newer map proposals over the same .text bytes."""
    owned = Counter(r.get("object") for r in rows)
    live = [(o["object_id"], parse_ranges(o.get("text_ranges"))) for o in objects
            if not o["object_id"].startswith("retained:")]
    twins = {}
    for o in sorted(objects, key=lambda o: o["object_id"]):
        oid = o["object_id"]
        if not oid.startswith("retained:"):
            continue
        mine = parse_ranges(o.get("text_ranges"))
        found = []
        for lid, theirs in live:
            if any(a < d and c < b for a, b in mine for c, d in theirs):
                found.append((lid, owned.get(lid, 0)))
        twins[oid] = sorted(found)
    return twins


# --------------------------------------------------------------------------
# Builder
# --------------------------------------------------------------------------
class Kit:
    def __init__(self, m, s, v, src_index, ctx, extras=None):
        extras = extras or {}
        self.m, self.s, self.v = m, s, v
        self.src_index = src_index or {}
        self.ctx = ctx
        self.look = extras.get("look") or {}
        self.zh = extras.get("zh") or {}
        self.cl = extras.get("cl") or {}
        self.stats = {}
        self.objects = {o["object_id"]: o for o in m["objects"]}
        self.twins = find_twins(m["objects"], m["rows"])
        self.alias = {}
        for rid in sorted(self.twins):
            for tid, owns in self.twins[rid]:
                if not owns and tid not in self.alias:
                    self.alias[tid] = rid
        self.twin_pairs = {frozenset((rid, tid)) for rid, ts in self.twins.items() for tid, _ in ts}
        self.live = [o for o in m["objects"] if o["object_id"] not in self.alias]
        self.layout = object_layout(self.live)
        self.layout_idx = {o["object_id"]: i for i, o in enumerate(self.layout)}
        self.verdict_sha = (v or {}).get("sha", "")
        self.suspects = []
        self._index_rows()
        self._index_ranges()
        self._index_verdicts()
        self._index_data_items()

    def canon(self, oid):
        return self.alias.get(oid, oid)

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

    def code_object(self, rva):
        row = self.row_containing(rva)
        obj = self.canon(row.get("object") or "") if row else ""
        return obj if self.valid_object(obj) else ""

    def _index_ranges(self):
        # Index ONLY exported live objects so dropped empty proposal twins never
        # lend unrelated .rdata/.data/.bss ranges to retained objects (P0).
        spans = []
        for o in self.live:
            oid = o["object_id"]
            for f in ("text_ranges", "rdata_ranges", "data_ranges", "bss_ranges"):
                for a, b in parse_ranges(o.get(f)):
                    if b > a:
                        spans.append((a, b, oid))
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

    def tu_or_path(self, oid):
        o = self.objects.get(oid) or {}
        return short_src((o.get("tu") or o.get("path") or "").replace("\\", "/"))

    def placement(self, rva):
        """(object, how, via_code_rva, via_code_object) for a data address.

        `object` is direct ledger ownership or the object whose claimed range holds the address;
        a code reference (`code:0x...`) is reported separately and never fills `object` (P0)."""
        item = self.data_items.get(rva) or {}
        owner = item.get("owner_object") or ""
        via_rva, via_obj = "", ""
        if owner.startswith("code:"):
            try:
                crva = int(owner[5:], 16)
            except ValueError:
                crva = None
            if crva is not None:
                via_rva, via_obj = hx(crva), self.code_object(crva)
        obj, how = "", ""
        if owner and not owner.startswith("code:") and self.canon(owner) in self.objects:
            obj, how = self.canon(owner), "direct"
        else:
            hit = self.object_at(rva)
            if hit:
                obj, how = hit, "range"
        if not how and via_rva:
            how = "via-code" if via_obj else "via-code-unresolved"
        return obj, how, via_rva, via_obj

    def via_ctor(self, cands):
        """Vtable constructor reference: first owner_ctor_rva that lands in an object."""
        for _name, e in cands:
            for part in (e.get("owner_ctor_rvas") or "").split("|"):
                try:
                    crva = int(part, 16)
                except ValueError:
                    continue
                obj = self.code_object(crva)
                if obj:
                    return hx(crva), obj
        return "", ""

    # ---- symbol rows ---------------------------------------------------
    def _base_row(self, rva, kind, name, cls, obj, section, size, role, conf, source, order=0):
        status, pct, proven, _ = self.verdict.get(rva, ("", "", False, ""))
        src = ""
        if rva in self.src_index:
            p, line = self.src_index[rva]
            src = "%s:%d" % (short_src(p), line)
        return {
            "va": hx(IMAGE_BASE + rva), "rva": hx(rva), "_rva": rva, "section": section,
            "size": "" if size in (None, "") else str(size), "kind": kind,
            "kind_rank": str(KIND_RANK[kind]), "primary": "0", "apply": "0",
            "name_class": cls, "source": source, "role": role, "name": name, "object": obj or "",
            "assignment": "provisional" if obj else "unassigned", "tu_or_path": "",
            "raw_object": "", "owner": "", "via_code_rva": "", "via_code_object": "", "layout_idx": "",
            "verdict": status, "pct": "" if pct in (None, "") else str(pct), "proven": "1" if proven else "0",
            "src": src, "zh_ref": "", "look": "", "fold_group": "", "conf": conf or "", "fmt": "",
            "evidence": "", "notes": "", "_notes": [], "_order": order, "_zh": None,
        }

    def code_assignment(self, r, obj, rva):
        if not obj:
            return "unassigned"
        raw = r.get("object_id") or ""
        if obj.startswith("G") or not self.valid_object(raw) or r.get("placement_grade") == "provisional":
            return "provisional"
        src = self.src_index.get(rva)
        tu = (self.objects.get(obj) or {}).get("tu") or ""
        return "assigned_in_repo" if src and tu and src[0] == tu.replace("\\", "/") else "provisional"

    def zh_for(self, name, obj):
        key = zh_key(name)
        locs = self.zh.get(key) if key else None
        if not locs:
            return None
        tu_base = basename(self.tu_or_path(obj)).lower() if obj else ""
        same = [loc for loc in locs if basename(loc[0]).lower() == tu_base] if tu_base else []
        if same:
            return ("=", same[0][0], same[0][1], key)
        return ("!=", locs[0][0], locs[0][1], key)

    def code_rows(self):
        out = []
        st = {"code_rows": 0, "code_alias_rows": 0, "raw_object_differs": 0, "zh_same": 0, "zh_other": 0,
              "look_dirty_match": 0}
        for r in self.rows:
            role = r.get("role") or ""
            name = (r.get("name") or "").strip()
            aliases = sorted({(n or "").strip() for n in (r.get("accepted_names") or [])} - {"", name})
            if role not in FUNC_ROLES and not name and not aliases:
                continue
            rva = int(r["rva"], 16)
            ev = r.get("name_evidence") or ""
            obj = self.canon(r.get("object") or "")
            obj = obj if self.valid_object(obj) else ""
            raw = r.get("object_id") or ""
            assignment = self.code_assignment(r, obj, rva)
            primary = None
            if name or role in FUNC_ROLES:
                cls = placeholder_class(name, ev)
                row = self._base_row(rva, "code", name, cls, obj, r.get("section") or ".text",
                                     r.get("size"), role, r.get("confidence"), "map")
                row["assignment"] = assignment
                if raw and raw != (r.get("object") or ""):
                    row["raw_object"] = raw
                    st["raw_object_differs"] += 1
                row["owner"] = "row"
                row["apply"] = "1" if cls != "placeholder" and name else "0"
                row["fold_group"] = r.get("fold_group") or ""
                if aliases:
                    row["_notes"].append("aka=" + abbreviate(aliases))
                grade = r.get("placement_grade") or ""
                if grade:
                    row["_notes"].append("grade=" + grade)
                row["evidence"] = ev
                if role in FUNC_ROLES and name and cls != "placeholder":
                    zh = self.zh_for(name, obj)
                    if zh:
                        row["_zh"] = zh
                        row["zh_ref"] = "zh%s%s:%d" % (zh[0], zh[1], zh[2])
                        st["zh_same" if zh[0] == "=" else "zh_other"] += 1
                if row["verdict"] == "MATCH" and rva in self.look:
                    row["look"] = look_text(self.look[rva])
                    st["look_dirty_match"] += 1
                out.append(row)
                primary = row
                st["code_rows"] += 1
            for n in aliases:
                cls = placeholder_class(n, ev)
                row = self._base_row(rva, "code", n, cls, obj, r.get("section") or ".text",
                                     r.get("size"), role, r.get("confidence"), "map-alias", order=1)
                row["assignment"] = assignment
                row["raw_object"] = raw if raw and raw != (r.get("object") or "") else ""
                row["owner"] = "row"
                row["fold_group"] = r.get("fold_group") or ""
                row["evidence"] = ev
                row["_notes"].append("alias-of=" + (name or "-") if primary else "alias")
                out.append(row)
                st["code_alias_rows"] += 1
        self.stats.update(st)
        return out

    def _place(self, row, rva, cands=None):
        obj, how, via_rva, via_obj = self.placement(rva)
        if not via_rva and cands:
            via_rva, via_obj = self.via_ctor(cands)
            if via_rva and not how:
                how = "via-ctor"
        row["object"], row["owner"] = obj, how
        row["via_code_rva"], row["via_code_object"] = via_rva, via_obj
        row["assignment"] = "provisional" if obj else "unassigned"

    def vtable_rows(self):
        by_rva = {}
        for name, entries in sorted(self.s.get("vtables", {}).items()):
            for e in entries or []:
                try:
                    rva = int(e.get("rva") or "", 16)
                except ValueError:
                    continue
                if any(n == name for n, _ in by_rva.get(rva, ())):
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
            for i, (name, e) in enumerate(cands):
                cls = placeholder_class(name)
                slots = int_or_none(e.get("slots")) or 0
                ev = e.get("evidence") or ""
                row = self._base_row(rva, "vtable", name, cls, "", ".rdata",
                                     slots * 4 if slots else "", "vtable", e.get("confidence"), "vtables", order=i)
                self._place(row, rva, [(name, e)])
                row["evidence"] = ev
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
        """Every symbols.json candidate, aggregated per (address, name): proven pairs are data, the rest hints."""
        out = []
        st = {"data_proven": 0, "data_unproven_hints": 0, "data_multi_proven": 0}
        for name, payload in sorted(self.s.get("symbols", {}).items()):
            cands = payload.get("candidates", []) if isinstance(payload, dict) else []
            pairs = {}
            for c in cands:
                try:
                    rva = int(c.get("rva") or "", 16)
                except ValueError:
                    continue
                pairs.setdefault(rva, []).append(c)
            proven = sorted(rva for rva, cs in pairs.items() if any(c.get("proven") for c in cs))
            cls = placeholder_class(name)
            if len(proven) > 1:
                st["data_multi_proven"] += 1
            for rva in sorted(pairs):
                cs = pairs[rva]
                is_proven = rva in proven
                c = next((c for c in cs if c.get("proven")), cs[0]) if is_proven else cs[0]
                di = self.data_items.get(rva) or {}
                kind = "data" if is_proven else "hint"
                row = self._base_row(rva, kind, name, cls, "", di.get("section") or "",
                                     c.get("size") or di.get("size"), c.get("kind") or "named-data",
                                     c.get("confidence") or ("high" if is_proven else "low"), "symbols")
                self._place(row, rva)
                evid = []
                for x in cs:
                    e = "%s:%s" % (x.get("evidence_class", ""), x.get("why", ""))
                    if e not in evid:
                        evid.append(e)
                row["evidence"] = " | ".join(evid)
                if is_proven:
                    if rva == proven[0]:
                        row["apply"] = "1" if cls != "placeholder" else "0"
                    else:
                        row["_notes"].append("icf-dup-of=" + hx(proven[0]))
                    st["data_proven"] += 1
                else:
                    row["_notes"].append("hint=unproven " + "/".join(sorted({x.get("evidence_class", "?") or "?"
                                                                              for x in cs})))
                    st["data_unproven_hints"] += 1
                if c.get("import_identity"):
                    row["_notes"].append("import=" + c["import_identity"])
                out.append(row)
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
            di = self.data_items.get(rva) or {}
            size = int_or_none(di.get("size"))
            # Single-entry (16 B) touched spans are not table extents; require >= 2 entries or scan.
            count = size // 16 if size and size >= 32 and size % 16 == 0 else 0
            row = self._base_row(rva, "table", name, "real" if name else "placeholder", "",
                                 di.get("section") or ".rdata", size, "field_parse_table", "high", "typed_tables")
            self._place(row, rva)
            row["apply"] = "1" if name else "0"
            row["fmt"] = str(count) if count else "scan"
            row["evidence"] = e.get("name_evidence") or ""
            row["_notes"].append("table=" + (raw or "unnamed") + " label=generated")
            if e.get("build_field_parse"):
                row["_notes"].append("built_by=" + e["build_field_parse"])
            out.append(row)
        self.stats["typed_tables"] = len(out)
        self.stats["typed_tables_unnamed"] = unnamed
        self.stats["typed_tables_suffixed"] = sum(n - 1 for n in seen.values())
        return out

    # ---- resolution ------------------------------------------------------
    def merge_pairs(self, rows):
        """One row per distinct (address, name): the best-ranked source keeps the row, the others join `source`."""
        groups, out = {}, []
        for r in rows:
            if not r["name"]:
                out.append(r)
                continue
            groups.setdefault((r["_rva"], r["name"]), []).append(r)
        merged = 0
        for key in sorted(groups):
            g = sorted(groups[key], key=lambda r: (int(r["kind_rank"]), r["_order"]))
            win = g[0]
            for other in g[1:]:
                merged += 1
                if other["source"] not in win["source"].split(","):
                    win["source"] += "," + other["source"]
                if other["apply"] == "1":
                    win["apply"] = "1"
                if other["kind"] != win["kind"]:
                    win["_notes"].append("also=" + other["kind"])
                for note in other["_notes"]:
                    if note not in win["_notes"] and not note.startswith(("aka=", "alias-of=", "alias")):
                        win["_notes"].append(note)
                for f in ("via_code_rva", "via_code_object", "fmt"):
                    if not win[f] and other[f] and (f != "fmt" or win["kind"] == other["kind"]):
                        win[f] = other[f]
                if other["evidence"] and other["evidence"] not in win["evidence"]:
                    win["evidence"] = (win["evidence"] + " | " if win["evidence"] else "") + other["evidence"]
            out.append(win)
        self.stats["merged_duplicate_pairs"] = merged
        return out

    def resolve(self, rows):
        """Per-VA priority, single applied name per VA, globally unique names (P0-1, P0-2)."""
        by_va = {}
        for r in rows:
            by_va.setdefault(r["_rva"], []).append(r)
        used = {}
        st = {"shadowed_names": 0, "dup_names": 0, "invalid_names": 0}
        for rva in sorted(by_va):
            group = sorted(by_va[rva], key=lambda r: (int(r["kind_rank"]), r["_order"], r["name"]))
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
        for r in rows:
            r["layout_idx"] = str(self.layout_idx[r["object"]]) if r["object"] in self.layout_idx else ""
            r["tu_or_path"] = self.tu_or_path(r["object"]) if r["object"] else ""
            r["name"] = clean(r["name"])
            r["evidence"] = clean(r["evidence"], 300)
            r["notes"] = clean(" ".join(r["_notes"]), 600)
            ev = (self.objects.get(r["object"]) or {}).get("path_evidence") or ""
            r["_cmt"] = compose_comment(r, ev, self.verdict_sha, self.v is not None)
        return rows

    # ---- suspects ---------------------------------------------------------
    def add_suspect(self, flag, obj, rva, detail):
        self.suspects.append({
            "flag": flag, "object": obj or "", "va": hx(IMAGE_BASE + rva) if rva is not None else "",
            "rva": hx(rva) if rva is not None else "", "tu_or_path": self.tu_or_path(obj) if obj else "",
            "detail": clean(detail, 400), "_rva": rva if rva is not None else -1,
        })

    @staticmethod
    def first_start(o):
        rs = parse_ranges(o.get("text_ranges")) or parse_ranges(o.get("rdata_ranges")) or \
            parse_ranges(o.get("data_ranges")) or parse_ranges(o.get("bss_ranges"))
        return min(a for a, _ in rs) if rs else None

    def build_suspects(self, rows):
        votes = {}
        for r in rows:
            if r["kind"] != "code" or r["primary"] != "1" or not r["_zh"]:
                continue
            zh, obj = r["_zh"], r["object"]
            o = self.objects.get(obj) or {}
            if obj and zh[0] == "!=" and not unk_object(o) and (o.get("path_evidence") or "") != "F" \
                    and not (o.get("path") or "").startswith("import/"):
                self.add_suspect("ZH!=", obj, r["_rva"], "%s::%s: Zero Hour defines it in %s:%d (ev=%s)" % (
                    zh[3][0], zh[3][1], zh[1], zh[2], o.get("path_evidence") or "-"))
            if obj and unk_object(o):
                votes.setdefault(obj, Counter())[zh[1]] += 1
        self.zh_vote = {}
        for obj in sorted(votes):
            c = votes[obj]
            top, n = sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0]
            if n >= 3:
                total = sum(c.values())
                self.zh_vote[obj] = "%s %d/%d" % (basename(top), n, total)
                self.add_suspect("ZHVOTE", obj, self.first_start(self.objects[obj]),
                                 "%d of %d Zero Hour counterparts of this unnamed object are in %s" % (n, total, top))
        for rid in sorted(self.twins):
            ro = self.objects[rid]
            r_text = clean(ro.get("text_ranges"))
            for tid, owns in self.twins[rid]:
                to = self.objects[tid]
                t_text = clean(to.get("text_ranges"))
                path_diff = (to.get("path") or "").lower() != (ro.get("path") or "").lower()
                text_diff = bool(t_text and t_text != r_text)
                if path_diff or text_diff:
                    parts = []
                    if path_diff:
                        parts.append("names %s [ev=%s]" % (to.get("path") or "-", to.get("path_evidence") or "-"))
                    if text_diff:
                        parts.append("text=%s vs %s" % (t_text, r_text or "-"))
                    self.add_suspect("HELD", rid, self.first_start(ro), "newer map proposal %s %s (%s)" % (
                        tid, "; ".join(parts),
                        "owns %d rows" % owns if owns else "no rows; folded into this object"))
        for o in self.layout:
            if o.get("alt_names"):
                self.add_suspect("ALT", o["object_id"], self.first_start(o), "alternate names: " + o["alt_names"])
        names = {}
        for r in rows:
            if r["apply"] == "1":
                names[r["_rva"]] = r["name"]
        own = 0
        for rva in sorted(self.data_items):
            item = self.data_items[rva]
            refs = [p for p in (item.get("referenced_by_rvas") or "").split(",") if p.strip()]
            if not refs:
                continue
            a = self.object_at(rva)
            if not a:
                continue
            objs = set()
            for p in refs:
                try:
                    objs.add(self.code_object(int(p, 16)))
                except ValueError:
                    objs.add("")
            if len(objs) != 1 or "" in objs:
                continue
            b = objs.pop()
            if b == a or frozenset((a, b)) in self.twin_pairs:
                continue
            own += 1
            self.add_suspect("OWN!=", a, rva, "%s %s in this object's range is referenced only by %s (%s) code %s" % (
                item.get("kind") or "data", names.get(rva) or "-", b, self.tu_or_path(b) or "-",
                abbreviate(refs, 4)))
        for o in self.layout:
            tu = (o.get("tu") or "").replace("\\", "/")
            shape = retail_shape(o.get("flag_profile"))
            opt = self.cl.get(tu, "")
            if shape and opt and shape != opt:
                self.add_suspect("CL!=", o["object_id"], self.first_start(o),
                                 "retail %s has the %s shape but the TU compiles at %s" % (
                                     o.get("flag_profile"), shape, opt))
        for r in self.rows:
            slot = _XCU_SLOT.search(r.get("evidence") or "")
            if not slot or self.valid_object(self.canon(r.get("object") or "")):
                continue
            self.add_suspect("XCU?", "", int(r["rva"], 16), "%s slot %s -> static initializer %s has no object "
                             "(unassigned link-order anchor)" % (slot.group(1), slot.group(2),
                                                                 (r.get("name") or "").strip() or "(unnamed)"))
        order = {f: i for i, f in enumerate(SUSPECT_FLAGS)}
        self.suspects.sort(key=lambda s: (order[s["flag"]], s["_rva"], s["object"], s["detail"]))
        self.stats["suspects"] = len(self.suspects)
        for f in SUSPECT_FLAGS:
            self.stats["suspects_" + f] = sum(1 for s in self.suspects if s["flag"] == f)
        return self.suspects

    # ---- objects -------------------------------------------------------
    def object_rows(self, rows):
        counts = {}
        for rva, (status, _pct, proven, _tu) in self.verdict.items():
            obj = self.code_object(rva)
            if not obj:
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
        dirty = Counter(r["object"] for r in rows if r["look"] and r["primary"] == "1")
        flags = {}
        for s in self.suspects:
            if s["object"]:
                flags.setdefault(s["object"], Counter())[s["flag"]] += 1
        out = []
        prev_lib = ""
        transitions = 0
        for i, o in enumerate(self.layout):
            oid = o["object_id"]
            link = int_or_none(o.get("link_index"))
            c = counts.get(oid, {})
            lib = derive_lib(o)
            lib_from = prev_lib if lib and prev_lib and lib != prev_lib else ""
            if lib_from:
                transitions += 1
            if lib:
                prev_lib = lib
            alt = [o.get("alt_names") or ""] if o.get("alt_names") else []
            r_text = clean(o.get("text_ranges"))
            for tid, owns in self.twins.get(oid, ()):
                to = self.objects[tid]
                t_text = clean(to.get("text_ranges"))
                span_note = (" [text:%s]" % t_text) if t_text and t_text != r_text else ""
                alt.append("held:%s=%s%s" % (tid, (to.get("path") or "-"), span_note))
            fl = flags.get(oid, Counter())
            flag_text = ",".join(f if fl[f] == 1 else "%s:%d" % (f, fl[f]) for f in SUSPECT_FLAGS if fl.get(f))
            tu = (o.get("tu") or "").replace("\\", "/")
            out.append({
                "layout_idx": str(i), "object": oid, "folder": object_folder(o, i),
                "tu": clean(short_src((o.get("tu") or o.get("path") or "").replace("\\", "/"))),
                "path": clean(o.get("path")), "lib": clean(lib), "lib_from": clean(lib_from),
                "library": clean(o.get("library")), "ev": clean(o.get("path_evidence")),
                "conf": clean(o.get("confidence")), "link_index": "" if link is None else str(link),
                "flags": flag_text, "alt_names": clean(";".join(alt), 400),
                "left_edge": clean(o.get("left_edge"), 300), "right_edge": clean(o.get("right_edge"), 300),
                "contradictions": clean(o.get("contradictions"), 300), "vetoes": clean(o.get("vetoes"), 300),
                "owned_functions": str(o.get("owned_functions") or 0),
                "owned_bytes": str(o.get("owned_bytes") or 0), "text_rows": clean(o.get("text_rows")),
                "n_verdicts": str(c.get("n", 0)), "PROVEN": str(c.get("PROVEN", 0)),
                "MATCH": str(c.get("MATCH", 0)), "PARTIAL": str(c.get("PARTIAL", 0)),
                "MISSING": str(c.get("MISSING", 0)), "WRONG": str(c.get("WRONG", 0)),
                "match_dirty": str(dirty.get(oid, 0)), "retail_profile": clean(o.get("flag_profile")),
                "cl_opt": self.cl.get(tu, ""), "zh_vote": clean(self.zh_vote.get(oid, "")),
                "prev_obj": self.layout[i - 1]["object_id"] if i else "",
                "next_obj": self.layout[i + 1]["object_id"] if i + 1 < len(self.layout) else "",
                "text_ranges": clean(o.get("text_ranges")), "textx_ranges": clean(o.get("textx_ranges")),
                "rdata_ranges": clean(o.get("rdata_ranges")), "data_ranges": clean(o.get("data_ranges")),
                "bss_ranges": clean(o.get("bss_ranges")), "xcu_slots": clean(o.get("xcu_slots")),
            })
        self.stats["objects"] = len(out)
        self.stats["objects_in_map"] = len(self.m["objects"])
        self.stats["retained_objects"] = len(self.twins)
        self.stats["twins_folded"] = len(self.alias)
        self.stats["twins_with_rows"] = sum(1 for ts in self.twins.values() for _t, owns in ts if owns)
        self.stats["library_transitions"] = transitions
        self.stats["objects_without_link_index"] = sum(1 for o in out if not o["link_index"])
        self.stats["verdict_tu_mismatches"] = self.tu_mismatch
        return out


def name_union(m, s):
    """Every distinct (rva, raw name) in map names + accepted names, symbol candidates and vtables."""
    pairs = set()
    for r in m["rows"]:
        rva = int(r["rva"], 16)
        for n in [r.get("name")] + list(r.get("accepted_names") or []):
            n = (n or "").strip()
            if n:
                pairs.add((rva, n))
    for name, payload in s.get("symbols", {}).items():
        for c in (payload.get("candidates", []) if isinstance(payload, dict) else []):
            try:
                pairs.add((int(c.get("rva") or "", 16), name))
            except ValueError:
                pass
    for name, entries in s.get("vtables", {}).items():
        for e in entries or []:
            try:
                pairs.add((int(e.get("rva") or "", 16), name))
            except ValueError:
                pass
    return pairs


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
        cmt = "\n".join(prim["_cmt"])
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
    sha_lo = idc_escape((meta.get("retail_sha256") or "").lower())
    sha_hi = idc_escape((meta.get("retail_sha256") or "").upper())
    out.append("static main() {")
    out.append("  auto sha = retrieve_input_file_sha256();")
    out.append('  if (sha != "" && sha != "%s" && sha != "%s") {' % (sha_lo, sha_hi))
    out.append('    msg("[BFME2] REFUSING: input SHA-256 %s is not retail BFME II 1.06 game.dat; nothing changed.\\n", sha);')
    out.append("    return;")
    out.append("  }")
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
============================================
Data only: no bytes of game.dat are included. Built from config/map.json and
config/symbols.json (map {snap12}) at {main12}, verdicts at {vsha12}.
Every file is listed with its SHA-256 in manifest.json.

READ THIS FIRST: every object boundary is a hypothesis
------------------------------------------------------
All {n_objects:,} object extents in the ledger are hypotheses (extent_is_hypothesis
is true for every one of them, including the high-confidence ones). An object
column, folder or banner is the repo's current guess, never a recovered .obj
fact. The "assignment" column says how firm it is:
  assigned_in_repo  a `// FUNCTION:` annotation sits in that mapped TU at the
                    verdict revision (includes both matched and MISSING stubs)
  provisional       the ledger places it there, but the repo does not (yet), or
                    the placement is a gap unit / provisional grade / range claim
  unassigned        no object; the cell is blank on purpose (never nearest-filled)
Code-referenced data keeps its referrer in via_code_rva / via_code_object; a
reference alone never fills "object".
PreRTS.obj and other code-less objects are not modelled; look in the data gaps
and the XCU? suspects.

IDA Pro 7.4 - 9.3+
------------------
1. Open the retail BFME II 1.06 game.dat (SHA-256 {retail12}...) and let
   auto-analysis finish.
2. File -> Script file... -> bfme2_import_ida.py (keep the TSVs beside it).
   This only OPENS THE EXPLORER: it verifies the input hash (any other binary
   is refused), loads the three TSVs, opens the "BFME2 Objects" chooser and adds
   Edit -> BFME2. It makes ZERO changes to your database.
3. Edit -> BFME2:
     BFME2 Objects...            every .obj with flags, verdicts and dirty MATCHes
     Where am I    Ctrl-Shift-B  object, neighbours, src link, ZH pointer,
                                 suspects, and your assigned .obj/source;
                                 copies the GitHub URL
     Next MISSING  Ctrl-Shift-J  next MISSING/PARTIAL function in this .obj
     Assign to .obj...           assign the current function/item (or selected
                   Ctrl-Shift-O  range) to an existing or new .obj
     Assign to source file (.cpp / .h)...
                   Ctrl-Shift-S  assign the current function/item (or selected
                                 range) to a .cpp or .h path (distinguishing
                                 header inlines/templates from .cpp files)
     Apply Annotations to IDB... opt-in writes, each a checkbox: names,
                                 comments, functions, folders, banners, types,
                                 colours. Only names and comments are pre-ticked.
                                 Take an IDA snapshot (Ctrl-Shift-W) or copy your
                                 .i64 first: large Applies exceed IDA's 128 MB
                                 undo buffer.
     Mark object start / end     records a boundary finding
     Export findings...          writes bfme2_findings_*.json (post-Apply edits,
                                 or boundary marks & assignments only if Apply
                                 has not run)
     Export findings (incl. my pre-existing names)...
                                 also exports user names/prototypes you already
                                 had in the IDB before the kit ran
   Batch: idat -A -S"bfme2_import_ida.py --apply=names,comments" game.i64
   applies without a dialog (use --apply=all for all 7 kinds; run_apply() from
   Python does the same).

What "Apply" can name: {code_named:,} code names, {vt_named:,} vtable names,
{data_named:,} proven data names and {tables_named:,} named FieldParse tables
({tables_formatted:,} tables eligible for Types formatting).
Unproven data candidates ({hints:,}) and placeholder names ({placeholders:,})
are comments only. Names with a real identifier on a placeholder class
({partial:,}) are applied unless APPLY_PARTIAL_NAMES = False. Vtable and
FieldParse formatting validates each entry, skips interior user names/types,
and never crosses the next known symbol or the segment end.

Legend
------
Comment & banner codes:
  ev=     object path evidence (F=confirmed file/assert, W=WW/engine match,
          Z=Zero Hour match, L=link-order/import, invented=synthetic gap unit)
  conf=   ledger confidence (high, medium, low)
  grade=  placement grade (confirmed, provisional)
  why=    symbol evidence tags (N:ledger, X:xref/code, S:struct/fields,
          H:historical/unproven data candidate, P:partial/placeholder)
  ver=    repo build verdict at the verdict commit:
            PROVEN / MATCH*  byte-matched AND all symbol references verified
            MATCH            byte-matched (masked relocations)
            PARTIAL N%       partially matched
            MISSING          stub/unwritten in repo
            NO_SOURCE        no `// FUNCTION:` row in repo yet
            WRONG_REF        compiles/matches bytes, wrong symbol reference
            MISNAMED         repo .cpp body symbol disagrees with the ledger
                             identity (NOT a statement that the ledger name is wrong)
zh=File.cpp:L     Zero Hour defines the same Class::method in the same file
zh!=File.cpp:L    Zero Hour defines it in another file (or ours is in unk/)
                  Both are comparison pointers only, never proof of identical
                  code ({zh_same:,} same-file, {zh_other:,} other-file pointers).
look=casts:3,...  a MATCH function whose source still carries lexical debt:
                  casts, void*, raw-off (this/member arithmetic, literal
                  FieldParse offsets), enum#, addr-name, forcer, m_unk uses.
                  Shown only when dirty ({dirty:,} functions).
Suspect flags (bfme2_suspects.tsv, one row per witness; "flags" column):
  ZH!=    ZH puts the function in another file than our non-F file name
  ZHVOTE  unnamed unk/ object where 3+ functions point to one ZH file
  HELD    retained object whose newer map proposal names a different file or .text span
  ALT     object has alternate candidate names
  OWN!=   data in one object's range referenced only by another object's code
  CL!=    the TU's `// cl:` optimisation disagrees with the retail flag shape
  XCU?    static initializer with no object (unassigned .CRT$XC slot)
{n_suspects:,} witnesses: {suspect_counts}.
Library boundary banners mark the first object of a new library family
(e.g. GameEngine -> WWVegas). Proposal twins of retained objects that own no
rows ({twins_folded}) are folded into the retained object (their competing
paths/ranges stay listed in alt_names).

Sharing what you found
----------------------
Rename functions, assign them directly to an existing/new .obj (Ctrl-Shift-O) or
.cpp/.h source file (Ctrl-Shift-S), drag them between .obj folders (requires
"Folders" ticked in Apply), create new folders under /BFME2/text/<band>/ for
objects that should be split, mark boundaries and edit local types. Then
Edit -> BFME2 -> Export findings... (or "Export findings (incl. my pre-existing
names)..." to share names you already had in your IDB) and attach the JSON to a
new "IDA/Ghidra findings" issue: {repo}/issues/new?template=ida-findings.yml
The export holds names, RVAs, assignments, folder moves, types and prototypes;
never bytes or disassembly.

Other files
-----------
bfme2_symbols.tsv          every (address, ledger name) pair: map names and all
                           accepted aliases, every symbols.json candidate and
                           every vtable name ({name_pairs:,} pairs; apply=1 rows
                           are what Apply names, primary=1 is one row per VA).
                           Coverage is repo ledger names and candidates, not a
                           recovered retail symbol table.
bfme2_objects.tsv          .obj units in .text layout order with flags
bfme2_suspects.tsv         placement witnesses (flag, object, va, rva, path, detail)
bfme2_symbols.idc          IDC fallback for IDA without Python (checks retail
                           SHA-256 when stored, creates missing functions, names
                           dummy-named addresses only and never removes comments)
bfme2_ghidra_symbols.txt   Ghidra: Script Manager -> ImportSymbolsScript.py
bfme2_import_ghidra.py     Ghidra: builds a "BFME2 objects" Program Tree with one
                           fragment per .obj (asks for bfme2_objects.tsv)
"""


def assemble(m, s, v, src_index, ctx, extras=None):
    """Join the ledger into symbol rows (sorted), object rows (layout order) and suspects."""
    kit = Kit(m, s, v, src_index, ctx, extras)
    rows = kit.code_rows() + kit.vtable_rows() + kit.data_rows() + kit.table_rows()
    rows = kit.merge_pairs(rows)
    groups = kit.resolve(rows)
    kit.finish_rows(rows)
    rows.sort(key=lambda r: (r["_rva"], int(r["kind_rank"]), r["name"]))
    kit.build_suspects(rows)
    objects = kit.object_rows(rows)
    return kit, rows, groups, objects


def build_kit(repo, out, verdicts_path=None, ancestry_override=None, zip_path=None):
    m, s, v = load_inputs(repo, verdicts_path)
    vsha = (v or {}).get("sha", "")
    src_ref = vsha or "HEAD"
    src_index, src_dups, per_file = build_src_index(repo, src_ref)
    src_note = src_ref
    if src_index is None and vsha:
        src_ref = "HEAD"
        src_index, src_dups, per_file = build_src_index(repo, "HEAD")
        src_note = "HEAD (verdict sha %s not available locally)" % vsha[:12]
    if src_index is None:
        src_index, src_dups, per_file = {}, 0, {}
        src_note = "none"
    if src_ref == "HEAD":
        _, head = git(repo, "rev-parse", "HEAD")
        src_ref = head.strip()
        if src_note == "HEAD":
            src_note = src_ref
    ctx = resolve_git_context(repo, vsha, ancestry_override)
    look, look_note = build_look_index(repo, src_ref, per_file) if per_file else ({}, "none")
    zh, zh_files = build_zh_index(repo)
    extras = {"look": look, "zh": zh, "cl": build_cl_index(repo, src_ref)}

    kit, rows, groups, objects = assemble(m, s, v, src_index, ctx, extras)
    st = kit.stats
    union = name_union(m, s)
    have = {(r["_rva"], r["name"]) for r in rows if r["name"] and r["kind"] != "table"}
    missing = sorted(union - have)
    if missing:
        raise SystemExit("bfme2_symbols.tsv would drop %d (rva, name) pairs, first %r" % (len(missing), missing[:3]))
    applied = [r for r in rows if r["apply"] == "1"]
    st["name_union_pairs"] = len(union)
    st["name_union_missing"] = len(missing)
    st["symbol_rows"] = len(rows)
    st["symbol_vas"] = len(groups)
    st["applied_names"] = len(applied)
    for k in ("code", "vtable", "data", "table"):
        st["applied_" + k] = sum(1 for r in applied if r["kind"] == k)
    st["applied_partial"] = sum(1 for r in applied if r["name_class"] == "partial")
    st["placeholder_rows"] = sum(1 for r in rows if r["name_class"] == "placeholder" and r["name"])
    for c in ("real", "partial", "placeholder"):
        st["class_" + c] = sum(1 for r in rows if r["name_class"] == c and r["name"])
    for a in ASSIGNMENTS:
        st["assignment_" + a] = sum(1 for r in rows if r["assignment"] == a)
    st["unproven_hint_rows_applied"] = sum(1 for r in applied if r["kind"] == "hint")
    st["src_index_rvas"] = len(src_index)
    st["src_index_duplicates"] = src_dups
    st["verdict_rows"] = len(kit.verdict)
    st["verdict_rows_with_src"] = sum(1 for r in kit.verdict if r in src_index)
    st["zh_index_files"] = zh_files
    st["zh_index_keys"] = len(zh)
    st["zh_index_defs"] = sum(len(v) for v in zh.values())
    st["look_index_functions"] = len(look)

    meta = {
        "kit_version": KIT_VERSION, "map_snapshot": m["snapshot"], "verdict_sha": vsha,
        "retail_sha256": s["retail_sha256"],
        "retail_md5": RETAIL_MD5 if (s.get("retail_sha256") or "").lower() == RETAIL_SHA256 else "",
        "main_sha": ctx["main_sha"], "src_ref": src_ref, "repo_url": REPO_URL,
        "image_base": IMAGE_BASE, "zh_root": ZH_ROOT,
    }

    os.makedirs(out, exist_ok=True)
    files = {}

    def emit(name, text=None, rows_count=None):
        path = os.path.join(out, name)
        if text is not None:
            write_text(path, text)
        files[name] = {"sha256": sha256_file(path), "bytes": os.path.getsize(path), "rows": rows_count}

    for name, columns, data in (("bfme2_symbols.tsv", SYMBOL_COLUMNS, rows),
                                ("bfme2_objects.tsv", OBJECT_COLUMNS, objects),
                                ("bfme2_suspects.tsv", SUSPECT_COLUMNS, kit.suspects)):
        write_tsv(os.path.join(out, name), columns, data)
        emit(name, rows_count=len(data))

    meta["tsv_sha256"] = {n: files[n]["sha256"] for n in ("bfme2_symbols.tsv", "bfme2_objects.tsv",
                                                          "bfme2_suspects.tsv")}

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
        n_objects=st["objects_in_map"], code_named=st["applied_code"], vt_named=st["applied_vtable"],
        data_named=st["applied_data"], tables_named=st["applied_table"],
        tables_formatted=st["typed_tables"], hints=st["data_unproven_hints"],
        placeholders=st["placeholder_rows"], partial=st["applied_partial"], zh_same=st["zh_same"],
        zh_other=st["zh_other"], dirty=st["look_dirty_match"], n_suspects=st["suspects"],
        suspect_counts=", ".join("%s %d" % (f, st["suspects_" + f]) for f in SUSPECT_FLAGS),
        twins_folded=st["twins_folded"], name_pairs=st["name_union_pairs"]))

    manifest = {
        "schema": KIT_SCHEMA, "kit_version": KIT_VERSION, "main_sha": ctx["main_sha"],
        "main_committed_utc": ctx["main_committed_utc"], "map_snapshot": m["snapshot"],
        "verdict_sha": vsha, "verdict_ancestry": ctx["verdict_ancestry"], "src_index_ref": src_note,
        "look_source": look_note, "zh_root": ZH_ROOT if zh_files else "",
        "retail_sha256": s["retail_sha256"], "stats": dict(sorted(st.items())),
        "files": dict(sorted(files.items())),
    }
    write_text(os.path.join(out, "manifest.json"), json.dumps(manifest, indent=1, sort_keys=True) + "\n")

    if zip_path:
        write_zip(out, zip_path, sorted(files) + ["manifest.json"])
    return manifest


def write_zip(out, zip_path, file_names=None):
    """Deterministic zip: fixed timestamps, sorted manifest allowlist, fixed permissions."""
    names = sorted(set(file_names)) if file_names is not None else sorted(
        n for n in os.listdir(out) if os.path.isfile(os.path.join(out, n)))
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
