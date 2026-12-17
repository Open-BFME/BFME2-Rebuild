"""Span-exact audit of emission forcers in the rebuilt objects of one nightly: which ones the link still needs.

  python3 -B ci/nightly/coff_audit.py OBJ [OBJ ...] [--sources CHECKOUT] [--names LIBRARY_NAMES]
      [--baseline baseline/game.dat] [--projection PROJECTION.json] [--out AUDIT.json]

The nightly calls audit() from link_census.py --forcers-out over the complete object set of a run; the command form
prints the same inventory for objects at hand.

An emission forcer is a data definition G whose only content is the address of a function F (a function pointer or
a pointer to member), written so that the compiler emits F. G is a COFF-verified candidate iff

  1. no name of G is compiler metadata (??_7, ??_8, ??_R, ??_B, ??_C@, __real@, __xmm@) and G is not in .CRT$*;
  2. G is no retail data root (a name the original program exports) and no directive root (/include:, /export:,
     /entry: of any object);
  3. G's own byte span (from its value to the next symbol of the section, section symbols left out first; trailing
     zero alignment bytes tolerated) has function-pointer shape: 4, 8, 12 or 16 bytes, or an array of code
     addresses, with at least one code relocation, no relocation to data or strings and, past 16 bytes, no other
     non-zero byte;
  4. no relocation of any rebuilt object reaches G's span except from G itself (debug sections and G's own
     associative sections do not count), and no weak external or /alternatename directive names G as its default.

Live roots are exactly (i) every non-COMDAT external definition, less the candidate spans, (ii) every external
COMDAT definition with selection 1 (no duplicates), (iii) every non-associative .CRT$X* section, (iv) the retail data
roots and the directive roots, and (v) the roots of a retained reference-base projection. COMDATs selected on demand
(selection 2 or 6, or any other) are not roots, and an associative section lives and refers only through its parent.
All candidate spans are deleted at once; F is reachable when a live span refers to it (directly, through an
alternate name or weak default) or one of its definitions is itself a root. A name with copies compiled under
different profiles may link a different body, so it is never counted as reachable.

Each candidate is REDUNDANT_CANDIDATE when every F stays reachable and G's storage is unreferenced by the retained
objects of the reference base, else LOAD_BEARING_HOLD. A forcer written in the source with internal linkage
(`static`, or a const object without `extern`) that the compiler dropped from its object is DEAD_NOOP. Library
names (link-names/library-names.txt) only satisfy references; they never count as references into the rebuilt
objects. Until a complete retained reference-base projection is bound (--projection), the storage of G cannot be
shown unreferenced, so every candidate is held: the inventory says rebuilt-objects-only and keeps the verdict the
rebuilt objects alone give as rebuilt_verdict.
"""
import argparse
import bisect
import collections
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import odr_census  # noqa: E402

POLICY_VERSION = 1
SCHEMA = "bfme2-emission-forcers/1"
PROJECTION_SCHEMA = "bfme2-retained-ref-projection/1"
SCN_CNT_CODE = 0x20
SCN_CNT_INITIALIZED_DATA = 0x40
SCN_CNT_UNINITIALIZED_DATA = 0x80
SCN_LNK_INFO = 0x200
SCN_LNK_REMOVE = 0x800
SCN_LNK_COMDAT = 0x1000
SCN_LNK_NRELOC_OVFL = 0x01000000
REL_ABSOLUTE, REL_DIR32, REL_DIR32NB, REL_SECTION, REL_SECREL, REL_SECREL7, REL_REL32 = 0, 6, 7, 0xA, 0xB, 0xD, 0x14
ADDEND_TYPES = (REL_DIR32, REL_DIR32NB, REL_REL32)
DEBUG_TYPES = (REL_SECTION, REL_SECREL, REL_SECREL7)
METADATA = ("??_7", "??_8", "??_R", "??_B", "??_C@", "__real@", "__xmm@")
ROOT_DIRECTIVES = ("include", "export", "entry")
IGNORED_DIRECTIVES = ("defaultlib", "nodefaultlib", "failifmismatch", "manifestdependency", "disallowlib")
REDUNDANT, HOLD, DEAD = "REDUNDANT_CANDIDATE", "LOAD_BEARING_HOLD", "DEAD_NOOP"
CLASSIFICATIONS = (REDUNDANT, HOLD, DEAD)


