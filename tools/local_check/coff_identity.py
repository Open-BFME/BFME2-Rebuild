#!/usr/bin/env python3
"""Whole-object COFF identity between two compiled objects (local cleanup oracle).

A base object and a head object are identical when, after the normalization below, every
non-debug section and every remaining symbol-table row agrees:

1. Sections: every section except `.debug$*` (a denylist, so `.text*`, `.data*`, `.rdata*`,
   `.bss*`, `.xdata$x`, `.sxdata`, `.CRT$*`, `.drectve` and custom segments all count).
   `IMAGE_SCN_LNK_NRELOC_OVFL` relocation counts are honoured.
2. Anonymous-namespace tags `?A0x<8 hex>` get canonical numbers in raw symbol-table
   first-appearance order; the same mapping rewrites symbol names and the decorated names held
   in `.data*` bytes (`??_R0` type descriptors). Compiler-local labels (`$L123`, `$T45`, other
   `^\\$[A-Z]+\\d+$` names and nameless temporaries) of class 3 or 6, and class 3 local-static
   guards `?$S<n>@...`, are compared by position, `(canonical section, value, type, class)`,
   never by their counter.
3. Sections are ordered by `(name, SizeOfRawData, Characteristics, COMDAT selection, normalized
   bytes SHA-256, COMDAT symbol, defined symbol names, external relocation targets)`, then refined
   to a fixed point over relocation edges (outgoing and incoming) so equal-byte private sections
   tie-break on what they reference. A tie that survives refinement fails closed.
   Each section compares name, size, characteristics, COMDAT selection, canonical associative
   target, CheckSum (left out for `.sxdata`, non-COMDAT sections and sections whose bytes held a
   normalized `?A0x` tag), normalized bytes and sorted canonical relocations. `.CRT$*` sections and
   COMDAT sections also keep their raw emission order. `.sxdata` entries are decoded through the
   symbol table.
4. Symbols: `.file` records and debug-section symbols are skipped; every other row of class 2, 3,
   6 or 105 is compared (absolute, undefined, common and weak externals included). Any other
   storage class, or an auxiliary record this module does not model, fails closed.

Python standard library only. Usage:

  coff_identity.py BASE.obj HEAD.obj [--json FILE]
  coff_identity.py --dirs BASE_OBJ_DIR HEAD_OBJ_DIR TU [TU ...] [--json FILE]

Exit status: 0 identical, 1 not identical or refused, 2 unreadable input.
"""

import argparse
import hashlib
import json
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

IMAGE_SCN_LNK_COMDAT = 0x00001000
IMAGE_SCN_LNK_NRELOC_OVFL = 0x01000000
IMAGE_SCN_CNT_UNINITIALIZED_DATA = 0x00000080

CLS_EXTERNAL = 2
CLS_STATIC = 3
CLS_LABEL = 6
CLS_FILE = 103
CLS_WEAK_EXTERNAL = 105
SUPPORTED_CLASSES = frozenset({CLS_EXTERNAL, CLS_STATIC, CLS_LABEL, CLS_WEAK_EXTERNAL})
SKIPPED_CLASSES = frozenset({CLS_FILE})

ANON = re.compile(rb"\?A0x[0-9a-f]{8}")
ANON_TEXT = re.compile(r"\?A0x[0-9a-f]{8}")
COUNTER_LABEL = re.compile(r"^\$[A-Z]+\d+$")
STATIC_GUARD = re.compile(r"^\?\$S\d+@")
COUNTER_NAME = re.compile(r"^\$([A-Z]+)\d+$")
GUARD_NAME = re.compile(r"^\?\$S\d+@")
SELECT_ASSOCIATIVE = 5
MAX_REFINEMENT_ROUNDS = 64


class CoffError(ValueError):
    """The object is not a COFF object this module can model; callers treat it as not identical."""


