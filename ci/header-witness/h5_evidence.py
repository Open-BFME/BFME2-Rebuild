"""H5 evidence for one changed header: the layout record and the typed-use reads that the layout join consumes.

The compiler is passed in, so this runs unchanged on the protected worker and in tests:

  probe_compile(side, header_bytes, probe_source) -> object bytes
      compile a probe TU with the given bytes standing in for the header on that side ("base" or "head").
  tu_compile(header_bytes, paths) -> {path: object bytes}
      compile the head side's own TUs (their real flags) with the given bytes standing in for the header.
  tu_run(header_bytes, path, unit_bytes) -> {"status": "compiled"|"error", "object": bytes|None, "summary": dict}
      compile one head TU with the given header and unit bytes and return its complete diagnostic summary
      ({total_error_count, all_error_lines_captured, unclassified_count, error_lines}); needed for retype atoms.
  probe_contexts(side, header_bytes, probe_source) -> [object bytes]
      the same probe in every other distinct compile context that includes the header (optional).
  decl_compile(side, header_bytes, probe_source) -> object bytes
      the probe in a declaration-only host (the unit's preprocessor lines only), for the Step 1 round trip
      (optional; probe_compile is used when absent).

Rows are the native comparison's rows for TUs that include the header: {"rva", "path", "symbol", "head_object",
"before", "after"}; head_objects maps a TU path to its authenticated head object. `proven` rows are already-proven
MATCH rows (with their authenticated head objects); they can witness a monotonic retype refinement only. Nothing
here reads a token or runs project code.
"""
import hashlib
import re

import h5_layout as layout
import h5_witness as witness
from h5_witness import Held

MAX_CLASSES = 4
MAX_MEMBER_ATOMS = 4
MAX_RETYPE_ATOMS = 16

FLIPS = frozenset({(1, 2), (2, 1), (2, 7), (2, 10), (10, 2), (1, 10), (10, 1)})
REFINEMENTS = frozenset({(9, 3), (11, 5), (1, 3), (2, 3), (1, 7), (1, 4), (2, 4), (1, 6), (2, 6), (3, 3)})
FLOAT_REFINEMENTS = frozenset({(1, 4), (2, 4), (1, 6), (2, 6)})
LAYOUT_DIRECTIVE = re.compile(r"^\s*#\s*(?:define|undef|pragma\s+pack|include|if|ifdef|ifndef|elif|else|endif)\b")


def disposition(before_kind, after_kind):
    """flip, refine or degrade, mutually exclusive in that order of precedence (anything unlisted degrades)."""
    pair = (before_kind, after_kind)
    if pair in FLIPS:
        return "flip"
    if pair in REFINEMENTS:
        return "refine"
    return "degrade"


def changed_classes(before, after):
    """Qualified names of classes whose definition text differs. Enclosing namespaces and classes qualify the name
    (`NS::Outer::Inner`; an anonymous namespace is transparent) so layout probes never emit an unqualified or
    wrong name; a class defined on only one side, or more than once, is returned too (it holds)."""
    def classes(text):
        if text is None:
            return {}
        masked = witness._mask(text.decode("ascii", "replace"))
        found = {}
        for name, records in witness.class_scopes(masked).items():
            if len(records) != 1:
                found[name] = None
                continue
            item = records[0]
            found[name] = " ".join(masked[item["head"]:item["close"] + 1].split())
        return found
    old, new = classes(before), classes(after)
    return sorted(name for name in old.keys() | new.keys() if old.get(name) != new.get(name))


def outside_class_edits(before, after):
    """Statements outside every class body that can change the layout every includer sees: preprocessor
    definitions, pack pragmas, includes and conditionals, and typedef/using declarations. Returns the differing
    normalized statements (empty when only comments, spacing, functions or class bodies changed)."""
    def view(data):
        if data is None:
            return set()
        text = data.decode("ascii", "replace")
        out = {line for line in witness._directives(text) if LAYOUT_DIRECTIVE.match(line)}
        masked = witness._mask(text)
        spans = [(item["head"], item["close"]) for records in witness.class_scopes(masked).values()
                 for item in records if item["close"] is not None]
        keep = list(masked)
        for start, end in spans:
            for k in range(start, end + 1):
                keep[k] = " "
        outside = "".join(keep)
        for match in re.finditer(r"\benum\b(?:\s+[A-Za-z_]\w*)?\s*\{[^{}]*\}", outside):
            out.add(" ".join(match.group(0).split()))
        for statement in re.split(r"[;{}]", outside):
            statement = " ".join(statement.split())
            if re.match(r"(?:typedef|using|(?:static\s+)?const\b|const\s+static\b)", statement):
                out.add(statement)
        return out
    return sorted(view(before) ^ view(after))