class Coff:
    """One COFF object: sections (1-based, with raw bytes, relocations and COMDAT data) and the symbol table (an
    auxiliary record is None at its own index)."""

    def __init__(self, data, name="object"):
        self.name = name
        if len(data) < 20:
            raise ValueError(f"{name}: expected a COFF header; found {len(data)} bytes")
        machine, nsec, _, symptr, nsym, optsz, _ = struct.unpack_from("<HHIIIHH", data, 0)
        if machine == 0 and nsec == 0xFFFF:
            raise ValueError(f"{name}: expected a plain COFF object; found an anonymous or big object")
        strtab = symptr + nsym * 18
        if strtab + 4 > len(data):
            raise ValueError(f"{name}: expected the symbol and string tables inside the file")

        def string(offset):
            end = data.index(b"\0", strtab + offset)
            return data[strtab + offset:end].decode("latin-1")

        self.sections = [None]
        off = 20 + optsz
        for _ in range(nsec):
            raw_name = data[off:off + 8].rstrip(b"\0")
            sname = string(int(raw_name[1:])) if raw_name.startswith(b"/") else raw_name.decode("latin-1")
            _, _, size, rawptr, relptr, _, nrel, _, chars = struct.unpack_from("<IIIIIIHHI", data, off + 8)
            relocs = []
            count, first = nrel, 0
            if chars & SCN_LNK_NRELOC_OVFL and nrel == 0xFFFF:
                count = struct.unpack_from("<I", data, relptr)[0]       # the first record holds the real count
                first = 1
            for k in range(first, count):
                va, sym, typ = struct.unpack_from("<IIH", data, relptr + 10 * k)
                relocs.append((va, sym, typ))
            raw = b"" if chars & SCN_CNT_UNINITIALIZED_DATA or not rawptr else data[rawptr:rawptr + size]
            self.sections.append({"name": sname, "size": size, "chars": chars, "raw": raw, "relocs": relocs,
                                  "sel": 0, "assoc": 0, "checksum": None})
            off += 40
        self.symbols = []
        i = 0
        while i < nsym:
            e = symptr + i * 18
            n = data[e:e + 8]
            name = string(struct.unpack_from("<I", n, 4)[0]) if n[:4] == b"\0\0\0\0" else n.rstrip(b"\0").decode("latin-1")
            value, sec, typ, cls, naux = struct.unpack_from("<IhHBB", data, e + 8)
            aux = data[e + 18:e + 18 + 18 * naux]
            sym = {"index": i, "name": name, "value": value, "sec": sec, "type": typ, "cls": cls, "naux": naux,
                   "aux": aux}
            self.symbols.append(sym)
            self.symbols.extend([None] * naux)
            if self.is_section_symbol(sym):
                length, _, _, checksum, number, sel = struct.unpack_from("<IHHIHB", aux, 0)
                s = self.sections[sec]
                if s["chars"] & SCN_LNK_COMDAT and not s["sel"]:
                    s["sel"], s["assoc"], s["checksum"] = sel, number if sel == 5 else 0, checksum
            i += 1 + naux

    def is_section_symbol(self, sym):
        """A section's own symbol (static, with an auxiliary record, named as its section): it names the section,
        not a span inside it, so it never owns bytes."""
        return (sym is not None and sym["cls"] == 3 and sym["naux"] > 0 and 0 < sym["sec"] < len(self.sections)
                and sym["name"] == self.sections[sym["sec"]]["name"])

    def root(self, sec):
        """The section an associative section lives and dies with (itself when it is not associative)."""
        seen = set()
        while self.sections[sec]["sel"] == 5 and self.sections[sec]["assoc"] and sec not in seen:
            seen.add(sec)
            sec = self.sections[sec]["assoc"]
        return sec

    def addend(self, sec, va, typ):
        raw = self.sections[sec]["raw"]
        if typ in ADDEND_TYPES and va + 4 <= len(raw):
            return struct.unpack_from("<I", raw, va)[0]
        return 0

    def directives(self):
        """[(key, value, token)] of every .drectve option, written with '/' or '-'."""
        out = []
        for s in self.sections[1:]:
            if s["name"] != ".drectve":
                continue
            text = s["raw"].decode("latin-1", "replace")
            for token in re.findall(r'(?:[^\s"]|"[^"]*")+', text):
                if token[:1] not in "/-":
                    out.append(("", "", token))
                    continue
                option = token[1:]
                key, _, value = option.partition(":")
                out.append((key.lower(), value.strip('"'), token))
        return out


