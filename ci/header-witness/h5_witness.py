"""H5 typed-use witness: prove that a newly matched function uses one changed class member.

Two extra compiles of the function's own translation unit are compared with its authenticated head object. The two
differ only in which name occupies one slot of the class:

  control  the member stays where it is, and a new member of the same type, `__bfme_w_<tag>`, is added at the end;
  moved    the member is renamed in place to `__bfme_w_<tag>` and re-declared under its own name at the end.

Both variants have the same layout: the same types in the same order, so the same offsets. Each also emits the class
size and alignment as constants, and those must agree. A witness needs all of:

  - the row is newly credited (MATCH with proof), and the head object is its authenticated object;
  - the function in the control compile equals the head object's function (so the appended storage changed nothing
    in it: code that depends on the class size is held);
  - the function differs between control and moved, with the same length and relocations;
  - every differing byte sits in one operand whose control value lies inside the member's offset span from the
    layout atom, and whose moved value is larger by one shift shared by every site.

Anything else holds, by name; it never fails the rule.

Virtual slots work the same way with a declared-only virtual method `__bfme_w_<tag>()` instead of a data member.
Classes are named through their enclosing namespaces and classes (`NS::Outer::Inner`; an anonymous namespace is
transparent). Size and base changes, bit-fields, several declarators in one statement, members made by macros,
non-public nested classes, templates and unions are held: this witness cannot speak for them.

For a retyped member (h5_evidence.py), this module also supplies the exact reading that counterfactual needs: the VC7.1
decorated-name reader (type identities, their C++ declarator spelling, and the full member encoding
[AEIMQU][ABCD][AEGI] with its calling convention, receiver and parameter slots), an IA-32 decoder, the receiver
binding of a witness function, the Branch B float-access proof (float_sites), the value-bound sink proof
(bind_sink, value_sink), the witness function's source span and the statement-scoped redirect.

The module only transforms protected header bytes and reads compiler objects. It never runs project code. The
compiler runs on the protected worker; this module plans the two header variants and judges the two objects.
"""
import collections
import hashlib
import re
import struct

KINDS = ("member", "slot")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
NOT_DATA = re.compile(r"^\s*(?:static|typedef|friend|using|template|virtual|inline|operator)\b")
ELABORATED_FORWARD = re.compile(r"^\s*(?:class|struct|union|enum)\s+(?:[A-Za-z_]\w*\s*::\s*)*[A-Za-z_]\w*\s*\Z")


class Held(Exception):
    """The witness cannot decide this atom. Its text names what is missing."""


def tag(header, qualified_class, identity):
    return hashlib.sha256(f"{header}\0{qualified_class}\0{identity}".encode()).hexdigest()[:12]


# --- header text ------------------------------------------------------------------------------------------------

def _directive_end(text, start):
    """End index of a `#` directive starting at START, honoring VC7.1 phase-2 splices and phase-3 comments."""
    j, n = start, len(text)
    while j < n and text[j] != "\n":
        if text[j] == "\\" and j + 1 < n and text[j + 1] == "\n":
            j += 2
            continue
        if text[j] == "\\" and j + 2 < n and text[j + 1:j + 3] == "\r\n":
            j += 3
            continue
        if text.startswith("/*", j):
            end = text.find("*/", j + 2)
            j = n if end < 0 else end + 2
            continue
        if text.startswith("//", j):
            end = text.find("\n", j)
            j = n if end < 0 else end
            continue
        if text[j] in "\"'":
            q = text[j]
            j += 1
            while j < n and text[j] != q and text[j] != "\n":
                j += 2 if text[j] == "\\" and j + 1 < n else 1
            if j < n and text[j] == q:
                j += 1
            continue
        j += 1
    return j


def _mask(text):
    """Blank comments, string and character literals and preprocessor lines (same length, newlines kept), so that
    braces and semicolons inside them never count."""
    out, i, n = list(text), 0, len(text)
    line_start = True
    while i < n:
        c = text[i]
        if line_start and c in " \t\r":
            i += 1
            continue
        if line_start and c == "#":
            j = _directive_end(text, i)
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i, line_start = j, False
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            for k in range(i, j):
                out[k] = " "
            i, line_start = j, False
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            for k in range(i, min(j + 1, n)):
                if out[k] != "\n":
                    out[k] = " "
            i, line_start = j + 1, False
        else:
            line_start = c == "\n"
            i += 1
    return "".join(out)


def _directives(text):
    """Normalized phase-3 preprocessor directive lines (comments stripped, splices joined; /* */ before `#` kept)."""
    directives, i, n = [], 0, len(text)
    line_start = True
    while i < n:
        c = text[i]
        if line_start and c in " \t\r":
            i += 1
            continue
        if line_start and c == "#":
            j = _directive_end(text, i)
            raw = re.sub(r"\\\r?\n", "", text[i:j])
            buf, p, m = [], 0, len(raw)
            while p < m:
                if raw.startswith("/*", p):
                    end = raw.find("*/", p + 2)
                    buf.append(" ")
                    p = m if end < 0 else end + 2
                elif raw.startswith("//", p):
                    end = raw.find("\n", p)
                    p = m if end < 0 else end
                elif raw[p] in "\"'":
                    q = raw[p]
                    end = p + 1
                    while end < m and raw[end] != q and raw[end] != "\n":
                        end += 2 if raw[end] == "\\" and end + 1 < m else 1
                    end = min(end + 1, m)
                    buf.append(raw[p:end])
                    p = end
                else:
                    buf.append(raw[p])
                    p += 1
            directives.append(" ".join("".join(buf).split()))
            i, line_start = j, False
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i, line_start = (n if j < 0 else j), False
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i, line_start = j + 1, False
        else:
            line_start = c == "\n"
            i += 1
    return directives


def _statements(masked, open_, close):
    """Top-level statements of a class body as (start, end_exclusive, access_label_in_force)."""
    out, depth, start, i = [], 0, open_ + 1, open_ + 1
    access = None
    while i < close:
        c = masked[i]
        if c in "{(":
            depth += 1
        elif c in "})":
            depth -= 1
            if depth == 0 and c == "}":
                # an inline body ends the statement unless a ';' follows directly
                j = i + 1
                while j < close and masked[j] in " \t\r\n":
                    j += 1
                if j >= close or masked[j] != ";":
                    out.append((start, i + 1, access))
                    start = i + 1
        elif depth == 0 and c == ";":
            out.append((start, i + 1, access))
            start = i + 1
        elif depth == 0 and c == ":" and masked[i + 1:i + 2] != ":" and masked[i - 1:i] != ":":
            label = masked[start:i].strip()
            if label in ("public", "private", "protected"):
                access = label
                start = i + 1
        i += 1
    return out


FUNCTION_POINTER = re.compile(r"[^(){},=;:]*(?:::[^(){},=;:]*)*\(\s*(?:__cdecl|__stdcall|__fastcall)?\s*"
                              r"(?:[A-Za-z_]\w*\s*::\s*)*\*\s*(?:const\s+)?([A-Za-z_]\w*)\s*\)\s*"
                              r"\([^(){};=]*\)\s*(?:const\s*)?(?:volatile\s*)?\Z")


def _declared_name(statement):
    """The single declarator name of a plain data member statement (including elaborated `struct`/`class`/`union`/`enum`
    member declarations and one function or member function pointer, `R (CC *name)(args)` or `R (Class::*name)(args) const`),
    else None."""
    body = statement.strip().rstrip(";").strip()
    if not body or NOT_DATA.match(body) or ELABORATED_FORWARD.fullmatch(body):
        return None
    if "(" in body:
        found = FUNCTION_POINTER.fullmatch(body)
        return found.group(1) if found and "," not in body.split("(", 1)[0] else None
    if "," in body or "{" in body or "=" in body:
        return None
    if re.search(r"(?<!:):(?!:)", body):            # bit-field
        return None
    body = re.sub(r"(\s*\[[^\]]*\])+\s*$", "", body)  # array extents
    match = re.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*$", body)
    return match.group(1) if match else None


def _method_name(statement):
    body = statement.strip()
    match = re.match(r"\s*virtual\b[^(]*?\b([A-Za-z_~][A-Za-z0-9_]*)\s*\(", body)
    return match.group(1) if match else None


# --- scopes: namespaces and classes ----------------------------------------------------------------------------

QUALIFIED_CLASS = re.compile(r"[A-Za-z_]\w*(?:::[A-Za-z_]\w*)*\Z")
_DECLSPEC = r"(?:_?_declspec\s*\((?:[^()]|\([^()]*\))*\)\s*)*"
_CLASS_HEAD = re.compile(r"(class|struct|union)\s+" + _DECLSPEC + r"([A-Za-z_]\w*(?:\s*::\s*[A-Za-z_]\w*)*)\s*"
                         r"(?::(?!:)[^{]*)?\Z")
_UNNAMED_AGGREGATE = re.compile(r"(?:typedef\s+)?(class|struct|union)\s*" + _DECLSPEC + r"\Z")
_NAMESPACE_HEAD = re.compile(r"namespace(?:\s+([A-Za-z_]\w*))?\s*\Z")
_LINKAGE_HEAD = re.compile(r"extern\s*\Z")
_LEAD = re.compile(r"(?:(?:public|private|protected)\s*:\s*|typedef\s+(?=(?:class|struct|union)\b))*")