@dataclass
class Section:
    index: int  # 1-based raw section number
    name: str
    size: int
    characteristics: int
    raw: bytes
    relocations: list  # (virtual_address, symbol_index, type)
    selection: int = 0
    associated: int = 0
    checksum: int = 0
    aux_relocations: int = 0
    comdat_symbol: str = ""
    comdat_index: int = None

    @property
    def debug(self):
        return self.name.startswith(".debug$")


@dataclass
class Symbol:
    index: int
    name: str
    value: int
    section: int
    type: int
    cls: int
    aux: bytes
    aux_count: int


@dataclass
class Coff:
    machine: int
    characteristics: int
    sections: list
    symbols: dict  # raw index -> Symbol (aux records are not keys)
    order: list = field(default_factory=list)  # raw symbol indices in table order


def _cstr(raw):
    return raw.split(b"\0", 1)[0].decode("latin-1")


def parse(data):
    """Parse a 32-bit COFF object file. Raises CoffError on anything this module cannot model."""
    if len(data) < 20:
        raise CoffError("object is shorter than a COFF header")
    machine, nsec, _stamp, symptr, nsym, optsize, chars = struct.unpack_from("<HHIIIHH", data, 0)
    if machine == 0 and nsec == 0xFFFF:
        raise CoffError("anonymous or big-object COFF is not supported")
    if optsize:
        raise CoffError("an object file with an optional header is not supported")
    strtab_at = symptr + 18 * nsym
    if nsym and not symptr:
        raise CoffError("symbol table pointer is zero with non-zero symbol count")
    if symptr and strtab_at + 4 > len(data):
        raise CoffError("symbol table runs past the end of the object")
    strtab = b""
    if symptr:
        (strsize,) = struct.unpack_from("<I", data, strtab_at)
        strtab = data[strtab_at:strtab_at + max(strsize, 4)]

    def long_name(offset):
        if offset < 4 or offset >= len(strtab):
            raise CoffError(f"string table offset {offset} is out of range")
        return _cstr(strtab[offset:])

    sections = []
    for i in range(nsec):
        at = 20 + 40 * i
        if at + 40 > len(data):
            raise CoffError("section table runs past the end of the object")
        raw_name = data[at:at + 8]
        (vsize, vaddr, rawsize, rawptr, relptr, lnptr, nrel, nln, schars) = struct.unpack_from("<IIIIIIHHI", data, at + 8)
        name = _cstr(raw_name)
        if name.startswith("/"):
            try:
                name = long_name(int(name[1:]))
            except ValueError as exc:
                raise CoffError(f"bad long section name {name!r}") from exc
        uninitialized = bool(schars & IMAGE_SCN_CNT_UNINITIALIZED_DATA) and rawptr == 0
        raw = b"" if uninitialized else data[rawptr:rawptr + rawsize]
        if not uninitialized and len(raw) != rawsize:
            raise CoffError(f"section {name} raw data runs past the end of the object")
        relocs = []
        count, first = nrel, 0
        if schars & IMAGE_SCN_LNK_NRELOC_OVFL and nrel == 0xFFFF:
            if relptr + 10 > len(data):
                raise CoffError(f"section {name} overflow relocation count is unreadable")
            (count,) = struct.unpack_from("<I", data, relptr)
            if count < 1:
                raise CoffError(f"section {name} overflow relocation count {count} is invalid")
            first = 1
        for r in range(first, count):
            rat = relptr + 10 * r
            if rat + 10 > len(data):
                raise CoffError(f"section {name} relocations run past the end of the object")
            relocs.append(struct.unpack_from("<IIH", data, rat))
        sections.append(Section(i + 1, name, rawsize, schars, raw, relocs))

    symbols, order = {}, []
    i = 0
    while i < nsym:
        at = symptr + 18 * i
        raw_name = data[at:at + 8]
        value, secnum, stype, scls, naux = struct.unpack_from("<IhHBB", data, at + 8)
        if raw_name[:4] == b"\0\0\0\0":
            (offset,) = struct.unpack_from("<I", raw_name, 4)
            name = long_name(offset)
        else:
            name = _cstr(raw_name)
        if i + 1 + naux > nsym:
            raise CoffError(f"symbol {i} auxiliary records run past the symbol table")
        aux = data[at + 18:at + 18 + 18 * naux]
        symbols[i] = Symbol(i, name, value, secnum, stype, scls, aux, naux)
        order.append(i)
        i += 1 + naux

    for sym in symbols.values():
        if sym.cls == CLS_STATIC and sym.aux_count >= 1 and sym.value == 0 and 0 < sym.section <= nsec \
                and sections[sym.section - 1].name == sym.name:
            length, nrel, _nln, checksum, number, selection = struct.unpack_from("<IHHIHB", sym.aux, 0)
            sec = sections[sym.section - 1]
            if length != sec.size:
                raise CoffError(f"section symbol {sym.name} length {length} differs from its section size {sec.size}")
            sec.aux_relocations, sec.checksum, sec.associated, sec.selection = nrel, checksum, number, selection
    for idx in order:
        sym = symbols[idx]
        if sym.section > 0 and sym.section <= nsec:
            sec = sections[sym.section - 1]
            if (sec.characteristics & IMAGE_SCN_LNK_COMDAT and sec.comdat_index is None
                    and not is_section_symbol(sym, sections)):
                sec.comdat_symbol, sec.comdat_index = sym.name, idx
    return Coff(machine, chars, sections, symbols, order)