def metadata(name):
    return name.startswith(METADATA)


def debug_section(s):
    return s["name"].startswith(".debug") or s["name"] == ".drectve" or bool(s["chars"] & (SCN_LNK_REMOVE | SCN_LNK_INFO))


class Unit:
    """The spans of one object: per section, its owning symbols sorted by value (section symbols and labels left
    out); a COMDAT section is one span, an associative one belongs to its parent's."""

    def __init__(self, index, coff, label, profile):
        self.index, self.coff, self.label, self.profile = index, coff, label, profile
        self.owners = {}
        groups = collections.defaultdict(lambda: collections.defaultdict(list))
        for sym in coff.symbols:
            if sym is None or sym["sec"] <= 0 or sym["cls"] not in (2, 3) or coff.is_section_symbol(sym):
                continue
            groups[sym["sec"]][sym["value"]].append(sym["index"])
        for sec, by_value in groups.items():
            self.owners[sec] = sorted(by_value.items())
        self.starts = {sec: [v for v, _ in owners] for sec, owners in self.owners.items()}
        self.sorted_relocs = {sec: sorted(s["relocs"]) for sec, s in enumerate(coff.sections) if s is not None}
        self.reloc_vas = {sec: [r[0] for r in relocs] for sec, relocs in self.sorted_relocs.items()}

    def comdat(self, sec):
        return bool(self.coff.sections[sec]["chars"] & SCN_LNK_COMDAT)

    def span(self, sec, offset):
        """The node (object, section, start) holding byte `offset` of section `sec`; start -1 is the unowned head."""
        sec = self.coff.root(sec)
        if self.comdat(sec):
            return (self.index, sec, 0)
        starts = self.starts.get(sec, [])
        k = bisect.bisect_right(starts, offset) - 1
        return (self.index, sec, starts[k] if k >= 0 else -1)

    def span_end(self, sec, start):
        starts = self.starts.get(sec, [])
        k = bisect.bisect_right(starts, start)
        return starts[k] if k < len(starts) else self.coff.sections[sec]["size"]

    def relocs_in(self, sec, start, end):
        """The relocations of section `sec` whose site lies in [start, end)."""
        vas = self.reloc_vas.get(sec, [])
        return self.sorted_relocs[sec][bisect.bisect_left(vas, start):bisect.bisect_left(vas, end)] if vas else []

    def symbols_at(self, node):
        _, sec, start = node
        if self.comdat(sec):
            return [i for _, idx in self.owners.get(sec, []) for i in idx]
        return next((idx for v, idx in self.owners.get(sec, []) if v == start), [])


def code_target(coff, sym):
    """True when a relocation to `sym` lands in code: a function symbol, or a symbol of a code section."""
    if (sym["type"] >> 4) == 2:
        return True
    return sym["sec"] > 0 and bool(coff.sections[sym["sec"]]["chars"] & SCN_CNT_CODE)


def read_projection(path):
    """A retained reference-base projection: {complete, roots, incoming, digest}; incomplete when absent."""
    empty = {"complete": False, "roots": set(), "incoming": set(), "digest": None,
             "reason": "no retained reference-base projection was supplied"}
    if not path:
        return empty
    try:
        raw = Path(path).read_bytes()
        doc = json.loads(raw)
    except (OSError, ValueError) as e:
        return dict(empty, reason=f"the retained reference-base projection is unreadable: {e}")
    names = ("roots", "incoming")
    if (not isinstance(doc, dict) or doc.get("schema") != PROJECTION_SCHEMA or doc.get("complete") is not True
            or not all(isinstance(doc.get(k), list) and all(isinstance(x, str) and x for x in doc[k]) for k in names)
            or not isinstance(doc.get("reference_base"), str) or not doc["reference_base"]):
        return dict(empty, reason="the retained reference-base projection is not complete and bound")
    return {"complete": True, "roots": set(doc["roots"]), "incoming": set(doc["incoming"]),
            "digest": hashlib.sha256(raw).hexdigest(), "reason": None}