def _measure(side, text, header, name, probe_compile, probe_contexts, abstract_classes):
    """Measure one class on one side; retry once in the abstract-safe form, and compare every other context."""
    def once(abstract_safe):
        friended, source, inv = layout.probe(text, header, name, abstract_safe=abstract_safe)
        obj = probe_compile(side, friended, source)
        measured = layout.measure(obj, header, name, inv, abstract_safe=abstract_safe)
        if probe_contexts is not None:
            for other in probe_contexts(side, friended, source):
                if layout.measure(other, header, name, inv, abstract_safe=abstract_safe) != measured:
                    raise Held(f"{name} measures differently in another compile context that includes {header}.")
        return measured, inv
    if name in abstract_classes:
        return once(True)
    try:
        return once(False)
    except Held as first_err:
        # VC7.1 throws C2259 on __alignof(AbstractClass); retry once with abstract_safe=True.
        if "not recorded" in str(first_err) or "No translation unit" in str(first_err) \
                or "another compile context" in str(first_err):
            raise
        measured = once(True)
        abstract_classes.add(name)
        return measured


def evidence(header, before, after, rows, head_objects, probe_compile, tu_compile, *, tu_run=None, proven=(),
             table=None, sources=None, probe_contexts=None, decl_compile=None):
    """{"layout": {"complete", "compatible_shape", "safe_off", "atoms"}, "access": {"reads": [...]}, "held": [...]}."""
    held, atoms, reads = [], [], []
    table = table or {}
    abstract_classes = set()
    names = changed_classes(before, after)
    if len(names) > MAX_CLASSES:
        return {"layout": {"complete": False, "compatible_shape": False, "safe_off": False, "atoms": []},
                "access": {"reads": []},
                "held": [f"{header}: {len(names)} classes changed; this check measures at most {MAX_CLASSES}."]}
    edits = outside_class_edits(before, after) if before is not None and after is not None else []
    if edits:
        held.append(f"{header}: an edit outside a class ({edits[0][:60]}) can change every includer's layout; "
                    "held for a downstream remeasure.")
    measured_sides = {}
    safe = True
    for name in names:
        if before is None or after is None:
            held.append(f"{header}: {name} is new or removed; the declaration rules decide it.")
            safe = False
            continue
        try:
            measured, inventories = {}, {}
            for side, text in (("base", before), ("head", after)):
                measured[side], inventories[side] = _measure(side, text, header, name, probe_compile,
                                                             probe_contexts, abstract_classes)
            findings = layout.safe_off(header, name, measured["base"], measured["head"], table)
            if findings:
                held.extend(findings)
                safe = False
            verified_overrides = False
            if (inventories["base"]["virtuals"] != inventories["head"]["virtuals"]
                    and inventories["base"]["bases"] == inventories["head"]["bases"]
                    and (measured["base"]["size"], measured["base"]["align"]) ==
                        (measured["head"]["size"], measured["head"]["align"])):
                added_v = layout.added_virtual_overrides(inventories["base"], inventories["head"])
                parsed_v = [layout.parse_virtual_override(s) for s in (added_v or ())]
                if added_v and all(parsed_v):
                    try:
                        v_measured = {}
                        for side, text in (("base", before), ("head", after)):
                            v_hdr, v_src = layout.vslot_probe(text, header, name, parsed_v)
                            v_obj = probe_compile(side, v_hdr, v_src)
                            v_measured[side] = layout.measure_vslots(v_obj, header, name, len(parsed_v))
                        verified_overrides = layout.verify_vslots(v_measured["base"], v_measured["head"])
                    except Held as v_err:
                        if "No translation unit" in str(v_err):
                            raise
                        verified_overrides = False
            record = layout.atoms(header, name, inventories["base"], measured["base"], inventories["head"],
                                  measured["head"], verified_overrides=verified_overrides)
            measured_sides[name] = measured
        except Held as reason:
            held.append(str(reason))
            safe = False
            continue
        atoms.extend(record["atoms"])
    members = [atom for atom in atoms if atom["kind"] == "member"]
    if len(members) > MAX_MEMBER_ATOMS:
        held.append(f"{header}: {len(members)} members moved; this check witnesses at most {MAX_MEMBER_ATOMS}.")
        members = []
    retypes = [atom for atom in atoms if atom["kind"] == "retype"]
    if len(retypes) > MAX_RETYPE_ATOMS:
        held.append(f"{header}: {len(retypes)} members changed type; this check witnesses at most "
                    f"{MAX_RETYPE_ATOMS}.")
        retypes = []
    credited = [row for row in rows if witness.newly_credited(row)]
    paths = sorted({row["path"] for row in credited})
    for atom in members:
        if not credited:
            break
        try:
            use_abs = atom["qualified_class"] in abstract_classes
            control, moved = witness.plan(after, atom["qualified_class"], "member", atom["identity"], header,
                                          abstract_safe=use_abs)
            control_objs, moved_objs = tu_compile(control, paths), tu_compile(moved, paths)
            if not use_abs and (not control_objs or not moved_objs):
                control, moved = witness.plan(after, atom["qualified_class"], "member", atom["identity"], header,
                                              abstract_safe=True)
                control_objs, moved_objs = tu_compile(control, paths), tu_compile(moved, paths)
        except Held as reason:
            held.append(str(reason))
            continue
        for row in credited:
            try:
                reads.append(witness.evaluate(atom, row, head_objects[row["path"]], control_objs[row["path"]],
                                              moved_objs[row["path"]], row["symbol"]))
                break                                   # one witness per atom is enough
            except (Held, KeyError):
                continue
    for atom in retypes:
        try:
            reads.append(retype_read(atom, header, before, after, credited, list(proven), head_objects,
                                     sources or {}, decl_compile or probe_compile, tu_compile, tu_run,
                                     abstract_classes))
        except Held as reason:
            held.append(f"{atom['qualified_class']}::{atom['identity']}: {reason}")
    complete = not held
    return {"layout": {"complete": complete, "compatible_shape": complete and not atoms,
                       "safe_off": safe, "atoms": atoms},
            "access": {"reads": reads}, "held": held}