def scopes(masked):
    """Every brace-delimited scope of a masked text: {"kind", "name", "keyword", "head", "open", "close",
    "parent", "template"}. kind is namespace, class (named class, struct or union), aggregate (an unnamed class
    body), linkage (extern "C" { }), or block (anything else: function bodies, initializers, enum bodies)."""
    out, stack = [], []
    last = -1
    for i, c in enumerate(masked):
        if c == "{":
            prefix = masked[last + 1:i]
            head = " ".join(prefix.split())
            head = _LEAD.sub("", head, count=1)
            template = False
            if head.startswith("template"):
                depth, j = 0, len("template")
                while j < len(head):
                    if head[j] == "<":
                        depth += 1
                    elif head[j] == ">":
                        depth -= 1
                        if depth == 0:
                            j += 1
                            break
                    j += 1
                head, template = head[j:].strip(), True
            parent = stack[-1] if stack else None
            parent_kind = out[parent]["kind"] if parent is not None else "namespace"
            kind, name, keyword = "block", None, None
            if parent_kind in ("namespace", "linkage", "class", "aggregate"):
                found = _CLASS_HEAD.fullmatch(head)
                if found:
                    kind, keyword, name = "class", found.group(1), re.sub(r"\s+", "", found.group(2))
                elif _UNNAMED_AGGREGATE.fullmatch(head):
                    kind, keyword = "aggregate", _UNNAMED_AGGREGATE.fullmatch(head).group(1)
                elif parent_kind in ("namespace", "linkage") and _NAMESPACE_HEAD.fullmatch(head):
                    kind, name = "namespace", _NAMESPACE_HEAD.fullmatch(head).group(1)
                elif parent_kind in ("namespace", "linkage") and _LINKAGE_HEAD.fullmatch(head):
                    kind = "linkage"
            out.append({"kind": kind, "name": name, "keyword": keyword, "head": last + 1, "open": i,
                        "close": None, "parent": parent, "template": template})
            stack.append(len(out) - 1)
            last = i
        elif c == "}":
            if stack:
                out[stack.pop()]["close"] = i
            last = i
        elif c == ";":
            last = i
    return out


def qualified_name(found, index):
    """The C++ name of a class scope: enclosing named namespaces and classes joined with ::. An anonymous
    namespace is transparent (its classes are named without it inside the translation unit); anything inside a
    block or an unnamed aggregate has no name usable at file scope (None)."""
    parts, at = [], index
    while at is not None:
        item = found[at]
        if item["kind"] == "class":
            parts.append(item["name"])
        elif item["kind"] == "namespace":
            if item["name"]:
                parts.append(item["name"])
        elif item["kind"] != "linkage":
            return None
        at = item["parent"]
    return "::".join(reversed(parts))


def class_scopes(masked):
    """{qualified name: [class scope records]} for every class definition with a usable name."""
    found = scopes(masked)
    out = {}
    for index, item in enumerate(found):
        if item["kind"] != "class" or item["close"] is None:
            continue
        name = qualified_name(found, index)
        if name is None:
            continue
        chain, at = [], item["parent"]
        while at is not None:
            if found[at]["kind"] == "class":
                chain.append(found[at])
            elif found[at]["kind"] in ("aggregate", "block"):
                chain = None
                break
            at = found[at]["parent"]
        out.setdefault(name, []).append(dict(item, qualified=name,
                                             chain=None if chain is None else list(reversed(chain))))
    return out


def resolve_class(masked, qualified):
    """The one definition of a (possibly namespace- or class-qualified) class: (keyword, open, close, chain),
    chain listing the enclosing class scopes from the outermost. Held for templates, unions, duplicates."""
    item = class_record(masked, qualified)
    return item["keyword"], item["open"], item["close"], item["chain"]


def class_record(masked, qualified):
    """The scope record of resolve_class (with its head position)."""
    if "<" in qualified or not QUALIFIED_CLASS.fullmatch(qualified):
        raise Held(f"{qualified} is a template; this check reads plain classes only.")
    found = class_scopes(masked).get(qualified, [])
    if len(found) != 1:
        raise Held(f"Expected one definition of {qualified} in the header. Found {len(found)}.")
    item = found[0]
    if item["template"] or item["chain"] is None or any(outer["template"] for outer in item["chain"]):
        raise Held(f"{qualified} is a template or a local class; this check reads plain classes only.")
    if item["keyword"] == "union" or any(outer["keyword"] == "union" for outer in item["chain"]):
        raise Held(f"{qualified} is or sits in a union; this check reads plain classes only.")
    return item


def nested_access(masked, chain, open_):
    """The access in force for each class of the chain (outermost first) at the definition of the next one."""
    out = []
    targets = [outer["open"] for outer in chain[1:]] + [open_]
    for outer, target in zip(chain, targets):
        access = None
        for start, end, label in _statements(masked, outer["open"], outer["close"]):
            if start <= target < end:
                access = label
                break
        out.append(access or ("public" if outer["keyword"] in ("struct", "union") else "private"))
    return out


def plan(header_bytes, qualified_class, kind, identity, header="", *, abstract_safe=False):
    """Return (control_bytes, moved_bytes) for one layout atom, or raise Held."""
    if kind not in KINDS:
        raise Held(f"A {kind} change needs a witness form this check does not have.")
    if "<" in qualified_class or not QUALIFIED_CLASS.fullmatch(qualified_class):
        raise Held(f"{qualified_class} is a template; this witness reads plain classes only.")
    if not IDENT.fullmatch(identity):
        raise Held(f"{identity} is not a plain member name.")
    try:
        text = header_bytes.decode("ascii")
    except UnicodeDecodeError:
        raise Held("The header is not plain ASCII.") from None
    masked = _mask(text)
    keyword, open_, close, chain = resolve_class(masked, qualified_class)
    if chain and any(access != "public" for access in nested_access(masked, chain, open_)):
        raise Held(f"{qualified_class} is a non-public nested class; its witness constants cannot name it.")
    hits = []
    for start, end, access in _statements(masked, open_, close):
        statement = masked[start:end]
        name = _declared_name(statement) if kind == "member" else _method_name(statement)
        if name == identity:
            hits.append((start, end, access or ("public" if keyword == "struct" else "private")))
        elif kind == "member" and re.search(r"\b" + re.escape(identity) + r"\b", statement):
            if _declared_name(statement) is None and not statement.strip().startswith(("virtual", "static")) \
                    and "(" not in statement:
                raise Held(f"{qualified_class}::{identity} is declared in a form this check does not read.")
    if len(hits) != 1:
        raise Held(f"Expected one plain declaration of {qualified_class}::{identity}. Found {len(hits)}.")
    start, end, access = hits[0]
    original = text[start:end]
    word = re.compile(r"\b" + re.escape(identity) + r"\b")
    if len(word.findall(masked[start:end])) != 1:
        raise Held(f"{qualified_class}::{identity} appears more than once in its declaration.")
    probe = "__bfme_w_" + tag(header, qualified_class, identity)
    if probe in text:
        raise Held("The probe name already occurs in the header.")
    if kind == "member":
        statement = original.strip()
        renamed = word.sub(probe, statement, count=1)
        tail_control, tail_moved = renamed, statement
    else:
        statement = original.strip()
        if not statement.endswith(";") or "{" in statement or "=" in statement:
            raise Held(f"{qualified_class}::{identity} must be a declared-only virtual method.")
        renamed = f"virtual void {probe}();"
        tail_control, tail_moved = renamed, statement
    after_class = masked.find(";", close)
    if after_class < 0 or masked[close + 1:after_class].strip():
        raise Held(f"{qualified_class} is declared together with a variable; this check does not read that form.")
    # The constants go after the outermost enclosing class, at namespace scope.
    outer_after = after_class
    if chain:
        outer_after = masked.find(";", chain[0]["close"])
        if outer_after < 0 or masked[chain[0]["close"] + 1:outer_after].strip():
            raise Held(f"{qualified_class} sits in a class declared together with a variable.")
    if abstract_safe:
        constants = (
            f'\n#pragma pack(push)\n#pragma pack()\n'
            f'struct {probe}_a : {qualified_class} {{ char _t; }};\n'
            f'#pragma pack(pop)\n'
            f'extern "C" const unsigned int {probe}_size = sizeof({qualified_class});\n'
            f'extern "C" const unsigned int {probe}_align = (unsigned int)(sizeof({probe}_a) - sizeof({qualified_class}));\n'
            f'extern "C" const unsigned int {probe}_tail = (unsigned int)(&(({probe}_a *)0)->_t);\n'
        )
    else:
        constants = (f'\nextern "C" const unsigned int {probe}_size = sizeof({qualified_class});'
                     f'\nextern "C" const unsigned int {probe}_align = __alignof({qualified_class});\n')

    def build(slot_text, tail):
        return (text[:start] + " " + slot_text + text[end:close]
                + f"\n{access}:\n    {tail}\n" + text[close:outer_after + 1] + constants
                + text[outer_after + 1:]).encode("ascii")
    control = build(original.strip(), tail_control)
    moved = build(renamed, tail_moved)
    if control == moved:
        raise Held("The two variants are identical.")
    return control, moved


# --- COFF ---------------------------------------------------------------------------------------------------------

COMDAT = 0x00001000
RELOC_OVERFLOW = 0x01000000


def _coff(data):
    if len(data) < 20:
        raise Held("The compiler object is too short.")
    machine, sections, _, symtab, nsyms, optional, _ = struct.unpack_from("<HHIIIHH", data, 0)
    if machine != 0x14C or optional:
        raise Held("The compiler object is not an i386 COFF object.")
    strings_at = symtab + 18 * nsyms
    def name_of(raw):
        if raw[:4] == b"\0\0\0\0":
            offset = struct.unpack_from("<I", raw, 4)[0]
            end = data.index(b"\0", strings_at + offset)
            return data[strings_at + offset:end].decode("latin-1")
        return raw.rstrip(b"\0").decode("latin-1")
    table = []
    for index in range(sections):
        raw = data[20 + 40 * index:60 + 40 * index]
        size, rawptr, relptr, nrel, flags = (struct.unpack_from("<I", raw, 16)[0], struct.unpack_from("<I", raw, 20)[0],
                                             struct.unpack_from("<I", raw, 24)[0], struct.unpack_from("<H", raw, 32)[0],
                                             struct.unpack_from("<I", raw, 36)[0])
        label = raw[:8].rstrip(b"\0")
        if label[:1] == b"/" and label[1:].isdigit():
            at = strings_at + int(label[1:])
            label = data[at:data.index(b"\0", at)]
        table.append({"size": size, "raw": rawptr, "rel": relptr, "nrel": nrel, "flags": flags,
                      "name": label.decode("latin-1")})
    symbols, index = [], 0
    while index < nsyms:
        raw = data[symtab + 18 * index:symtab + 18 * index + 18]
        value, section, kind, klass, aux = struct.unpack_from("<IhHBB", raw, 8)
        symbols.append((index, name_of(raw[:8]), value, section, kind, klass))
        index += 1 + aux
    by_index = {item[0]: item[1] for item in symbols}
    return table, symbols, by_index