def pe_exports(data):
    """Names the PE image exports (its export directory), the retail data roots."""
    if data[:2] != b"MZ":
        raise ValueError("expected a PE image (MZ)")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("expected a PE signature")
    nsec, optsz = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    if struct.unpack_from("<H", data, opt)[0] != 0x10B:
        raise ValueError("expected a 32-bit PE image")
    export_rva = struct.unpack_from("<I", data, opt + 96)[0]
    sections = []
    for k in range(nsec):
        s = opt + optsz + 40 * k
        vsize, va, rawsz, rawptr = struct.unpack_from("<IIII", data, s + 8)
        sections.append((va, max(vsize, rawsz), rawptr))

    def at(rva):
        for va, size, rawptr in sections:
            if va <= rva < va + size:
                return rawptr + rva - va
        raise ValueError(f"expected RVA {rva:#x} inside a section")
    if not export_rva:
        return []
    d = at(export_rva)
    count, names_rva = struct.unpack_from("<I", data, d + 24)[0], struct.unpack_from("<I", data, d + 32)[0]
    out = []
    for k in range(count):
        p = at(struct.unpack_from("<I", data, at(names_rva) + 4 * k)[0])
        out.append(data[p:data.index(b"\0", p)].decode("latin-1"))
    return sorted(set(out))


# ------------------------------------------------------------------------------------------- source forcers
def namespace_statements(text):
    """[(line, [tokens])] of every statement at namespace scope (outside any function, class or initializer)."""
    toks = odr_census.tokens(odr_census.strip(text))
    out, cur, i = [], [], 0
    while i < len(toks):
        t, line = toks[i]
        if t == "namespace" or (t == "extern" and i + 2 < len(toks) and toks[i + 1][0].startswith('"')
                                and toks[i + 2][0] == "{"):
            j = i + 1
            while j < len(toks) and toks[j][0] not in ("{", ";"):
                j += 1
            if j < len(toks) and toks[j][0] == "{":
                cur = []
                i = j + 1                                             # enter: its statements are at namespace scope
                continue
        if t == "{":
            if cur and cur[-1][0] == "=":                             # an aggregate initializer stays in the statement
                close = odr_census.skip_balanced(toks, i, "{", "}")
                cur.extend(toks[i:close])
                i = close
                continue
            i = odr_census.skip_balanced(toks, i, "{", "}")           # a function, class or enum body
            cur = []
            if i < len(toks) and toks[i][0] == ";":
                i += 1
            continue
        if t == "}":
            cur = []
            i += 1
            continue
        if t == ";":
            if cur:
                out.append((cur[0][1], [x for x, _ in cur]))
            cur = []
            i += 1
            continue
        cur.append((t, line))
        i += 1
    return out


FORCER = re.compile(r"^(?P<spec>(?:(?:static|extern|const|volatile)\s+)*)[\w:<>,\s*&]+?\(\s*(?:__\w+\s+)?"
                    r"(?:[A-Za-z_][\w:<>]*\s*::\s*)?\*\s*(?P<const>const\s+)?(?P<name>[A-Za-z_]\w*)\s*\)\s*"
                    r"\([^=]*\)\s*(?:const\s*)?=\s*&?\s*(?:::\s*)?[A-Za-z_][\w<>]*(?:\s*::\s*~?[A-Za-z_][\w<>]*)*\s*$")


def source_forcers(text):
    """[{name, line, internal}] of the function-pointer or member-pointer definitions at namespace scope whose
    initializer is a single function's address. internal: `static`, or a const object without `extern`."""
    out = []
    for line, toks in namespace_statements(text):
        stmt = " ".join(toks)
        m = FORCER.match(stmt)
        if not m:
            continue
        spec = m.group("spec").split()
        internal = "static" in spec or (bool(m.group("const")) and "extern" not in spec)
        out.append({"name": m.group("name"), "line": line, "internal": internal})
    return out


def forcer_symbol(coff, name):
    """The data symbols of `coff` a source-level variable `name` compiles to (C++ or C decoration)."""
    pattern = re.compile(r"\?" + re.escape(name) + r"@(?:[A-Za-z_$][\w$]*@)*@3|_" + re.escape(name) + r"\Z")
    return [s for s in coff.symbols if s is not None and s["sec"] > 0 and s["cls"] in (2, 3) and pattern.match(s["name"])]