# --- retype atoms --------------------------------------------------------------------------------------------------

def _declaration(after, qualified_class, identity):
    """(start, end) of the one plain declaration statement of identity in the class."""
    text = after.decode("ascii")
    masked = witness._mask(text)
    _, open_, close, _ = witness.resolve_class(masked, qualified_class)
    hits = [(start, end) for start, end, _ in witness._statements(masked, open_, close)
            if witness._declared_name(masked[start:end]) == identity]
    if len(hits) != 1:
        raise Held(f"Expected one plain declaration of {identity}. Found {len(hits)}.")
    return text, hits[0]


def reverted_header(after, qualified_class, identity, base_tid, header, *, tags):
    """Step 1: the head header with the member's declarator synthesized back from the base type identity,
    `typedef <base type> __bfme_rt_<tag>; __bfme_rt_<tag> m;`, in place (line numbers kept). Held for a type with no
    C++ spelling (an anonymous namespace, an unnamed tag)."""
    node = witness.decode_type(base_tid)
    alias = "__bfme_rt_" + witness.tag(header, qualified_class, identity)
    text, (start, end) = _declaration(after, qualified_class, identity)
    original = text[start:end]
    replacement = f" typedef {witness.spell(node, alias, tags=tags)}; {alias} {identity};" + "\n" * original.count("\n")
    return (text[:start] + replacement + text[end:]).encode("ascii")


def round_trip(atom, header, after, probe_compile, abstract_classes):
    """Step 1: a declaration-only control compile of the reverted header must succeed, keep the member's offset and
    width, and give back the base type identity byte for byte (a shadowed name gives another identity: held)."""
    before_member, after_member = atom["before"], atom["after"]
    reasons = []
    for tags in (True, False):
        try:
            reverted = reverted_header(after, atom["qualified_class"], atom["identity"], before_member["tid"],
                                       header, tags=tags)
            measured, _ = _measure("head", reverted, header, atom["qualified_class"], probe_compile, None,
                                   set(abstract_classes))
            got = measured["members"].get(atom["identity"])
            if got is None or (got["offset"], got["width"]) != (after_member["offset"], after_member["width"]):
                raise Held("the reverted member does not keep its offset and width")
            if got["tid"] != before_member["tid"]:
                raise Held(f"the reverted declarator names {got['tid']}, not the base {before_member['tid']}")
            return reverted
        except Held as reason:
            reasons.append(str(reason))
            if "no C++ spelling" in str(reason) or "unnamed" in str(reason) or "anonymous" in str(reason):
                break
    raise Held("the base type does not round-trip through a typedef declarator (" + "; ".join(reasons)[:160] + ")")