def is_section_symbol(sym, sections):
    return (sym.cls == CLS_STATIC and sym.aux_count >= 1 and sym.value == 0
            and 0 < sym.section <= len(sections) and sections[sym.section - 1].name == sym.name)


class Canonical:
    """The normalized form of one object, plus enough detail to explain a difference."""

    def __init__(self, coff):
        self.coff = coff
        self.problems = []
        self.anon = {}
        self.defined = {}
        for sym in coff.symbols.values():
            if sym.section > 0 and sym.cls not in SKIPPED_CLASSES:
                self.defined.setdefault(sym.section, []).append(sym)
        self._assign_anonymous_ids()
        self.anon_sections = set()
        self.raw = {}
        for sec in coff.sections:
            if sec.debug:
                continue
            self.raw[sec.index] = self._normalize_bytes(sec)
        self.ordinal = {}
        self._rank_sections()
        self.sections = [self._section_form(sec) for sec in self._ordered_sections()]
        self.symbols = sorted(self._symbol_rows(), key=_sort_key)
        self.ordered = self._ordered_sequences()

    # -- anonymous namespaces ------------------------------------------------------------
    def _assign_anonymous_ids(self):
        for idx in self.coff.order:
            for tag in ANON_TEXT.findall(self.coff.symbols[idx].name):
                if tag not in self.anon:
                    self.anon[tag] = "?A0x%08x" % len(self.anon)

    def name(self, text):
        return ANON_TEXT.sub(lambda m: self._anon_tag(m.group(0)), text)

    def _anon_tag(self, tag):
        if tag not in self.anon:
            self.problems.append(f"anonymous-namespace tag {tag} appears outside the symbol table")
            self.anon[tag] = "?A0x%08x" % len(self.anon)
        return self.anon[tag]

    def _normalize_bytes(self, sec):
        if sec.name.startswith(".data") and ANON.search(sec.raw):
            self.anon_sections.add(sec.index)
            return ANON.sub(lambda m: self._anon_tag(m.group(0).decode("ascii")).encode("ascii"), sec.raw)
        return sec.raw

    # -- symbol identities ----------------------------------------------------------------
    def positional(self, sym):
        """Counter-named labels, local-static guards and nameless temporaries compare by position only."""
        if sym.cls not in (CLS_STATIC, CLS_LABEL) or is_section_symbol(sym, self.coff.sections):
            return False
        if sym.name == "" or COUNTER_LABEL.match(sym.name):
            return True
        return sym.cls == CLS_STATIC and bool(STATIC_GUARD.match(sym.name))

    def normalized_name(self, sym):
        text = self.name(sym.name)
        if self.positional(sym):
            text = COUNTER_NAME.sub(lambda m: "$" + m.group(1) + "#", text)
            return GUARD_NAME.sub("?$S#@", text)
        return text

    def section_ref(self, number, color=None):
        if number == -1:
            return "ABS"
        if number == 0:
            return "UNDEF"
        if number == -2:
            return "DEBUG"
        if number < -2 or number > len(self.coff.sections):
            self.problems.append(f"symbol refers to section {number}, which does not exist")
            return "BAD%d" % number
        if self.coff.sections[number - 1].debug:
            return "DEBUG"
        table = self.ordinal if color is None else color
        return table.get(number, -1)

    def target(self, symbol_index, color=None):
        sym = self.coff.symbols.get(symbol_index)
        if sym is None:
            self.problems.append(f"relocation refers to symbol index {symbol_index}, which is not a symbol record")
            return ("BAD", symbol_index)
        if sym.cls in (CLS_EXTERNAL, CLS_WEAK_EXTERNAL):
            return ("E", self.name(sym.name))
        if sym.cls in (CLS_STATIC, CLS_LABEL):
            if sym.section > 0:
                return ("S", self.section_ref(sym.section, color), sym.value, sym.type)
            return ("A", self.normalized_name(sym), self.section_ref(sym.section), sym.value, sym.type)
        self.problems.append(f"relocation targets unsupported symbol class {sym.cls} ({sym.name})")
        return ("U", sym.cls, sym.name)

    # -- section ranking -------------------------------------------------------------------
    def _base_key(self, sec):
        defined = sorted(self.normalized_name(s) for s in self.defined.get(sec.index, ()))
        externals = sorted({self.target(r[1])[1] for r in sec.relocations
                            if self.coff.symbols.get(r[1]) is not None
                            and self.coff.symbols[r[1]].cls in (CLS_EXTERNAL, CLS_WEAK_EXTERNAL)})
        comdat = self.normalized_name(self._comdat_sym(sec)) if sec.comdat_index is not None else ""
        return (sec.name, sec.size, sec.characteristics, sec.selection,
                hashlib.sha256(self._content(sec)).hexdigest(), comdat,
                tuple(defined), tuple(externals))

    def _comdat_sym(self, sec):
        return None if sec.comdat_index is None else self.coff.symbols[sec.comdat_index]

    def _content(self, sec):
        if sec.name == ".sxdata":
            return json.dumps(self._sxdata(sec, None)).encode("utf-8")
        return self.raw[sec.index]

    def _sxdata(self, sec, color):
        raw = sec.raw
        if len(raw) % 4:
            self.problems.append(".sxdata is not a whole number of 4-byte entries")
        out = []
        for (index,) in struct.iter_unpack("<I", raw[:len(raw) - len(raw) % 4]):
            sym = self.coff.symbols.get(index)
            if sym is None:
                self.problems.append(f".sxdata names symbol index {index}, which is not a symbol record")
                out.append(["BAD", index])
            elif self.positional(sym):
                out.append(list(map(str, self.target(index, color))))
            else:
                out.append([self.name(sym.name), sym.cls])
        return out

    def _rank_sections(self):
        live = [s for s in self.coff.sections if not s.debug]
        keys = {s.index: self._base_key(s) for s in live}
        color = _ranks(keys)
        incoming = {s.index: [] for s in live}
        for s in live:
            for va, sym_index, rtype in s.relocations:
                sym = self.coff.symbols.get(sym_index)
                if sym is not None and sym.cls in (CLS_STATIC, CLS_LABEL) and sym.section in incoming:
                    incoming[sym.section].append((s.index, va, rtype, sym.value))
        for _ in range(MAX_REFINEMENT_ROUNDS):
            refined = {}
            for s in live:
                out = sorted(repr((va, rtype, self.target(sym_index, color))) for va, sym_index, rtype in s.relocations)
                inc = sorted(repr((color[src], va, rtype, value)) for src, va, rtype, value in incoming[s.index])
                assoc = color.get(s.associated, -1) if s.selection == SELECT_ASSOCIATIVE else -1
                refined[s.index] = (color[s.index], assoc, tuple(out), tuple(inc))
            new_color = _ranks(refined)
            if len(set(new_color.values())) == len(set(color.values())):
                color = new_color
                break
            color = new_color
        groups = {}
        for index, c in color.items():
            groups.setdefault(c, []).append(index)
        ties = [sorted(v) for v in groups.values() if len(v) > 1]
        for tie in ties:
            names = ", ".join(f"#{i} {self.coff.sections[i - 1].name}" for i in tie)
            self.problems.append(f"residual section symmetry after refinement ({names}); refusing to pick an order")
        self.ordinal = color

    def _ordered_sections(self):
        live = [s for s in self.coff.sections if not s.debug]
        return sorted(live, key=lambda s: (self.ordinal[s.index], s.index))

    def _section_form(self, sec):
        relocs = sorted(((va, rtype, self.target(sym_index)) for va, sym_index, rtype in sec.relocations), key=repr)
        checksum = None
        if sec.name != ".sxdata" and sec.selection != 0 and sec.index not in self.anon_sections:
            checksum = sec.checksum
        assoc = self.ordinal.get(sec.associated, -1) if sec.selection == SELECT_ASSOCIATIVE else None
        content = self._sxdata(sec, None) if sec.name == ".sxdata" else self.raw[sec.index]
        return {
            "ordinal": self.ordinal[sec.index],
            "name": sec.name,
            "size": sec.size,
            "characteristics": sec.characteristics,
            "selection": sec.selection,
            "associative": assoc,
            "checksum": checksum,
            "aux_relocations": sec.aux_relocations if sec.characteristics & IMAGE_SCN_LNK_NRELOC_OVFL == 0 else None,
            "content": content,
            "relocations": relocs,
            "comdat_symbol": self.normalized_name(self._comdat_sym(sec)) if sec.comdat_index is not None else "",
        }

    # -- symbol rows -------------------------------------------------------------------------
    def _symbol_rows(self):
        sections = self.coff.sections
        for idx in self.coff.order:
            sym = self.coff.symbols[idx]
            if sym.cls in SKIPPED_CLASSES:
                if sym.cls == CLS_FILE and sym.section != -2:
                    self.problems.append(f".file symbol with section {sym.section}")
                continue
            if sym.cls not in SUPPORTED_CLASSES:
                self.problems.append(f"unsupported symbol class {sym.cls} for {sym.name!r}")
                continue
            if 0 < sym.section <= len(sections) and sections[sym.section - 1].debug:
                continue
            section = self.section_ref(sym.section)
            if is_section_symbol(sym, sections):
                # The section form carries everything a section symbol says (its aux record included).
                if sym.type != 0:
                    self.problems.append(f"section symbol {sym.name!r} has type {sym.type}")
                continue
            if sym.cls == CLS_WEAK_EXTERNAL:
                if sym.aux_count != 1:
                    self.problems.append(f"weak external {sym.name!r} has {sym.aux_count} auxiliary records")
                    continue
                tag, search = struct.unpack_from("<II", sym.aux, 0)
                tag_sym = self.coff.symbols.get(tag)
                tag_id = self.target(tag) if tag_sym is not None else ("BAD", tag)
                yield ("weak", self.name(sym.name), section, sym.value, sym.type, sym.cls, repr(tag_id), search)
                continue
            if sym.aux_count:
                self.problems.append(f"symbol {sym.name!r} (class {sym.cls}) carries {sym.aux_count} "
                                     "auxiliary records this module does not model")
                continue
            if self.positional(sym):
                yield ("local", "", section, sym.value, sym.type, sym.cls)
            elif sym.section == 0 and sym.value > 0:
                yield ("common", self.name(sym.name), section, sym.value, sym.type, sym.cls)
            else:
                yield ("symbol", self.name(sym.name), section, sym.value, sym.type, sym.cls)

    def _ordered_sequences(self):
        crt = [(s.name, self.ordinal[s.index]) for s in self.coff.sections
               if not s.debug and s.name.startswith(".CRT$")]
        comdat = [self.ordinal[s.index] for s in self.coff.sections
                  if not s.debug and s.characteristics & IMAGE_SCN_LNK_COMDAT]
        # The linker concatenates same-named non-COMDAT sections in object order, so that order counts too.
        grouped = {}
        for s in self.coff.sections:
            if not s.debug and not s.characteristics & IMAGE_SCN_LNK_COMDAT:
                grouped.setdefault(s.name, []).append(self.ordinal[s.index])
        same_name = sorted((name, ordinals) for name, ordinals in grouped.items() if len(ordinals) > 1)
        return {"crt": crt, "comdat": comdat, "same_name": same_name}