def function(data, symbol):
    """The bytes and relocations of one function, by its exact decorated name. Relocation targets are names, so
    they compare across the two objects."""
    table, symbols, names = _coff(data)
    found = [item for item in symbols if item[1] == symbol and item[3] > 0]
    if len(found) != 1:
        raise Held(f"Expected one definition of {symbol} in the object. Found {len(found)}.")
    _, _, value, number, _, _ = found[0]
    section = table[number - 1]
    if section["flags"] & COMDAT:
        start, end = 0, section["size"]
    else:
        later = sorted(item[2] for item in symbols if item[3] == number and item[2] > value)
        start, end = value, (later[0] if later else section["size"])
    body = data[section["raw"] + start:section["raw"] + end]
    relocs = []
    count, first = section["nrel"], 0
    if section["flags"] & RELOC_OVERFLOW:
        # More than 65535 relocations: the first entry's offset field holds the real count (it counts itself).
        count, first = struct.unpack_from("<I", data, section["rel"])[0], 1
    for k in range(first, count):
        offset, target, kind = struct.unpack_from("<IIH", data, section["rel"] + 10 * k)
        if start <= offset < end:
            name = names.get(target, f"#{target}")
            relocs.append((offset - start, kind, name))
    return body, tuple(relocs)


def constant(data, name):
    """The 4-byte value of an emitted extern "C" constant (COFF name with its leading underscore)."""
    table, symbols, _ = _coff(data)
    found = [item for item in symbols if item[1] == "_" + name and item[3] > 0]
    if len(found) != 1:
        raise Held(f"Expected the layout constant {name} in the object. Found {len(found)}.")
    _, _, value, number, _, _ = found[0]
    section = table[number - 1]
    if value + 4 > section["size"] or not section["raw"]:
        raise Held(f"The layout constant {name} has no initialized bytes.")
    return struct.unpack_from("<I", data, section["raw"] + value)[0]


def newly_credited(row):
    before, after = row.get("before") or {}, row.get("after") or {}
    return (before.get("credited") is False and after.get("credited") is True and after.get("proof") is True
            and after.get("status") == "MATCH")


def _shifts(control, moved, low, high):
    """The displacement shift that explains every differing byte, or None. Each run of differing bytes must sit
    inside one 1- or 4-byte little-endian operand whose control value lies in [low, high) (the member's own bytes)
    and whose moved value is that plus one shift shared by every site."""
    runs, k = [], 0
    while k < len(control):
        if control[k] != moved[k]:
            j = k
            while j < len(control) and control[j] != moved[k + (j - k)]:
                j += 1
            runs.append((k, j))
            k = j
        else:
            k += 1
    shift = None
    for s, e in runs:
        if e - s > 4:
            return None
        chosen = None
        for width, form in ((4, "<i"), (1, "<b")):
            for p in range(max(0, e - width), s + 1):
                if p + width > len(control):
                    continue
                vc = struct.unpack_from(form, control, p)[0]
                vm = struct.unpack_from(form, moved, p)[0]
                if low <= vc < high and vm > vc and (shift is None or vm - vc == shift):
                    chosen = vm - vc
                    break
            if chosen is not None:
                break
        if chosen is None:
            return None
        shift = chosen
    return shift, len(runs)


def evaluate(atom, row, head_obj, control_obj, moved_obj, symbol):
    """One access record for the layout join (layout_check), or Held.

    head_obj is the authenticated object of the credited row's own compile. control_obj and moved_obj are the same
    translation unit compiled with plan()'s two header variants, same compiler, profile and flags."""
    if not newly_credited(row):
        raise Held(f"The row at {row.get('rva')} is not newly credited by this change; it witnesses nothing.")
    if hashlib.sha256(head_obj).hexdigest() != row.get("head_object"):
        raise Held("The head object is not the authenticated object of the credited row.")
    probe = "__bfme_w_" + tag(atom["header"], atom["qualified_class"], atom["identity"])
    sizes = [(constant(obj, probe + "_size"), constant(obj, probe + "_align")) for obj in (control_obj, moved_obj)]
    if sizes[0] != sizes[1]:
        raise Held(f"The two variants do not have the same size and alignment: {sizes[0]} and {sizes[1]}.")
    for obj, (sz, al) in zip((control_obj, moved_obj), sizes):
        _, syms, _ = _coff(obj)
        if any(item[1] == "_" + probe + "_tail" and item[3] > 0 for item in syms):
            tail = constant(obj, probe + "_tail")
            if tail != sz or al == 0:
                raise Held(f"Abstract witness alignment probe for {atom['qualified_class']} saw tail={tail} != size={sz}.")
    head, first, second = (function(obj, symbol) for obj in (head_obj, control_obj, moved_obj))
    member = f"{atom['qualified_class']}::{atom['identity']}"
    if head != first:
        raise Held(f"{symbol} changes when storage is appended to {atom['qualified_class']} (it depends on the "
                   "class size); this check cannot isolate a use of " + member + ".")
    if first == second:
        raise Held(f"{symbol} compiles the same with {member} moved: no use of it was observed here.")
    if len(first[0]) != len(second[0]) or first[1] != second[1]:
        raise Held(f"{symbol} changes shape when {member} moves (operand size or relocations); held for review.")
    if any(name.startswith("_" + probe) or name.startswith(probe) for _, _, name in first[1]):
        raise Held("A probe name reached the function's relocations; the variants are not comparable.")
    after = atom.get("after") or {}
    offset, width = after.get("offset"), after.get("width")
    if type(offset) is not int or type(width) is not int or offset < 0 or width <= 0:
        raise Held(f"The layout atom for {member} has no offset and width to check the operands against.")
    found = _shifts(first[0], second[0], offset, offset + width)
    if found is None:
        raise Held(f"{symbol} differs where no operand addresses {member} at offset {offset}; held for review.")
    shift, sites = found
    return {
        "header": atom["header"], "qualified_class": atom["qualified_class"], "kind": atom["kind"],
        "identity": atom["identity"], "receiver_type": atom["qualified_class"], "observed": after,
        "operation": "access", "rva": row["rva"], "path": row["path"], "head_object": row["head_object"],
        "witness": {"form": "W1-swapped-slot-2", "symbol": symbol, "sites": sites, "offset_shift": shift,
                    "size": sizes[0][0], "align": sizes[0][1],
                    "control_sha256": hashlib.sha256(control_obj).hexdigest(),
                    "moved_sha256": hashlib.sha256(moved_obj).hexdigest()},
    }


def relocations(data):
    """Every relocation of the object: (section number, offset, kind, target symbol index, target name)."""
    table, _, names = _coff(data)
    out = []
    for number, section in enumerate(table, 1):
        count, first = section["nrel"], 0
        if section["flags"] & RELOC_OVERFLOW:
            count, first = struct.unpack_from("<I", data, section["rel"])[0], 1
        for k in range(first, count):
            offset, target, kind = struct.unpack_from("<IIH", data, section["rel"] + 10 * k)
            out.append((number, offset, kind, target, names.get(target, f"#{target}")))
    return out


# --- type identity ------------------------------------------------------------------------------------------------

ANONYMOUS = re.compile(r"\?A0x[0-9a-f]{8}")


def normal_tid(text):
    """A decorated type with each anonymous-namespace hash replaced (the hash differs per compile)."""
    return ANONYMOUS.sub("?A0x", text)


# --- MSVC decorated names (VC7.1, 32-bit) --------------------------------------------------------------------------

BASIC = {"C": "signed char", "D": "char", "E": "unsigned char", "F": "short", "G": "unsigned short", "H": "int",
         "I": "unsigned int", "J": "long", "K": "unsigned long", "M": "float", "N": "double", "O": "long double",
         "X": "void"}
EXTENDED = {"_J": "__int64", "_K": "unsigned __int64", "_N": "bool", "_W": "wchar_t"}
CV = {"A": "", "B": "const", "C": "volatile", "D": "const volatile"}
CV_CODE = {value: key for key, value in CV.items()}
MEMBER_CV = {"Q": "", "R": "const", "S": "volatile", "T": "const volatile"}
POINTER_CONST = {"P": "", "Q": "const", "R": "volatile", "S": "const volatile"}
CALLS = {"A": "__cdecl", "E": "__thiscall", "G": "__stdcall", "I": "__fastcall"}
TAGS = {"U": "struct", "V": "class", "T": "union"}
MEMBER_CODES = {"A": "private", "E": "private virtual", "I": "protected", "M": "protected virtual",
                "Q": "public", "U": "public virtual"}
STATIC_CODES = set("CKS")
SIZES = {"C": 1, "D": 1, "E": 1, "F": 2, "G": 2, "H": 4, "I": 4, "J": 4, "K": 4, "M": 4, "N": 8, "O": 8,
         "_J": 8, "_K": 8, "_N": 1, "_W": 2}