def complete_errors(summary, path, span):
    """Branch A diagnostics: complete, classified, at least one error, every one inside the witness function."""
    if not isinstance(summary, dict) or summary.get("version") != 1:
        raise Held("the compiler did not return a complete diagnostic summary (an older worker?)")
    lines = summary.get("error_lines")
    total = summary.get("total_error_count")
    if (summary.get("all_error_lines_captured") is not True or not isinstance(lines, list) or type(total) is not int
            or total != len(lines) or total < 1 or summary.get("unclassified_count") != 0):
        raise Held("the reverted compile's error lines are not completely captured and classified")
    entries = []
    for item in lines:
        if not isinstance(item, (list, tuple)) or len(item) != 4 or type(item[1]) is not int:
            raise Held("a reverted compile error has no exact location")
        if item[0] != path or not span[0] <= item[1] <= span[1]:
            raise Held(f"a reverted compile error at {item[0]}({item[1]}) lies outside the witness function")
        entries.append(tuple(item))
    return entries


def retype_read(atom, header, before, after, credited, proven, head_objects, sources, probe_compile, tu_compile,
                tu_run, abstract_classes):
    """One access record for a retype atom, or Held. The disposition decides which witnesses and steps apply:
    a flip needs a newly credited witness whose bytes change when the type is reverted; a refinement needs a newly
    credited or already-proven witness passing Steps 1-3; anything else holds."""
    old, new = atom["before"], atom["after"]
    kinds = (old.get("kind"), new.get("kind"))
    kind = disposition(*kinds)
    if kind == "degrade" or (kinds[0] == kinds[1] and kinds != (3, 3)):
        raise Held(f"the type change {kinds[0]}->{kinds[1]} is a degradation or an unhandled swap")
    if tu_run is None:
        raise Held("no diagnostic compiler is available for the reverted compile")
    if kinds == (1, 7) and not new["tid"].startswith("W4"):
        raise Held("the head type is not an exact enum")
    witnesses = [(row, "new") for row in credited] + ([(row, "proven") for row in proven] if kind == "refine" else [])
    if not witnesses:
        raise Held("no newly credited" + (" or already-proven" if kind == "refine" else "") + " witness")
    reverted = round_trip(atom, header, after, probe_compile, abstract_classes)
    offset, width = new["offset"], new["width"]
    reasons = []
    for row, credit in witnesses:
        try:
            head_obj = head_objects[row["path"]]
            if hashlib.sha256(head_obj).hexdigest() != row.get("head_object"):
                raise Held("the head object is not the authenticated object of the witness row")
            if credit == "proven" and not proven_row(row):
                raise Held("the row is not an already-proven MATCH")
            unit = sources[row["path"]]
            symbol = row["symbol"]
            head_code, head_relocs = witness.function(head_obj, symbol)
            result = tu_run(reverted, row["path"], unit)
            witness_record = {"symbol": symbol, "steps": ["1", "2", "3"] if kind == "refine" else ["1", "2"],
                              "reverted_status": result.get("status")}
            if kind == "flip" or kinds in FLOAT_REFINEMENTS:
                if result.get("status") != "compiled" or not result.get("object"):
                    raise Held("the reverted compile does not compile cleanly")
                if witness.function(result["object"], symbol) == (head_code, head_relocs):
                    raise Held("the witness compiles the same with the base type")
                witness_record["counterfactual_changed"] = True
                if kind == "flip":
                    witness_record.update(form="reverted-bytes", branch="flip")
                else:
                    control, moved = witness.plan(after, atom["qualified_class"], "member", atom["identity"], header,
                                                  abstract_safe=atom["qualified_class"] in abstract_classes)
                    control_obj = tu_compile(control, [row["path"]])[row["path"]]
                    moved_obj = tu_compile(moved, [row["path"]])[row["path"]]
                    first, second = witness.function(control_obj, symbol), witness.function(moved_obj, symbol)
                    if first != (head_code, head_relocs):
                        raise Held("the witness depends on the class size")
                    if first[1] != second[1]:
                        raise Held("the witness changes relocations when the member moves")
                    sites = witness.float_sites(first[0], second[0], symbol, atom["qualified_class"], offset, width,
                                                array_anchor=kinds[1] == 6)
                    witness_record.update(form="W1-swapped-slot-2", branch="B", sites=sites,
                                          control_sha256=hashlib.sha256(control_obj).hexdigest(),
                                          moved_sha256=hashlib.sha256(moved_obj).hexdigest())
            else:
                if result.get("status") != "error":
                    raise Held("the reverted compile does not fail; no error line binds the use")
                span = witness.function_span(unit, symbol)
                entries = complete_errors(result.get("summary"), row["path"], span)
                lines = sorted({entry[1] for entry in entries})
                if len(lines) != 1:
                    raise Held("the reverted compile fails on more than one line")
                line = lines[0]
                probe = "__bfme_w_" + witness.tag(header, atom["qualified_class"], atom["identity"])
                control, _ = witness.plan(after, atom["qualified_class"], "member", atom["identity"], header,
                                          abstract_safe=atom["qualified_class"] in abstract_classes)
                moved_unit = witness.redirect_statement(unit, line, atom["identity"], probe)
                control_obj = tu_compile(control, [row["path"]])[row["path"]]
                moved = tu_run(control, row["path"], moved_unit)
                if moved.get("status") != "compiled" or not moved.get("object"):
                    raise Held("the statement-scoped redirect does not compile")
                first, second = witness.function(control_obj, symbol), witness.function(moved["object"], symbol)
                if first != (head_code, head_relocs):
                    raise Held("the witness depends on the class size")
                if first == second:
                    raise Held(f"the statement at line {line} compiles the same with the member moved (dead code)")
                if len(first[0]) != len(second[0]) or first[1] != second[1]:
                    raise Held("the witness changes shape when the statement's member moves")
                shifted = witness.shifted_sites(first[0], second[0], offset, offset + width,
                                                array_anchor=kinds[1] == 5)
                if not shifted:
                    raise Held("the statement's moved operand lies outside the member's bytes")
                sinks = []
                for entry in entries:
                    sink = witness.bind_sink(entry, symbol, head_relocs, new["tid"], kinds[1])
                    if kinds == (1, 7) and sink["kind"] == "this":
                        raise Held("an int to enum refinement binds only through a call or a return")
                    sinks.append((sink, witness.value_sink(head_code, head_relocs, symbol, atom["qualified_class"],
                                                           offset, width, sink, array_anchor=kinds[1] == 5,
                                                           allowed_loads=shifted)))
                witness_record.update(form="W1-swapped-slot-2", branch="A", line=line,
                                      codes=sorted({entry[2] for entry in entries}),
                                      sinks=[dict(sink, at=at) for sink, at in sinks],
                                      control_sha256=hashlib.sha256(control_obj).hexdigest(),
                                      moved_sha256=hashlib.sha256(moved["object"]).hexdigest(),
                                      counterfactual_changed=True)
            return {"header": atom["header"], "qualified_class": atom["qualified_class"], "kind": "retype",
                    "identity": atom["identity"], "receiver_type": atom["qualified_class"], "observed": new,
                    "operation": "access", "transition": list(kinds), "disposition": kind, "credit": credit,
                    "rva": row["rva"], "path": row["path"], "head_object": row["head_object"],
                    "witness": witness_record}
        except (Held, KeyError) as reason:
            reasons.append(str(reason))
            continue
    raise Held(reasons[0] if reasons else "no witness")