def _sort_key(row):
    return tuple(repr(x) for x in row)


def _ranks(keys):
    order = sorted(set(map(repr, keys.values())))
    position = {k: i for i, k in enumerate(order)}
    return {index: position[repr(key)] for index, key in keys.items()}


@dataclass
class Comparison:
    identical: bool
    sections: tuple  # (identical, total)
    symbols: tuple  # (identical, total)
    reasons: list

    def as_dict(self):
        return {"identical": self.identical, "sections": list(self.sections), "symbols": list(self.symbols),
                "reasons": self.reasons}


def _multiset_overlap(a, b):
    pool = {}
    for row in a:
        pool[row] = pool.get(row, 0) + 1
    hit = 0
    for row in b:
        if pool.get(row, 0):
            pool[row] -= 1
            hit += 1
    return hit


def _describe_section(form):
    return f"{form['name']} (canonical #{form['ordinal']}{', ' + form['comdat_symbol'] if form['comdat_symbol'] else ''})"


def compare_canonical(base, head):
    reasons = []
    for side, canon in (("base", base), ("head", head)):
        for problem in canon.problems:
            reasons.append(f"{side}: {problem}")
    if (base.coff.machine, base.coff.characteristics) != (head.coff.machine, head.coff.characteristics):
        reasons.append("COFF header machine or characteristics differ")
    total_sections = max(len(base.sections), len(head.sections))
    same_sections = 0
    for b, h in zip(base.sections, head.sections):
        if b == h:
            same_sections += 1
            continue
        fields = [k for k in b if b[k] != h.get(k)]
        detail = ", ".join(fields)
        if "content" in fields and isinstance(b["content"], bytes) and isinstance(h["content"], bytes):
            at = next((i for i, (x, y) in enumerate(zip(b["content"], h["content"])) if x != y),
                      min(len(b["content"]), len(h["content"])))
            detail += f" (first byte difference at +0x{at:X})"
        reasons.append(f"section {_describe_section(b)} vs {_describe_section(h)} differs in {detail}")
    if len(base.sections) != len(head.sections):
        reasons.append(f"section count differs: {len(base.sections)} vs {len(head.sections)}")
    same_symbols = _multiset_overlap(base.symbols, head.symbols)
    total_symbols = max(len(base.symbols), len(head.symbols))
    if same_symbols != total_symbols or len(base.symbols) != len(head.symbols):
        only_base = _difference(base.symbols, head.symbols)
        only_head = _difference(head.symbols, base.symbols)
        for row in only_base[:5]:
            reasons.append(f"symbol only in base: {row}")
        for row in only_head[:5]:
            reasons.append(f"symbol only in head: {row}")
    if base.ordered["crt"] != head.ordered["crt"]:
        reasons.append("ordered .CRT$ initializer sequence differs")
    if base.ordered["comdat"] != head.ordered["comdat"]:
        reasons.append("COMDAT emission order differs")
    if base.ordered["same_name"] != head.ordered["same_name"]:
        reasons.append("order of same-named non-COMDAT sections differs")
    identical = not reasons and same_sections == total_sections and same_symbols == total_symbols
    return Comparison(identical, (same_sections, total_sections), (same_symbols, total_symbols), reasons)