class _Decoded:
    """A recursive-descent reader of one decorated name or type. Parts with no C++ spelling raise Held."""

    def __init__(self, text):
        self.s, self.i = text, 0
        self.names, self.args = [], []

    def peek(self, n=1):
        return self.s[self.i:self.i + n]

    def take(self, n=1):
        part = self.s[self.i:self.i + n]
        if len(part) != n:
            raise Held(f"Truncated decorated name {self.s!r}.")
        self.i += n
        return part

    def number(self):
        c = self.take()
        if c == "?":
            return -self.number()
        if c.isdigit():
            return int(c) + 1
        value = 0
        while c != "@":
            if not "A" <= c <= "P":
                raise Held(f"Unreadable number in {self.s!r}.")
            value = value * 16 + ord(c) - ord("A")
            c = self.take()
        return value

    def identifier(self):
        end = self.s.find("@", self.i)
        if end <= self.i:
            raise Held(f"Unreadable identifier in {self.s!r}.")
        name = self.s[self.i:end]
        if not IDENT.fullmatch(name) or name.startswith("__unnamed"):
            raise Held(f"{self.s!r} names something without a plain C++ spelling.")
        self.i = end + 1
        return name

    def fragment(self):
        c = self.peek()
        if c.isdigit():
            self.take()
            if int(c) >= len(self.names):
                raise Held(f"Unreadable name back-reference in {self.s!r}.")
            return self.names[int(c)]
        if c == "?":
            if self.peek(2) == "?$":
                self.take(2)
                saved = (self.names, self.args)
                self.names, self.args = [], []
                base = self.identifier()
                self.names.append(base)
                arguments = []
                while self.peek() != "@":
                    arguments.append(self.template_argument())
                self.take()
                self.names, self.args = saved
                text = f"{base}<{','.join(arguments)}>"
                if len(self.names) < 10:
                    self.names.append(text)
                return text
            raise Held(f"{self.s!r} names an anonymous or special scope that has no C++ spelling.")
        if c in ("`", "<", ""):
            raise Held(f"{self.s!r} names an unnamed type.")
        name = self.identifier()
        if len(self.names) < 10:
            self.names.append(name)
        return name

    def scope(self):
        parts = [self.fragment()]
        while self.peek() != "@":
            parts.append(self.fragment())
        self.take()
        return "::".join(reversed(parts))

    def template_argument(self):
        if self.peek(2) == "$0":
            self.take(2)
            return str(self.number())
        return spell(self.type(), "")

    def type(self):
        c = self.peek()
        if c in BASIC:
            self.take()
            return ("basic", c)
        if c == "_":
            code = self.take(2)
            if code not in EXTENDED:
                raise Held(f"Unknown extended type {code} in {self.s!r}.")
            return ("basic", code)
        if c in TAGS:
            self.take()
            return ("named", TAGS[c], self.scope())
        if c == "W":
            self.take()
            if self.take() != "4":
                raise Held(f"Only int-sized enums are read; {self.s!r}.")
            return ("named", "enum", self.scope())
        if c in POINTER_CONST:
            self.take()
            return self.pointer(c)
        if c == "A":
            self.take()
            cv = self.take()
            if cv not in CV:
                raise Held(f"Unreadable reference in {self.s!r}.")
            return ("ref", CV[cv], self.type())
        if c == "Y":
            self.take()
            count = self.number()
            dims = tuple(self.number() for _ in range(count))
            return ("array", dims, self.type())
        if self.peek(3) == "$$B":
            self.take(3)
            return self.type()
        if self.peek(3) == "$$C":
            self.take(3)
            cv = self.take()
            if cv not in CV:
                raise Held(f"Unreadable qualified type in {self.s!r}.")
            inner = self.type()
            return ("cv", CV[cv], inner) if CV[cv] else inner
        if c == "?":
            self.take()
            cv = self.take()
            if cv not in CV:
                raise Held(f"Unreadable qualified return type in {self.s!r}.")
            inner = self.type()
            return ("cv", CV[cv], inner) if CV[cv] else inner
        if c.isdigit():
            self.take()
            if int(c) >= len(self.args):
                raise Held(f"Unreadable argument back-reference in {self.s!r}.")
            return self.args[int(c)]
        raise Held(f"Unknown type code {c!r} in {self.s!r}.")

    def pointer(self, lead):
        constness = POINTER_CONST[lead]
        c = self.take()
        if c in CV:
            return ("ptr", CV[c], self.type(), constness)
        if c == "6":
            return ("ptr", "", self.function(), constness)
        if c == "8":
            owner = self.scope()
            this_cv = self.take()
            if this_cv not in CV:
                raise Held(f"Unreadable member function pointer in {self.s!r}.")
            return ("pmf", owner, CV[this_cv], self.function(), constness)
        if c in MEMBER_CV:
            owner = self.scope()
            return ("pdm", owner, MEMBER_CV[c], self.type(), constness)
        raise Held(f"Unreadable pointer form {c!r} in {self.s!r}.")

    def function(self):
        call = self.take()
        if call not in CALLS:
            raise Held(f"Unknown calling convention {call!r} in {self.s!r}.")
        result = None
        if self.peek() == "@":
            self.take()
        else:
            result = self.type()
        params, varargs = self.parameters()
        if self.take() != "Z":
            raise Held(f"Unreadable exception specification in {self.s!r}.")
        return ("func", CALLS[call], result, tuple(params), varargs)

    def parameters(self):
        if self.peek() == "X":
            self.take()
            return [], False
        params = []
        while self.peek() not in ("@", "Z", ""):
            start = self.i
            node = self.type()
            if self.i - start > 1 and len(self.args) < 10:
                self.args.append(node)
            params.append(node)
        if self.peek() == "@":
            self.take()
            return params, False
        if self.peek() == "Z":
            self.take()
            return params, True
        raise Held(f"Unterminated parameter list in {self.s!r}.")


def decode_type(text):
    """The node of one complete decorated type (a TID), or Held."""
    reader = _Decoded(text)
    node = reader.type()
    if reader.i != len(text):
        raise Held(f"Trailing text after the decorated type {text!r}.")
    return node


def spell(node, inner, *, tags=True):
    """C++ spelling of a declarator: spell(node, "name") gives e.g. "int name[4]" or "void (*name)(int)".
    A __thiscall member function pointer is spelled without its calling convention (it cannot be written)."""
    kind = node[0]
    if kind == "basic":
        base = BASIC.get(node[1]) or EXTENDED[node[1]]
        return f"{base} {inner}".strip()
    if kind == "named":
        base = f"{node[1]} {node[2]}" if tags else node[2]
        return f"{base} {inner}".strip()
    if kind == "cv":
        target = node[2]
        if target[0] in ("basic", "named"):
            return f"{node[1]} {spell(target, inner, tags=tags)}".strip()
        if target[0] == "array":
            return spell(("array", target[1], ("cv", node[1], target[2])), inner, tags=tags)
        return spell(target, f"{node[1]} {inner}".strip(), tags=tags)
    if kind == "ptr":
        _, cv, target, constness = node
        declarator = ("*" + (f" {constness}" if constness else "") + (f" {inner}" if inner else "")).strip()
        if target[0] in ("array", "func"):
            declarator = f"({declarator})"
        if target[0] == "func":
            return spell(target, declarator, tags=tags)
        return spell(("cv", cv, target) if cv else target, declarator, tags=tags)
    if kind == "ref":
        _, cv, target = node
        declarator = ("&" + (f" {inner}" if inner else "")).strip()
        if target[0] in ("array", "func"):
            declarator = f"({declarator})"
        return spell(("cv", cv, target) if cv else target, declarator, tags=tags)
    if kind == "array":
        _, dims, element = node
        return spell(element, inner + "".join(f"[{d}]" for d in dims), tags=tags)
    if kind == "func":
        _, call, result, params, varargs = node
        listed = [spell(p, "", tags=tags) for p in params] + (["..."] if varargs else [])
        if call not in ("__cdecl", "__thiscall") and inner.startswith("("):
            inner = f"({call} {inner[1:]}"
        return spell(result, f"{inner}({', '.join(listed) or 'void'})", tags=tags)
    if kind == "pmf":
        _, owner, this_cv, function, constness = node
        _, call, result, params, varargs = function
        listed = [spell(p, "", tags=tags) for p in params] + (["..."] if varargs else [])
        call_text = "" if call == "__thiscall" else call + " "
        declarator = (f"{owner}::*" + (f" {constness}" if constness else "") + (f" {inner}" if inner else "")).strip()
        suffix = f" {this_cv}" if this_cv else ""
        return spell(result, f"({call_text}{declarator})({', '.join(listed) or 'void'}){suffix}", tags=tags)
    if kind == "pdm":
        _, owner, cv, target, constness = node
        declarator = (f"{owner}::*" + (f" {constness}" if constness else "") + (f" {inner}" if inner else "")).strip()
        return spell(("cv", cv, target) if cv else target, declarator, tags=tags)
    raise Held(f"No spelling for a {kind} type.")


def strip_pointee_cv(text):
    """A decorated pointer type with the qualifiers of its pointee and of the pointer removed (QBV -> PAV)."""
    if len(text) >= 2 and text[0] in POINTER_CONST and text[1] in CV:
        return "PA" + text[2:]
    return text


def encode(node):
    """Re-encode a type node in decorated form (for exact comparisons with type identities)."""
    kind = node[0]
    if kind == "cv":
        return encode(node[2])
    if kind == "basic":
        return node[1]
    if kind == "named":
        code = {"struct": "U", "class": "V", "union": "T", "enum": "W4"}[node[1]]
        return code + "".join(part + "@" for part in reversed(node[2].split("::"))) + "@"
    if kind == "ptr" and node[2][0] not in ("func", "array"):
        lead = {value: key for key, value in POINTER_CONST.items()}[node[3]]
        cv, inner = node[1], node[2]
        if inner[0] == "cv":
            cv = inner[1] if not cv else cv
            inner = inner[2]
        return lead + CV_CODE[cv] + encode(inner)
    raise Held(f"A {kind} type is not re-encoded.")


def _size(node):
    kind = node[0]
    if kind == "cv":
        return _size(node[2])
    if kind == "basic":
        return SIZES.get(node[1])
    if kind in ("ptr", "ref"):
        return 4
    if kind == "named" and node[1] == "enum":
        return 4
    return None


def _register_eligible(node):
    kind = node[0]
    if kind == "cv":
        return _register_eligible(node[2])
    if kind == "basic":
        return node[1] in ("C", "D", "E", "F", "G", "H", "I", "J", "K", "_N", "_W")
    return kind in ("ptr", "ref") or (kind == "named" and node[1] == "enum")


def _returns_class(result):
    if result is None:
        return False
    if result[0] == "cv":
        result = result[2]
    return result[0] == "named" and result[1] in ("struct", "class", "union")