def proven_row(row):
    before, after = row.get("before") or {}, row.get("after") or {}
    return (before.get("credited") is True and after.get("credited") is True and after.get("proof") is True
            and after.get("status") == "MATCH")


def downstream(texts, classes):
    """Classes in other headers that derive from or embed by value one of the given classes (by bare name), as
    (path, qualified name). A pointer or reference member does not depend on the layout."""
    bare = {name.split("::")[-1] for name in classes}
    if not bare:
        return []
    pattern = re.compile(r"\b(" + "|".join(map(re.escape, sorted(bare))) + r")\b(?!\s*[*&])")
    out = []
    for path, data in sorted(texts.items()):
        masked = witness._mask(data.decode("ascii", "replace"))
        for name, records in witness.class_scopes(masked).items():
            for item in records:
                head = masked[item["head"]:item["open"]]
                body = masked[item["open"] + 1:item["close"]]
                based = ":" in head and pattern.search(head.split(":", 1)[1])
                embedded = any(pattern.search(statement) and witness._declared_name(statement)
                               for statement in (masked[s:e] for s, e, _ in
                                                 witness._statements(masked, item["open"], item["close"])))
                if (based or embedded) and name.split("::")[-1] not in bare and body:
                    out.append((path, name))
    return sorted(set(out))