def _difference(a, b):
    pool = {}
    for row in b:
        pool[row] = pool.get(row, 0) + 1
    out = []
    for row in a:
        if pool.get(row, 0):
            pool[row] -= 1
        else:
            out.append(row)
    return out


def canonical(data):
    return Canonical(parse(data))


def compare_bytes(base_data, head_data):
    try:
        base, head = canonical(base_data), canonical(head_data)
    except CoffError as exc:
        return Comparison(False, (0, 0), (0, 0), [f"unreadable object: {exc}"])
    return compare_canonical(base, head)


def compare_files(base_path, head_path):
    return compare_bytes(Path(base_path).read_bytes(), Path(head_path).read_bytes())


def object_name(tu):
    """The judge's exported object name for translation unit TU."""
    return tu.replace("/", "_") + ".obj"


def compare_units(base_dir, head_dir, tus):
    """Compare each unit's objects under BASE_DIR and HEAD_DIR (judge `obj` directories).

    Returns a report dict. An empty unit set is refused, never counted as a pass: 0/0 proves nothing.
    """
    tus = sorted(set(tus))
    report = {"units": {}, "identical": 0, "total": len(tus), "refused": None}
    if not tus:
        report["refused"] = "no translation units to compare (0/0 is not a measured identity pass)"
        report["status"] = "refused"
        return report
    for tu in tus:
        b, h = Path(base_dir) / object_name(tu), Path(head_dir) / object_name(tu)
        missing = [side for side, p in (("base", b), ("head", h)) if not p.is_file()]
        if missing:
            result = Comparison(False, (0, 0), (0, 0), [f"no compiled object on {' and '.join(missing)}"])
        else:
            result = compare_files(b, h)
        report["units"][tu] = result.as_dict()
        report["identical"] += result.identical
    report["status"] = "identical" if report["identical"] == report["total"] else "drift"
    return report