def function_abi(symbol):
    """The calling contract of one decorated function, read from its full member encoding [AEIMQU][ABCD][AEGI] or
    free encoding Y[AEGI]: {"scope", "name", "member", "call", "this", "sret", "result", "params", "slots"}.
    this is "ECX", ("stack", 0) or None; slots gives each parameter's place, ("reg", "ECX"|"EDX") or
    ("stack", dword index). Held for static members, far or unknown encodings, varargs and the hidden-pointer
    returns this reader cannot bind (a class returned by value from a __fastcall function). A constructor (??0) is
    named Class::Class; a function template instance (??$name@args@) keeps its arguments in the name."""
    reader = _Decoded(symbol)
    if reader.take() != "?":
        raise Held(f"{symbol} is not a C++ decorated function.")
    constructor = False
    if reader.peek(2) == "?0":
        reader.take(2)
        constructor = True
    elif reader.peek() == "?" and reader.peek(2) != "?$":
        raise Held(f"{symbol} is a special member or operator; held for review.")
    name = None if constructor else reader.fragment()
    parts = []
    while reader.peek() != "@":
        parts.append(reader.fragment())
    reader.take()
    scope = "::".join(reversed(parts))
    if constructor:
        if not parts:
            raise Held(f"{symbol} is a constructor without a class.")
        name = re.sub(r"<.*>$", "", parts[0])
    code = reader.take()
    if code in STATIC_CODES:
        raise Held(f"{symbol} is a static member function; its receiver is not bound.")
    member = code in MEMBER_CODES
    if not member and code != "Y":
        raise Held(f"{symbol} has the unknown function encoding {code!r}.")
    this_cv = None
    if member:
        this_cv = reader.take()
        if this_cv not in CV:
            raise Held(f"{symbol} has the unknown this-qualifier {this_cv!r}.")
    _, call, result, params, varargs = reader.function()
    if reader.i != len(symbol):
        raise Held(f"Trailing text after the decorated function {symbol}.")
    if varargs:
        raise Held(f"{symbol} takes variable arguments; its slots are not bound.")
    sret = _returns_class(result)
    this, registers = None, []
    if member and call == "__thiscall":
        this = "ECX"
    elif member and call == "__fastcall":
        if sret:
            raise Held(f"{symbol} is a __fastcall member returning a class by value (hidden pointer in EDX).")
        this, registers = "ECX", ["EDX"]
    elif member:
        this = ("stack", 0)
    elif call == "__fastcall":
        if sret:
            raise Held(f"{symbol} is a free __fastcall function returning a class by value.")
        registers = ["ECX", "EDX"]
    slots = []
    stack = (1 if this == ("stack", 0) else 0) + (1 if sret else 0)
    for param in params:
        if registers and _register_eligible(param):
            slots.append(("reg", registers.pop(0)))
            continue
        size = _size(param)
        if stack is None or size is None:
            slots.append(("stack", None))
            stack = None
            continue
        slots.append(("stack", stack))
        stack += (size + 3) // 4
    return {"scope": scope, "name": name, "member": member, "call": call, "this": this, "this_cv": this_cv,
            "sret": sret, "result": result, "params": tuple(params), "slots": tuple(slots)}


def undecorated(symbol):
    """Scope::name of a decorated function, without parameters."""
    abi = function_abi(symbol)
    return f"{abi['scope']}::{abi['name']}" if abi["scope"] else abi["name"]


# --- x86 instructions --------------------------------------------------------------------------------------------

REGS = ("EAX", "ECX", "EDX", "EBX", "ESP", "EBP", "ESI", "EDI")
_PREFIXES = frozenset((0x26, 0x2E, 0x36, 0x3E, 0x64, 0x65, 0x66, 0x67, 0xF0, 0xF2, 0xF3))
_ALU = range(0x00, 0x40)
_ONE_MODRM = frozenset({x for x in _ALU if x & 7 < 4} | {0x62, 0x63, 0x69, 0x6B, 0xC0, 0xC1, 0xC4, 0xC5, 0xC6,
                                                        0xC7, 0xD0, 0xD1, 0xD2, 0xD3, 0xF6, 0xF7, 0xFE, 0xFF}
                       | set(range(0x80, 0x90)) | set(range(0xD8, 0xE0)))
_ONE_IMM8 = frozenset({x for x in _ALU if x & 7 == 4} | {0x6A, 0x6B, 0x80, 0x82, 0x83, 0xA8, 0xC0, 0xC1, 0xC6,
                                                        0xCD, 0xD4, 0xD5, 0xE4, 0xE5, 0xE6, 0xE7}
                      | set(range(0xB0, 0xB8)))
_ONE_IMMZ = frozenset({x for x in _ALU if x & 7 == 5} | {0x68, 0x69, 0x81, 0xA9, 0xC7} | set(range(0xB8, 0xC0)))
_ONE_REL8 = frozenset({0xEB} | set(range(0x70, 0x80)) | set(range(0xE0, 0xE4)))
_ONE_PLAIN = frozenset((set(range(0x40, 0x62)) | set(range(0x90, 0xA0)) | set(range(0xA4, 0xA8))
                        | set(range(0xAA, 0xB0)) | {0x06, 0x07, 0x0E, 0x16, 0x17, 0x1E, 0x1F, 0x27, 0x2F, 0x37,
                                                     0x3F, 0x6C, 0x6D, 0x6E, 0x6F, 0xC3, 0xC9, 0xCB, 0xCC,
                                                     0xCE, 0xCF, 0xD6, 0xD7, 0xEC, 0xED, 0xEE, 0xEF, 0xF4,
                                                     0xF5, 0xF8, 0xF9, 0xFA, 0xFB, 0xFC, 0xFD}) - {0x9A})
_ONE_OTHER = {0xA0: 4, 0xA1: 4, 0xA2: 4, 0xA3: 4, 0xC2: 2, 0xCA: 2, 0xC8: 3, 0x9A: 6, 0xEA: 6, 0xE8: 4, 0xE9: 4}
_TWO_PLAIN = frozenset({0x05, 0x06, 0x07, 0x08, 0x09, 0x0B, 0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x77, 0xA0, 0xA1,
                        0xA2, 0xA8, 0xA9, 0xAA} | set(range(0xC8, 0xD0)))
_TWO_IMM8 = frozenset({0x70, 0x71, 0x72, 0x73, 0xA4, 0xAC, 0xBA, 0xC2, 0xC4, 0xC5, 0xC6})


class Instruction:
    """One decoded instruction: opcode bytes, ModRM fields, the effective address and any immediate."""
    __slots__ = ("at", "size", "prefixes", "opcode", "mod", "reg", "rm", "base", "index", "scale", "disp",
                 "disp_at", "disp_size", "imm", "imm_at", "imm_size", "target")

    def __init__(self, at):
        self.at, self.size, self.prefixes, self.opcode = at, 0, (), ()
        self.mod = self.reg = self.rm = self.base = self.index = None
        self.scale, self.disp, self.disp_at, self.disp_size = 1, 0, None, 0
        self.imm, self.imm_at, self.imm_size, self.target = None, None, 0, None

    @property
    def memory(self):
        return self.mod is not None and self.mod != 3


def _modrm(code, k, ins):
    if k >= len(code):
        raise Held("Truncated instruction.")
    byte = code[k]
    ins.mod, ins.reg, ins.rm = byte >> 6, (byte >> 3) & 7, byte & 7
    k += 1
    if ins.mod == 3:
        return k
    size = {0: 0, 1: 1, 2: 4}[ins.mod]
    if ins.rm == 4:
        if k >= len(code):
            raise Held("Truncated instruction.")
        sib = code[k]
        k += 1
        ins.scale, index, base = 1 << (sib >> 6), (sib >> 3) & 7, sib & 7
        ins.index = None if index == 4 else REGS[index]
        if base == 5 and ins.mod == 0:
            ins.base, size = None, 4
        else:
            ins.base = REGS[base]
    elif ins.rm == 5 and ins.mod == 0:
        ins.base, size = None, 4
    else:
        ins.base = REGS[ins.rm]
    if size:
        if k + size > len(code):
            raise Held("Truncated displacement.")
        ins.disp = struct.unpack_from("<b" if size == 1 else "<i", code, k)[0]
        ins.disp_at, ins.disp_size = k, size
        k += size
    return k


def decode(code):
    """Decode a function body into instructions (IA-32 with 32-bit addressing). Held on anything unknown."""
    out, k = [], 0
    while k < len(code):
        ins = Instruction(k)
        prefixes = []
        while k < len(code) and code[k] in _PREFIXES:
            prefixes.append(code[k])
            k += 1
        if 0x67 in prefixes:
            raise Held("16-bit addressing is not read.")
        if k >= len(code):
            raise Held("Truncated instruction.")
        op = code[k]
        k += 1
        word = 0x66 in prefixes
        imm, rel = 0, False
        if op == 0x0F:
            if k >= len(code):
                raise Held("Truncated instruction.")
            second = code[k]
            k += 1
            ins.opcode = (0x0F, second)
            if 0x80 <= second <= 0x8F:
                imm, rel = 4, True
            elif second not in _TWO_PLAIN:
                k = _modrm(code, k, ins)
                imm = 1 if second in _TWO_IMM8 else 0
        else:
            ins.opcode = (op,)
            if op in _ONE_MODRM:
                k = _modrm(code, k, ins)
            elif not (op in _ONE_PLAIN or op in _ONE_IMM8 or op in _ONE_IMMZ or op in _ONE_REL8
                      or op in _ONE_OTHER):
                raise Held(f"Unknown opcode {op:#04x}.")
            if op in _ONE_REL8:
                imm, rel = 1, True
            elif op in (0xE8, 0xE9):
                imm, rel = 4, True
            elif op in _ONE_IMMZ:
                imm = 2 if word else 4
            elif op in _ONE_IMM8:
                imm = 1
            elif op == 0xF6 and ins.reg in (0, 1):
                imm = 1
            elif op == 0xF7 and ins.reg in (0, 1):
                imm = 2 if word else 4
            elif op in _ONE_OTHER:
                imm = _ONE_OTHER[op]
        if imm:
            if k + imm > len(code):
                raise Held("Truncated immediate.")
            ins.imm_at, ins.imm_size = k, imm
            form = {1: "<b", 2: "<h", 4: "<i"}.get(imm)
            ins.imm = struct.unpack_from(form, code, k)[0] if form else bytes(code[k:k + imm])
            k += imm
            if rel:
                ins.target = k + ins.imm
        ins.size = k - ins.at
        ins.prefixes = tuple(prefixes)
        out.append(ins)
    return out