# --------------------------------------------------------------------------------------------- the audit
def audit(objects, sources=None, library_names=(), retail_roots=(), projection=None):
    """The forcer inventory of `objects`: [(label, bytes, compile profile or None)] of one complete build.
    sources: {label: source text} for the lexical DEAD_NOOP check (a label without text is not checked)."""
    projection = projection or read_projection(None)
    units, notes = [], []
    for index, (label, data, profile) in enumerate(objects):
        units.append(Unit(index, Coff(data, label), label, profile))
    library = set(library_names)
    retail = set(retail_roots)
    providers = collections.defaultdict(list)          # name -> [(unit, node, selection)]
    aliases = {}                                        # name -> default name (weak externals and /alternatename)
    directive_roots, directive_forcers = set(), []
    for u in units:
        c = u.coff
        for sym in c.symbols:
            if sym is None:
                continue
            if sym["cls"] == 2 and sym["sec"] > 0:
                providers[sym["name"]].append((u.index, u.span(sym["sec"], sym["value"]),
                                               c.sections[c.root(sym["sec"])]["sel"]))
            elif sym["cls"] == 105 and sym["naux"]:
                tag = struct.unpack_from("<I", sym["aux"], 0)[0]
                if tag < len(c.symbols) and c.symbols[tag] is not None:
                    aliases.setdefault(sym["name"], c.symbols[tag]["name"])
        for key, value, token in c.directives():
            if key == "alternatename" and "=" in value:
                a, b = value.split("=", 1)
                aliases.setdefault(a, b)
            elif key in ROOT_DIRECTIVES and value:
                name = value.split(",")[0].split("=")[-1]
                directive_roots.add(name)
                if key == "include" and not template_static(c, name):
                    directive_forcers.append({"object": u.label, "directive": token})
            elif key not in IGNORED_DIRECTIVES:
                notes.append(f"{u.label}: unsupported linker directive {token}")

    def resolve(name, depth=0):
        """[(name, providers)] a reference to `name` binds to: its definitions, else its alternate or weak default."""
        if providers.get(name) or name in library or depth > 8 or name not in aliases:
            return [(name, providers.get(name, []))]
        return [(name, [])] + resolve(aliases[name], depth + 1)

    edges = collections.defaultdict(set)              # node -> {("node", node) | ("name", name)}
    incoming = collections.defaultdict(set)           # node -> {source node}, rebuilt objects only
    for u in units:
        c = u.coff
        for sec in range(1, len(c.sections)):
            s = c.sections[sec]
            if debug_section(s):
                continue
            for va, symidx, typ in s["relocs"]:
                if typ == REL_ABSOLUTE or typ in DEBUG_TYPES or symidx >= len(c.symbols) or c.symbols[symidx] is None:
                    continue
                src = u.span(sec, va)
                sym = c.symbols[symidx]
                if sym["sec"] > 0 and sym["cls"] != 2:
                    offset = c.addend(sec, va, typ) if c.is_section_symbol(sym) else sym["value"]
                    dst = u.span(sym["sec"], offset)
                    edges[src].add(("node", dst))
                    if dst != src:
                        incoming[dst].add(src)
                elif sym["cls"] in (2, 105) and sym["sec"] >= 0:
                    edges[src].add(("name", sym["name"]))
    by_name_in = collections.defaultdict(set)
    for src, targets in edges.items():
        for kind, t in targets:
            if kind == "name":
                by_name_in[t].add(src)

    # candidate spans
    alias_defaults = set(aliases.values())
    candidates = []
    for u in units:
        c = u.coff
        for sec in range(1, len(c.sections)):
            s = c.sections[sec]
            if (debug_section(s) or s["chars"] & SCN_CNT_CODE or not s["chars"] & SCN_CNT_INITIALIZED_DATA
                    or s["name"].startswith(".CRT$") or s["sel"] == 5):
                continue
            starts = [0] if u.comdat(sec) else [v for v, _ in u.owners.get(sec, [])]
            for start in starts:
                node = (u.index, sec, start)
                syms = [c.symbols[i] for i in u.symbols_at(node)]
                cand = forcer_span(u, sec, start, syms)
                if not cand:
                    continue
                names = [x["name"] for x in syms if x["cls"] == 2]
                if any(n in retail or n in directive_roots for n in names):
                    continue
                refs = {x for x in incoming.get(node, ()) if x != node}
                for n in names:
                    refs |= {x for x in by_name_in.get(n, ()) if x != node}
                if refs or any(n in alias_defaults for n in names):
                    continue
                candidates.append(dict(cand, node=node, unit=u, names=names, symbols=[x["name"] for x in syms]))
    removed = {c["node"] for c in candidates}

    # live set with every candidate span deleted at once
    roots = set()
    for u in units:
        c = u.coff
        for sym in c.symbols:
            if sym is None or sym["cls"] != 2 or sym["sec"] <= 0:
                continue
            sec = c.root(sym["sec"])
            if not u.comdat(sec) or c.sections[sec]["sel"] == 1:
                roots.add(u.span(sym["sec"], sym["value"]))
        for sec in range(1, len(c.sections)):
            s = c.sections[sec]
            if s["name"].startswith(".CRT$X") and s["sel"] != 5 and not debug_section(s):
                roots.add((u.index, sec, 0 if u.comdat(sec) else -1))
                roots.update((u.index, sec, v) for v, _ in u.owners.get(sec, []))
    for name in sorted(retail | directive_roots | projection["roots"]):
        for _, provs in resolve(name):
            roots.update(n for _, n, _ in provs)
    live, reached = set(), set()
    pending = [n for n in roots if n not in removed]
    live.update(pending)
    multi = {}

    def bind(name):
        """Nodes a live reference to `name` keeps: its only provider, or, for several copies, nothing beyond the
        name itself (which copy links is not modelled, so none of their own references is credited)."""
        out = []
        for alias, provs in resolve(name):
            reached.add(alias)
            provs = [p for p in provs if p[1] not in removed]
            if len(provs) == 1:
                out.append(provs[0][1])
            elif provs:
                multi[alias] = provs
        return out

    while pending:
        node = pending.pop()
        for kind, t in edges.get(node, ()):
            for target in ([t] if kind == "node" else bind(t)):
                if target not in live and target not in removed:
                    live.add(target)
                    pending.append(target)

    def reachable(target):
        """(reachable, reason) of one relocation target of a forcer."""
        kind, t = target
        if kind == "node":
            return (t in live, None if t in live else "a static target only the forcers reach")
        names = [n for n, _ in resolve(t)]
        provs = [p for n in names for p in providers.get(n, [])]
        profiles = {units[p[0]].profile for p in provs}
        if len(provs) > 1 and (len(profiles) > 1 or None in profiles):
            return False, f"{t} has copies compiled under different or unmeasured profiles"
        if any(p[1] in live for p in provs) or any(n in reached for n in names):
            return True, None
        if not provs and t in library:
            return False, f"{t} is defined only by a library; no rebuilt object refers to it"
        return False, f"{t} is reached only through the forcers"

    rows = []
    for cand in candidates:
        u = cand["unit"]
        targets, reasons = [], []
        for target in cand["targets"]:
            ok, why = reachable(target)
            label = target[1] if target[0] == "name" else node_label(units, target[1])
            targets.append({"target": label, "reachable": ok})
            if why:
                reasons.append(why)
        verdict = REDUNDANT if all(t["reachable"] for t in targets) else HOLD
        holds = list(reasons)
        if notes:
            holds.append("an object carries a linker directive this audit does not model")
        if not projection["complete"]:
            holds.append(f"retained reference-base storage unknown: {projection['reason']}")
        elif any(n in projection["incoming"] or n in projection["roots"] for n in cand["names"] + cand["symbols"]):
            holds.append("the storage is referenced by a retained reference-base object")
        rows.append({"object": u.label, "section": u.coff.sections[cand["node"][1]]["name"],
                     "offset": cand["node"][2], "size": cand["size"], "symbols": sorted(cand["symbols"]),
                     "linkage": "external" if cand["names"] else "static", "shape": cand["shape"],
                     "targets": targets, "rebuilt_verdict": verdict,
                     "classification": REDUNDANT if verdict == REDUNDANT and not holds else HOLD,
                     "reasons": sorted(set(holds))})
    rows.sort(key=lambda r: (r["object"], r["section"], r["offset"]))

    dead, lexical = [], 0
    by_label = {u.label: u for u in units}
    for label, text in sorted((sources or {}).items()):
        u = by_label.get(label)
        if u is None or text is None:
            continue                                     # a source file with no object is not judged here
        for f in source_forcers(text):
            lexical += 1
            if f["internal"] and not forcer_symbol(u.coff, f["name"]):
                dead.append({"object": label, "line": f["line"], "name": f["name"], "classification": DEAD})
    counts = collections.Counter(r["classification"] for r in rows)
    counts[DEAD] += len(dead)
    return {"candidates": rows, "dead_noop": dead, "directive_forcers": sorted(directive_forcers,
                                                                              key=lambda d: (d["object"], d["directive"])),
            "lexical_forcers": lexical, "notes": sorted(set(notes)),
            "counts": {k: counts[k] for k in CLASSIFICATIONS},
            "inventory": "bound" if projection["complete"] else "rebuilt-objects-only",
            "projection": {"complete": projection["complete"], "digest": projection["digest"],
                           "reason": projection["reason"]}}