def format_report(report):
    lines = []
    if report.get("refused"):
        return [f"COFF identity REFUSED: {report['refused']}"]
    for tu, unit in sorted(report["units"].items()):
        state = "IDENTICAL" if unit["identical"] else "DRIFT"
        lines.append(f"  {state:<9} {tu} (sections {unit['sections'][0]}/{unit['sections'][1]}, "
                     f"symbols {unit['symbols'][0]}/{unit['symbols'][1]})")
        for reason in unit["reasons"][:8]:
            lines.append(f"      {reason}")
    lines.append(f"COFF identity: {report['identical']}/{report['total']} units identical")
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--dirs", nargs=2, metavar=("BASE_DIR", "HEAD_DIR"))
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.dirs:
            report = compare_units(args.dirs[0], args.dirs[1], args.paths)
        else:
            if len(args.paths) != 2:
                parser.error("give BASE.obj HEAD.obj, or --dirs BASE_DIR HEAD_DIR TU...")
            result = compare_files(*args.paths)
            report = {"units": {args.paths[1]: result.as_dict()}, "identical": int(result.identical),
                      "total": 1, "refused": None, "status": "identical" if result.identical else "drift"}
    except OSError as exc:
        print(f"coff_identity: {exc}", file=sys.stderr)
        return 2
    print("\n".join(format_report(report)))
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, default=repr) + "\n", encoding="utf-8")
    return 0 if report["status"] == "identical" else 1


if __name__ == "__main__":
    sys.exit(main())