_FLOAT_RANGE = set(range(0x58, 0x60)) - {0x5B}             # 0F 5B converts integers; it is never a float access
_FLOAT_TWO = {
    0xF3: frozenset({0x10, 0x11, 0x2C, 0x2D, 0x51, 0x52, 0x53} | _FLOAT_RANGE),
    0xF2: frozenset({0x10, 0x11, 0x2C, 0x2D, 0x51} | _FLOAT_RANGE),
    0x66: frozenset({0x2E, 0x2F}),
    None: frozenset({0x10, 0x11, 0x28, 0x29, 0x2E, 0x2F} | _FLOAT_RANGE),
}


def float_access(ins):
    """True only for the exact float memory-operand forms: x87 D8 and DC (all), D9 and DD /0 /2 /3; SSE F3/F2
    0F 10/11/2C/2D/51/(52/53)/58-5F, 66 0F 2E/2F, 0F 2E/2F and unprefixed packed 0F 10/11/28/29/58-5F. Integer x87
    forms (DA DB DE DF) and conversions from integers (F3/F2 0F 2A, 0F 5B, 0F 6F) are never float accesses."""
    if not ins.memory:
        return False
    op = ins.opcode
    if op in ((0xD8,), (0xDC,)):
        return True
    if op in ((0xD9,), (0xDD,)):
        return ins.reg in (0, 2, 3)
    if len(op) == 2:
        lead = [p for p in ins.prefixes if p in (0xF3, 0xF2, 0x66)]
        if len(lead) > 1:
            return False
        return op[1] in _FLOAT_TWO[lead[0] if lead else None]
    return False


def _pushes(ins):
    op = ins.opcode
    return (len(op) == 1 and 0x50 <= op[0] <= 0x57) or op in ((0x68,), (0x6A,)) or (op == (0xFF,) and ins.reg == 6)


def _reg8(index):
    """8-bit ModRM register index 0..7 -> enclosing 32-bit GPR (AL..BL and AH..BH map to EAX..EBX)."""
    return REGS[index & 3]


def _writes(ins):
    """Registers one instruction may write (conservative); None when its effect is not modelled here."""
    op = ins.opcode
    if len(op) == 2:
        second = op[1]
        if 0x80 <= second <= 0x8F:
            return set()
        if 0x90 <= second <= 0x9F:
            return set() if ins.memory else {_reg8(ins.rm)}
        if second in (0xB6, 0xB7, 0xBE, 0xBF, 0xAF, 0x2C, 0x2D) or 0x40 <= second <= 0x4F:
            return {REGS[ins.reg]}
        if second in (0x10, 0x11, 0x28, 0x29, 0x2A, 0x2E, 0x2F, 0x5A, 0x5B, 0x6E, 0x6F, 0x7F, 0xD6) \
                or 0x51 <= second <= 0x5F:
            return set()
        if second == 0x7E:
            return set() if ins.memory else {REGS[ins.rm]}
        return None
    b = op[0]
    if 0x40 <= b <= 0x4F or 0x58 <= b <= 0x5F or 0xB8 <= b <= 0xBF:
        return {REGS[b & 7]}
    if 0x91 <= b <= 0x97:
        return {REGS[b & 7], "EAX"}
    if 0xB0 <= b <= 0xB7:
        return {_reg8(b)}
    if 0x50 <= b <= 0x57 or b in (0x68, 0x6A, 0x90, 0xC3, 0xC2, 0xCC, 0xE9, 0xEB, 0xF8, 0xF9, 0xFC, 0xFD) \
            or 0x70 <= b <= 0x7F:
        return set()
    if b in (0x98, 0x99):
        return {"EAX", "EDX"}
    if b == 0xE8:
        return {"EAX", "ECX", "EDX"}
    if b == 0xC9:
        return {"EBP", "ESP"}
    if b in (0xA4, 0xA5, 0xAA, 0xAB):
        return {"ESI", "EDI", "ECX"}
    if b in (0x3C, 0x3D, 0xA8, 0xA9):
        return set()
    if b in (0x04, 0x05, 0x0C, 0x0D, 0x14, 0x15, 0x1C, 0x1D, 0x24, 0x25, 0x2C, 0x2D, 0x34, 0x35):
        return {"EAX"}
    if b in (0xA0, 0xA1):
        return {"EAX"}
    if b in (0xA2, 0xA3):
        return set()
    if ins.mod is None:
        return None
    rm32 = set() if ins.memory else {REGS[ins.rm]}
    rm8 = set() if ins.memory else {_reg8(ins.rm)}
    if b in (0x38, 0x39, 0x3A, 0x3B, 0x84, 0x85):
        return set()
    if b in (0x80, 0x82):
        return set() if ins.reg == 7 else rm8
    if b in (0x81, 0x83):
        return set() if ins.reg == 7 else rm32
    if b == 0xF6:
        if ins.reg in (0, 1):
            return set()
        if ins.reg in (4, 5, 6, 7):
            return {"EAX", "EDX"}
        return rm8
    if b == 0xF7:
        if ins.reg in (0, 1):
            return set()
        if ins.reg in (4, 5, 6, 7):
            return {"EAX", "EDX"}
        return rm32
    if b == 0xFE:
        return rm8 if ins.reg in (0, 1) else None
    if b == 0xFF:
        if ins.reg in (2, 3):
            return {"EAX", "ECX", "EDX"}
        if ins.reg in (4, 5, 6):
            return set()
        return rm32
    if 0xD8 <= b <= 0xDF:
        return {"EAX"} if b == 0xDF and ins.mod == 3 and ins.reg == 4 else set()
    if b in (0x88, 0xC0, 0xD0, 0xD2, 0xC6) or (b < 0x40 and b & 7 == 0):
        return rm8
    if b in (0x89, 0x8C, 0xC1, 0xD1, 0xD3, 0xC7, 0x8F) or (b < 0x40 and b & 7 == 1):
        return rm32
    if b == 0x8A or (b < 0x40 and b & 7 == 2):
        return {_reg8(ins.reg)}
    if b in (0x8B, 0x8D, 0x69, 0x6B, 0x63) or (b < 0x40 and b & 7 == 3):
        return {REGS[ins.reg]}
    if b == 0x86:
        return {_reg8(ins.reg)} | rm8
    if b == 0x87:
        return {REGS[ins.reg]} | rm32
    return None


def _points_to(node, owner):
    if node[0] == "cv":
        node = node[2]
    if node[0] not in ("ptr", "ref"):
        return False
    target = node[2]
    if target[0] == "cv":
        target = target[2]
    return target[0] == "named" and target[1] in ("struct", "class") and target[2] == owner


def _meet_state(a, b):
    if a is None:
        return b
    if b is None:
        return a
    regs = a[0] & b[0]
    frame = a[1] if a[1] == b[1] else None
    spills = (a[2] & b[2]) if frame is not None else frozenset()
    pushed = a[3] if a[3] == b[3] else None
    return (regs, frame, spills, pushed)


def _callee_is_cdecl(calls, ins):
    if not calls or ins.opcode != (0xE8,):
        return False
    name = calls.get(ins.at + 1)
    if not name:
        return False
    try:
        return function_abi(name)["call"] == "__cdecl"
    except Held:
        return False


def _step_state(state, ins, stack_slot, calls=None):
    """Forward dataflow transfer of (regs, frame, spills, pushed) over one instruction."""
    regs, frame, spills, pushed = set(state[0]), state[1], set(state[2]), state[3]
    op = ins.opcode
    is_16bit = 0x66 in ins.prefixes
    if _pushes(ins):
        pushed = None if pushed is None else pushed + 4
    elif len(op) == 1 and 0x58 <= op[0] <= 0x5F:
        pushed = None if pushed is None else pushed - 4
    elif op in ((0x83,), (0x81,)) and ins.mod == 3 and ins.rm == 4 and ins.reg in (0, 5) and not is_16bit:
        pushed = None if pushed is None else pushed + (-ins.imm if ins.reg == 0 else ins.imm)
    elif op == (0xE8,) or (op == (0xFF,) and ins.reg in (2, 3)):
        if not _callee_is_cdecl(calls, ins):
            pushed = None
    elif op == (0xC9,):
        pushed, frame, spills = None, None, set()
        regs.discard("EBP")
        regs.discard("ESP")
        return (frozenset(regs), frame, frozenset(spills), pushed)
    if op in ((0x8B,), (0x89,)) and ins.mod == 3 and not is_16bit:
        source, dest = (REGS[ins.rm], REGS[ins.reg]) if op == (0x8B,) else (REGS[ins.reg], REGS[ins.rm])
        if dest == "EBP" and source == "ESP":
            frame, spills = pushed, set()
        elif dest == "ESP" and source == "EBP":
            pushed = frame
        elif dest == "EBP":
            frame, spills = None, set()
        elif dest == "ESP":
            pushed = None
        if source in regs:
            regs.add(dest)
        else:
            regs.discard(dest)
        return (frozenset(regs), frame, frozenset(spills), pushed)
    if op == (0x8B,) and ins.memory and ins.index is None and not is_16bit:
        dest, bound = REGS[ins.reg], False
        if stack_slot is not None and ins.base == "ESP" and pushed is not None:
            bound = ins.disp == 4 + 4 * stack_slot + pushed
        elif ins.base == "EBP" and frame is not None:
            bound = (stack_slot is not None and ins.disp == 4 + 4 * stack_slot + frame) or ins.disp in spills
        if dest == "EBP":
            frame, spills = None, set()
        elif dest == "ESP":
            pushed = None
        if bound:
            regs.add(dest)
        else:
            regs.discard(dest)
        return (frozenset(regs), frame, frozenset(spills), pushed)
    if op == (0x89,) and ins.memory and ins.base == "EBP" and ins.index is None and frame is not None and not is_16bit:
        if REGS[ins.reg] in regs:
            spills.add(ins.disp)
        else:
            spills.discard(ins.disp)
        return (frozenset(regs), frame, frozenset(spills), pushed)
    written = _writes(ins)
    if written is None:
        raise Held(f"The instruction at {ins.at:#x} is not modelled; the receiver cannot be tracked.")
    regs -= written
    if "EBP" in written:
        frame, spills = None, set()
    if "ESP" in written and not (_pushes(ins) or (len(op) == 1 and 0x58 <= op[0] <= 0x5F)
                                 or (op in ((0x83,), (0x81,)) and ins.mod == 3 and ins.rm == 4 and ins.reg in (0, 5))):
        pushed = None
    # Any non-0x89-32bit store into an EBP frame slot invalidates that spill slot (or all slots if indexed).
    if ins.memory and ins.base == "EBP" and frame is not None:
        if ins.index is None:
            spills.discard(ins.disp)
        else:
            spills.clear()
    return (frozenset(regs), frame, frozenset(spills), pushed)