def node_label(units, node):
    u = units[node[0]]
    syms = [u.coff.symbols[i]["name"] for i in u.symbols_at(node)]
    return f"{u.label}:{u.coff.sections[node[1]]['name']}+{node[2]}" + (f" ({syms[0]})" if syms else "")


def template_static(coff, name):
    """A compiler-written /include: of a template's static member defined in this object, whose initializer is an
    associative (selection 5) .CRT$XCU entry of the member's section."""
    if "?$" not in name:
        return False
    for sym in coff.symbols:
        if sym is not None and sym["name"] == name and sym["sec"] > 0 and sym["cls"] == 2:
            for s in coff.sections[1:]:
                if s["name"] == ".CRT$XCU" and s["sel"] == 5 and s["assoc"] == sym["sec"]:
                    return True
    return False


def forcer_span(u, sec, start, syms):
    """{size, shape, targets} when the span at `start` has function-pointer shape (rule 3), else None."""
    c = u.coff
    if not syms or any(metadata(x["name"]) or x["cls"] not in (2, 3) for x in syms):
        return None
    end = u.span_end(sec, start) if not u.comdat(sec) else c.sections[sec]["size"]
    raw = c.sections[sec]["raw"]
    relocs = [(va, i, t) for va, i, t in u.relocs_in(sec, start, end) if t not in DEBUG_TYPES]
    if not relocs or not raw:
        return None
    targets = []
    for va, symidx, typ in relocs:
        target = c.symbols[symidx] if symidx < len(c.symbols) else None
        if typ != REL_DIR32 or target is None or not code_target(c, target):
            return None                                   # a string, data or relative relocation: not a forcer
        if target["sec"] > 0 and target["cls"] != 2:
            offset = c.addend(sec, va, typ) if c.is_section_symbol(target) else target["value"]
            targets.append(("node", u.span(target["sec"], offset)))
        else:
            targets.append(("name", target["name"]))
    body = raw[start:end]
    covered = set()
    for va, _, _ in relocs:
        covered.update(range(va - start, va - start + 4))
    last = max([k for k, b in enumerate(body) if b] + [max(covered)])
    size = (last + 4) // 4 * 4
    if size in (4, 8, 12, 16):
        shape = "pointer"
    elif (all(k in covered or k >= len(body) or body[k] == 0 for k in range(size))
          and all((va - start) % 4 == 0 for va, _, _ in relocs)):
        shape = "array"
    else:
        return None
    return {"size": size, "shape": shape, "targets": sorted(set(targets), key=str)}