def _cfg_successors(instructions, idx, at_to_idx):
    ins = instructions[idx]
    op = ins.opcode
    if op in ((0xC3,), (0xC2,)):
        return ()
    if op in ((0xE9,), (0xEB,)):
        if ins.target in at_to_idx:
            return (at_to_idx[ins.target],)
        return ()
    if op == (0xFF,) and ins.reg in (4, 5):
        raise Held(f"Indirect jump at {ins.at:#x} prevents CFG receiver tracking.")
    if (len(op) == 1 and (0x70 <= op[0] <= 0x7F or 0xE0 <= op[0] <= 0xE3)) or (len(op) == 2 and 0x80 <= op[1] <= 0x8F):
        if ins.target not in at_to_idx:
            raise Held(f"Branch target {ins.target:#x} at {ins.at:#x} lies outside the function.")
        succs = [at_to_idx[ins.target]]
        if idx + 1 < len(instructions):
            succs.append(idx + 1)
        return tuple(succs)
    return (idx + 1,) if idx + 1 < len(instructions) else ()


def receiver_states(instructions, abi, owner, calls=None):
    """Per-instruction frozenset of registers provably bound to the witness function's object pointer across all
    reachable CFG paths (intersection meet at joins; no fallthrough across ret/jmp; holds on indirect jmp)."""
    if not instructions:
        return []
    init_regs, stack_slot = set(), None
    if abi["member"] and abi["this"] == "ECX":
        init_regs.add("ECX")
    elif abi["member"]:
        stack_slot = 0
    else:
        found = [slot for param, slot in zip(abi["params"], abi["slots"]) if _points_to(param, owner)]
        if len(found) != 1:
            raise Held(f"{abi['name']} has no single parameter of type {owner}*; its receiver is not bound.")
        slot = found[0]
        if slot[0] == "reg":
            init_regs.add(slot[1])
        elif slot[1] is not None:
            stack_slot = slot[1]
        else:
            raise Held(f"{abi['name']}'s receiver sits after a parameter of unknown size.")
    at_to_idx = {ins.at: i for i, ins in enumerate(instructions)}
    in_state = [None] * len(instructions)
    in_state[0] = (frozenset(init_regs), None, frozenset(), 0)
    work = collections.deque([0])
    while work:
        idx = work.popleft()
        out = _step_state(in_state[idx], instructions[idx], stack_slot, calls)
        for succ in _cfg_successors(instructions, idx, at_to_idx):
            merged = _meet_state(in_state[succ], out)
            if merged != in_state[succ]:
                in_state[succ] = merged
                work.append(succ)
    return [state[0] if state is not None else frozenset() for state in in_state]


def shifted_sites(control, moved, low, high, *, array_anchor=False):
    """Frozenset of instruction offsets in CONTROL whose displacement shifted inside [low, high) (or anchored at low
    for an indexed array load) between CONTROL and MOVED, preserving exact instruction shape; empty if invalid."""
    if len(control) != len(moved) or _shifts(control, moved, low, high) is None:
        return frozenset()
    first, second = decode(control), decode(moved)
    if [(i.at, i.size, i.opcode) for i in first] != [(i.at, i.size, i.opcode) for i in second]:
        return frozenset()
    sites = set()
    for ins in first:
        changed = [k for k in range(ins.at, ins.at + ins.size) if control[k] != moved[k]]
        if not changed:
            continue
        if ins.disp_at is None or changed[0] < ins.disp_at or changed[-1] >= ins.disp_at + ins.disp_size:
            return frozenset()
        inside = ins.index is None and low <= ins.disp < high
        anchored = array_anchor and ins.index is not None and ins.disp == low
        if not (inside or anchored):
            return frozenset()
        sites.add(ins.at)
    return frozenset(sites)


class Receiver:
    """Single-block forward tracker wrapper (for compatibility with unit helpers; CFG callers use receiver_states)."""

    def __init__(self, abi, owner):
        init_regs, self.stack_slot = set(), None
        if abi["member"] and abi["this"] == "ECX":
            init_regs.add("ECX")
        elif abi["member"]:
            self.stack_slot = 0
        else:
            found = [slot for param, slot in zip(abi["params"], abi["slots"]) if _points_to(param, owner)]
            if len(found) != 1:
                raise Held(f"{abi['name']} has no single parameter of type {owner}*; its receiver is not bound.")
            slot = found[0]
            if slot[0] == "reg":
                init_regs.add(slot[1])
            elif slot[1] is not None:
                self.stack_slot = slot[1]
            else:
                raise Held(f"{abi['name']}'s receiver sits after a parameter of unknown size.")
        self._state = (frozenset(init_regs), None, frozenset(), 0)

    def step(self, ins):
        before = self._state[0]
        self._state = _step_state(self._state, ins, self.stack_slot)
        return before


def float_sites(control, moved, symbol, owner, offset, width, *, array_anchor=False):
    """Branch B (W1-swapped-slot-2 over a whole float function). Every instruction whose bytes differ between the
    control and moved compiles must be an allowed float memory access (float_access) through a receiver-bound base
    register, with its control displacement inside [offset, offset + width) (or, for a float array, an indexed
    access anchored at the member's offset); at least one such site must exist. LEA and immediates hold. Returns
    the number of sites or raises Held."""
    if len(control) != len(moved):
        raise Held(f"{symbol} changes length when the member moves.")
    abi = function_abi(symbol)
    first, second = decode(control), decode(moved)
    if [(i.at, i.size, i.opcode) for i in first] != [(i.at, i.size, i.opcode) for i in second]:
        raise Held(f"{symbol} changes instruction shape when the member moves.")
    states = receiver_states(first, abi, owner)
    sites = 0
    for ins, bound in zip(first, states):
        changed = [k for k in range(ins.at, ins.at + ins.size) if control[k] != moved[k]]
        if not changed:
            continue
        if ins.opcode == (0x8D,):
            raise Held(f"{symbol} takes the member's address (LEA) where it moves; held for review.")
        if ins.imm_at is not None and changed[-1] >= ins.imm_at:
            raise Held(f"{symbol} changes an immediate when the member moves; held for review.")
        if not float_access(ins):
            raise Held(f"{symbol} moves a non-float instruction at {ins.at:#x}; held for review.")
        if ins.base is None or ins.base not in bound:
            raise Held(f"{symbol} reaches the member at {ins.at:#x} through an unbound register.")
        if ins.disp_at is None or changed[0] < ins.disp_at:
            raise Held(f"{symbol} changes more than the displacement at {ins.at:#x}.")
        inside = ins.index is None and offset <= ins.disp < offset + width
        anchored = array_anchor and ins.index is not None and ins.disp == offset
        if not (inside or anchored):
            raise Held(f"{symbol} moves an operand outside the member's bytes at {ins.at:#x}.")
        sites += 1
    if not sites:
        raise Held(f"{symbol} shows no float access of the member.")
    return sites


def value_sink(code, relocs, symbol, owner, offset, width, sink, *, array_anchor=False, allowed_loads=None):
    """Branch A value binding: inside one basic block of the witness function, a load (mov r32, [base+disp]) or
    push of the member's bytes through a receiver-bound base register flows unchanged into the exact bound sink:
      {"kind": "this", "callee": name}            ECX at the call to that exact callee (C2227);
      {"kind": "param", "callee": name, "index": i}  parameter i's ABI slot at that call (C2664);
      {"kind": "return"}                            EAX at ret (C2440 'return').
    When ALLOWED_LOADS is provided (from shifted_sites), the terminating member load must be one of those shifted
    instructions. Returns the sink instruction's offset or raises Held."""
    abi = function_abi(symbol)
    instructions = decode(code)
    targets = {ins.target for ins in instructions if ins.target is not None}
    calls = {at: name for at, _, name in relocs}
    states = receiver_states(instructions, abi, owner, calls)
    slot = ("reg", "EAX")
    if sink["kind"] in ("this", "param"):
        callee = function_abi(sink["callee"])
        if sink["kind"] == "this":
            if callee["this"] != "ECX":
                raise Held(f"{sink['callee']} does not take its receiver in ECX.")
            slot = ("reg", "ECX")
        else:
            if not 0 <= sink["index"] < len(callee["slots"]):
                raise Held(f"{sink['callee']} has no parameter {sink['index'] + 1}.")
            slot = callee["slots"][sink["index"]]
            if slot[1] is None:
                raise Held(f"Parameter {sink['index'] + 1} of {sink['callee']} has no exact ABI slot.")
            if slot[0] == "stack" and callee["this"] == ("stack", 0):
                raise Held(f"{sink['callee']} takes its receiver on the stack; held for review.")
            if slot[0] == "stack" and callee["sret"]:
                raise Held(f"{sink['callee']} returns a class through a hidden pointer; held for review.")
    # A call, or a tail jump when the slot is a register (a tail jump reuses the caller's stack arguments).
    transfers = ((0xE8,), (0xE9,)) if slot[0] == "reg" else ((0xE8,),)
    for position, ins in enumerate(instructions):
        if sink["kind"] == "return":
            if ins.opcode not in ((0xC3,), (0xC2,)):
                continue
        elif ins.opcode not in transfers or calls.get(ins.at + 1) != sink["callee"]:
            continue
        if _flows(instructions, states, position, targets, slot, offset, width,
                  array_anchor=array_anchor, allowed_loads=allowed_loads):
            return ins.at
    raise Held(f"{symbol}: no load of the member flows into the bound sink within one basic block.")


def _flows(instructions, states, sink, targets, slot, offset, width, *, array_anchor=False, allowed_loads=None):
    """Walk back from the sink inside its basic block for a member load whose value reaches the slot unchanged."""
    holders = {slot[1]} if slot[0] == "reg" else set()
    wanted, pushes = (slot[1] if slot[0] == "stack" else None), 0
    k = sink - 1
    while k >= 0:
        ins = instructions[k]
        if instructions[k + 1].at in targets or ins.target is not None or ins.opcode in ((0xC3,), (0xC2,)) \
                or (ins.opcode == (0xFF,) and ins.reg in (2, 3, 4, 5)):
            return False
        op = ins.opcode
        is_16bit = 0x66 in ins.prefixes
        in_span = (ins.index is None and offset <= ins.disp < offset + width) \
            or (array_anchor and ins.index is not None and ins.disp == offset)
        site_ok = allowed_loads is None or ins.at in allowed_loads
        member = ins.memory and ins.base is not None and ins.base in states[k] and in_span and site_ok
        if wanted is not None and not holders:
            if not _pushes(ins):
                if op in ((0x83,), (0x81,)) and ins.mod == 3 and ins.rm == 4:
                    return False
                if _writes(ins) is None:
                    return False
                k -= 1
                continue
            if pushes == wanted:
                if op == (0xFF,):
                    return member and not is_16bit
                if len(op) == 1 and 0x50 <= op[0] <= 0x57 and not is_16bit:
                    holders = {REGS[op[0] & 7]}
                    k -= 1
                    continue
                return False
            pushes += 1
            k -= 1
            continue
        if not holders:
            return False
        if op in ((0x8B,), (0x89,)) and ins.mod == 3 and not is_16bit:
            source, dest = (REGS[ins.rm], REGS[ins.reg]) if op == (0x8B,) else (REGS[ins.reg], REGS[ins.rm])
            if dest in holders:
                holders = (holders - {dest}) | {source}
            k -= 1
            continue
        if op == (0x8B,) and ins.memory and REGS[ins.reg] in holders and not is_16bit:
            return member
        written = _writes(ins)
        if written is None or written & holders:
            return False
        k -= 1
    return False


# --- witness source -----------------------------------------------------------------------------------------------

def function_span(source, symbol):
    """(first line, last line) of the witness function's definition in its translation unit, found through its
    `// FUNCTION:` annotation naming the decorated symbol, else through the one definition of its qualified name.
    Held when it is not found exactly once."""
    text = source.decode("utf-8-sig", "replace")
    masked = _mask(text)
    annotated = [m.end() for m in re.finditer(r"^[ \t]*//[ \t]*FUNCTION:[^\n]*\bname=" + re.escape(symbol)
                                              + r"(?=\s|$)", text, re.M)]
    candidates = []
    if len(annotated) == 1:
        brace = masked.find("{", annotated[0])
        if brace >= 0 and ";" not in masked[annotated[0]:brace]:
            candidates.append((annotated[0], brace))
    if not candidates:
        abi = function_abi(symbol)
        qualified = f"{abi['scope']}::{abi['name']}" if abi["scope"] else abi["name"]
        pattern = re.compile(r"(?<![\w:])" + r"\s*::\s*".join(map(re.escape, qualified.split("::"))) + r"\s*\(")
        found = scopes(masked)
        for match in pattern.finditer(masked):
            if any(item["kind"] in ("block", "class", "aggregate") and item["open"] < match.start()
                   and (item["close"] is None or match.start() < item["close"]) for item in found):
                continue
            brace = masked.find("{", match.end())
            semicolon = masked.find(";", match.end())
            if brace >= 0 and (semicolon < 0 or brace < semicolon):
                start = masked.rfind("\n", 0, match.start()) + 1
                candidates.append((start, brace))
    if len(candidates) != 1:
        raise Held(f"The definition of {symbol} is not found exactly once in its translation unit.")
    start, brace = candidates[0]
    depth = 0
    for k in range(brace, len(masked)):
        if masked[k] == "{":
            depth += 1
        elif masked[k] == "}":
            depth -= 1
            if depth == 0:
                while start < brace and masked[start] in " \t\r\n":
                    start += 1
                return text.count("\n", 0, start) + 1, text.count("\n", 0, k) + 1
    raise Held(f"The body of {symbol} is not closed.")


def redirect_statement(source, line, identity, replacement):
    """The translation unit with the one use of `identity` around `line` renamed to `replacement`; every line keeps
    its number. The region read is token-scoped: from the start of the statement holding the line's first character
    to the end of the statement holding its last, so a multi-line statement is read whole and every statement that
    shares the line is read too. Held for a missing location or several uses (an ambiguous same-line multi-use)."""
    bom = b"\xef\xbb\xbf" if source.startswith(b"\xef\xbb\xbf") else b""
    text = source[len(bom):].decode("utf-8")
    masked = _mask(text)
    lines = text.split("\n")
    if not 1 <= line <= len(lines):
        raise Held(f"The error line {line} is outside the translation unit.")
    line_start = sum(len(item) + 1 for item in lines[:line - 1])
    line_end = line_start + len(lines[line - 1])
    content = masked[line_start:line_end].rstrip()
    if not content.strip():
        raise Held(f"The error line {line} has no code to redirect.")
    last = line_start + len(content) - 1
    begin = max(masked.rfind(c, 0, line_start) for c in ";{}") + 1
    ends = [p for p in (masked.find(c, last) for c in ";{}") if p >= 0]
    end = min(ends) if ends else len(masked) - 1
    uses = list(re.finditer(r"\b" + re.escape(identity) + r"\b", masked[begin:end + 1]))
    if len(uses) != 1:
        raise Held(f"The statement at line {line} uses {identity} {len(uses)} times; the redirect is ambiguous.")
    at = begin + uses[0].start()
    return bom + (text[:at] + replacement + text[at + len(identity):]).encode("utf-8")


SINK_C2664 = re.compile(r"'(?P<callee>[^']+)'\s*:\s*cannot convert parameter (?P<index>\d+) from")
SINK_RETURN = re.compile(r"'return'\s*:\s*cannot convert from")
SINK_C2227 = re.compile(r"left of '->(?P<member>[A-Za-z_]\w*)' must point to")


def _plain_callee(text):
    """Scope::name of a callee as a diagnostic quotes it: parameters, calling conventions and template arguments
    of the last part dropped (a constructor 'Sink::Sink(params)' keeps Sink::Sink)."""
    text = re.sub(r"\(.*\)\s*(?:const)?\s*$", "", text.strip())
    text = re.sub(r"\b(?:__thiscall|__cdecl|__stdcall|__fastcall)\b", " ", text).strip()
    text = text.split()[-1] if text.split() else text
    return _base_name(text)


def _base_name(text):
    """A qualified name with every template argument list removed (templates match by their base name)."""
    previous = None
    while previous != text:
        previous, text = text, re.sub(r"<[^<>]*>", "", text)
    return text


def bind_sink(entry, witness_symbol, relocs, head_tid, after_kind):
    """The exact sink of one complete-diagnostic error line, bound to a retail-proven relocation of the witness
    function (or to the witness function's own decorated return type) with the exact cv-stripped head type.
    entry is (file, line, code, message head). Returns a sink for value_sink, or raises Held: a base class of the
    head type, an overload set (C2665), a missing member (C2039) and a local assignment (C2440 other than 'return')
    all hold."""
    _, _, code, message = entry
    target_tid = head_tid
    if after_kind == 5:
        arr = decode_type(head_tid)
        if arr[0] == "cv":
            arr = arr[2]
        if arr[0] != "array":
            raise Held("The head type is not a pointer array.")
        target_tid = encode(arr[2])
    exact = strip_pointee_cv(target_tid)
    if code == "C2664":
        found = SINK_C2664.search(message)
        if not found:
            raise Held("The C2664 line does not name its callee and parameter.")
        callee, index = _plain_callee(found.group("callee")), int(found.group("index")) - 1
        matches = set()
        for _, _, name in relocs:
            try:
                abi = function_abi(name)
            except Held:
                continue
            if _base_name(undecorated(name)) != callee or not 0 <= index < len(abi["params"]):
                continue
            try:
                if strip_pointee_cv(encode(abi["params"][index])) == exact:
                    matches.add(name)
            except Held:
                continue
        if len(matches) != 1:
            raise Held(f"No single retail-proven call of {callee} takes the exact head type as parameter {index + 1}.")
        return {"kind": "param", "callee": matches.pop(), "index": index}
    if code == "C2440" and SINK_RETURN.search(message):
        abi = function_abi(witness_symbol)
        try:
            returned = strip_pointee_cv(encode(abi["result"])) if abi["result"] is not None else None
        except Held:
            returned = None
        if returned != exact:
            raise Held("The witness function does not return the exact head type.")
        return {"kind": "return"}
    if code == "C2227" and after_kind in (3, 5):
        found = SINK_C2227.search(message)
        if not found:
            raise Held("The C2227 line does not name its member.")
        node = decode_type(target_tid)
        if node[0] == "cv":
            node = node[2]
        if node[0] != "ptr" or node[2][0] != "named":
            raise Held("The head type is not a pointer to a class.")
        owner = node[2][2]
        matches = set()
        for _, _, name in relocs:
            if not name.startswith("?" + found.group("member") + "@"):
                continue
            try:
                if function_abi(name)["scope"] == owner:
                    matches.add(name)
            except Held:
                continue
        if len(matches) != 1:
            raise Held(f"No single retail-proven call of {owner}::{found.group('member')} binds the C2227 line.")
        return {"kind": "this", "callee": matches.pop()}
    raise Held(f"The error {code} is not a value-bound sink this check reads.")