def source_texts(checkout, names):
    """{object name: source text} for each object name a file under CHECKOUT/src compiles to (path with '/' as
    '_', plus .obj); an object no file maps to has no text, so it gets no DEAD_NOOP check."""
    wanted, out = set(names), {}
    root = Path(checkout)
    for p in sorted((root / "src").rglob("*")):
        if p.is_file() and p.suffix.lower() in (".c", ".cpp"):
            name = p.relative_to(root).as_posix().replace("/", "_") + ".obj"
            if name in wanted:
                out[name] = p.read_text(encoding="utf-8", errors="replace")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="coff_audit.py")
    ap.add_argument("objects", nargs="+")
    ap.add_argument("--sources", help="the checkout the objects were compiled from (enables the DEAD_NOOP check)")
    ap.add_argument("--names", help="library names file (link-names/library-names.txt)")
    ap.add_argument("--baseline", help="the retail image whose exports are the retail data roots")
    ap.add_argument("--projection", help="a complete retained reference-base projection")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    objects = [(Path(p).name, Path(p).read_bytes(), None) for p in a.objects]
    sources = source_texts(a.sources, [name for name, _, _ in objects]) if a.sources else {}
    names = []
    if a.names:
        names = [l.strip() for l in Path(a.names).read_text().splitlines() if l.strip() and not l.startswith("#")]
    roots = pe_exports(Path(a.baseline).read_bytes()) if a.baseline else []
    res = audit(objects, sources, names, roots, read_projection(a.projection))
    text = json.dumps(res, indent=1, sort_keys=True) + "\n"
    if a.out:
        Path(a.out).write_text(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
