"""H5 layout atoms: measure one class on both sides of a header change with the protected compiler, no debug flag.

For each side, `probe()` returns the header with `friend struct ::__bfme_layout_<tag>;` added at the top of the class
body and of every enclosing class (a friend declaration does not change layout), and a probe translation unit. The
probe's first line is the global forward declaration `struct __bfme_layout_<tag>;`; `host_unit()` places it ahead of
the host translation unit's first inclusion of the header and appends only the probe body. For every plain data
member the probe emits, as initialized constants:

  - SAFE_OFF: (unsigned int)(&reinterpret_cast<const volatile char&>((((C*)0)->m))), co-emitted with a
    well-formedness check of &C::m; it must land in .rdata or .data with no relocation and no dynamic initializer
    (a virtual base holds);
  - the width sizeof(((C*)0)->m);
  - Kind<T>, one of 11 kinds computed by the compiler under the unit's own flags;
  - the per-side type identity (TID): a non-const external-linkage function-pointer keeper
    `void (*(*__bfme_keep_<tag>_<i>)())() = &__bfme_layout_<tag>::tid_<i>;` whose target returns
    `__bfme_tid_of(&C::m)`; measure() follows at most one relocation hop to `?id@?$__bfme_tid@<T>@@SAXXZ` and
    normalizes anonymous-namespace hashes.

`atoms()` compares the two sides:

  - a member with the same name on both sides whose offset or width changed: a member atom (needs a witness);
  - the same name, or a unique equal-interval rename, whose type identity changed: a retype atom;
  - members renamed, split or merged so that exactly the same bytes are covered, with the same size and alignment:
    compatible shape, as long as every member that is not paired one to one is a byte array (a typed split or
    merge holds);
  - a member added that does not fit that rule: a member atom; a removed one: a hold;
  - size or alignment changed: a size atom; virtual functions changed: a slot atom; base classes changed: a base
    atom. The layout join holds these.

`safe_off()` checks the measured offsets against the member-name table and the hex-named members, and refuses a new
member that aliases an existing typed offset-shaped member. TID equality never suppresses the offset and size
comparison. The class text is read with the same scanner as h5_witness.py; a statement that could change layout and
that this module cannot read makes the comparison incomplete when it differs between the sides: that is a hold.
"""
import re
import struct

import h5_witness as witness
from h5_witness import Held

MAX_MEMBERS = 400
KINDS = {1: "signed integer", 2: "unsigned integer", 3: "typed pointer", 4: "float", 5: "typed pointer array",
         6: "float array", 7: "enum", 8: "class or other", 9: "void pointer", 10: "bool", 11: "void pointer array"}
OFFSET_SHAPED = re.compile(
    r"^(?:m_)?(?:[Uu]nk(?:nown)?|[Uu]nrecovered|[Pp]ad(?:ding)?|[Oo]paque|raw|gap|unused|reserved)_?"
    r"(?:0x[0-9a-fA-F]+|[0-9A-F]{1,5}|(?=[0-9A-Fa-f]*\d)[0-9A-Fa-f]{2,5}|[0-9]+)$|"
    r"^(?:m_)?[Ff]ield_?(?:0x[0-9a-fA-F]+|[0-9A-F]{2,4}|(?=[0-9A-Fa-f]*\d)[0-9A-Fa-f]{2,4}|[A-F048])$|"
    r"^m_0x[0-9a-fA-F]+$|^m_[0-9A-F]{1,4}$|^m_(?=[0-9A-Fa-f]*\d)[0-9A-Fa-f]{2,4}$|"
    r"^(?:m_)?(?:unk(?:nown)?|unrecovered|opaque|pad(?:ding)?|reserved|unused|gap|dummy)$"
)
HEX_NAME = re.compile(r"0x([0-9a-fA-F]+)$")
BYTE_ARRAY_TYPE = re.compile(r"(?:(?:un)?signed\s+)?char|UnsignedByte|Byte|BYTE|Int8|UnsignedInt8|uint8_t|int8_t")

KIND_TEMPLATES = r"""template <class T> struct __bfme_kind_cls {
    template <class U> static char __t(int U::*);
    template <class U> static char (&__t(...))[2];
    enum { v = sizeof(__t<T>(0)) == 1 };
};
template <class T, int C> struct __bfme_kind_nc { enum { v = 8 }; };
template <class T> struct __bfme_kind_nc<T, 0> {
    static char __c(int);
    static char (&__c(...))[2];
    static T __m();
    enum { v = sizeof(__c(__m())) == 1 ? 7 : 8 };
};
template <class T> struct __bfme_kind { enum { v = __bfme_kind_nc<T, __bfme_kind_cls<T>::v>::v }; };
template <class T> struct __bfme_kind<const T> { enum { v = __bfme_kind<T>::v }; };
template <class T> struct __bfme_kind<volatile T> { enum { v = __bfme_kind<T>::v }; };
template <class T> struct __bfme_kind<const volatile T> { enum { v = __bfme_kind<T>::v }; };
template <class T> struct __bfme_kind<T&> { enum { v = 8 }; };
template <> struct __bfme_kind<bool> { enum { v = 10 }; };
template <> struct __bfme_kind<char> { enum { v = ((char)-1 < 0) ? 1 : 2 }; };
template <> struct __bfme_kind<signed char> { enum { v = 1 }; };
template <> struct __bfme_kind<short> { enum { v = 1 }; };
template <> struct __bfme_kind<int> { enum { v = 1 }; };
template <> struct __bfme_kind<long> { enum { v = 1 }; };
template <> struct __bfme_kind<__int64> { enum { v = 1 }; };
template <> struct __bfme_kind<unsigned char> { enum { v = 2 }; };
template <> struct __bfme_kind<unsigned short> { enum { v = 2 }; };
template <> struct __bfme_kind<unsigned int> { enum { v = 2 }; };
template <> struct __bfme_kind<unsigned long> { enum { v = 2 }; };
template <> struct __bfme_kind<unsigned __int64> { enum { v = 2 }; };
#ifdef _NATIVE_WCHAR_T_DEFINED
template <> struct __bfme_kind<wchar_t> { enum { v = 2 }; };
#endif
template <> struct __bfme_kind<float> { enum { v = 4 }; };
template <> struct __bfme_kind<double> { enum { v = 4 }; };
template <> struct __bfme_kind<long double> { enum { v = 4 }; };
template <class T> struct __bfme_kind_ptr { enum { v = 3 }; };
template <> struct __bfme_kind_ptr<void> { enum { v = 9 }; };
template <> struct __bfme_kind_ptr<const void> { enum { v = 9 }; };
template <> struct __bfme_kind_ptr<volatile void> { enum { v = 9 }; };
template <> struct __bfme_kind_ptr<const volatile void> { enum { v = 9 }; };
template <class T> struct __bfme_kind<T*> { enum { v = __bfme_kind_ptr<T>::v }; };
template <int K> struct __bfme_kind_arr { enum { v = 8 }; };
template <> struct __bfme_kind_arr<3> { enum { v = 5 }; };
template <> struct __bfme_kind_arr<4> { enum { v = 6 }; };
template <> struct __bfme_kind_arr<9> { enum { v = 11 }; };
template <class T, int N> struct __bfme_kind<T[N]> { enum { v = __bfme_kind_arr<__bfme_kind<T>::v>::v }; };
template <class K, class M> char (&__bfme_kind_of(M K::*))[__bfme_kind<M>::v];
template <class T> struct __bfme_tid { static void id() {} };
template <class K, class M> void (*__bfme_tid_of(M K::*))() { return &__bfme_tid<M>::id; }
"""
TID_PREFIX = "?id@?$__bfme_tid@"
TID_SUFFIX = "@@SAXXZ"


def _normal(text):
    return " ".join(text.split())


def safe_off_expr(class_name, member):
    """The offset expression measured for one member: MSVC's offsetof spelling, written out."""
    return f"(unsigned int)(&reinterpret_cast<const volatile char&>(((({class_name}*)0)->{member})))"


def inventory(header_bytes, class_name):
    """The class's statements, classified. Raises Held for a class this module cannot read."""
    try:
        text = header_bytes.decode("ascii")
    except UnicodeDecodeError:
        raise Held("The header is not plain ASCII.") from None
    masked = witness._mask(text)
    record = witness.class_record(masked, class_name)
    keyword, open_ = record["keyword"], record["open"]
    head = masked[record["head"]:open_]
    bare = class_name.split("::")[-1]
    head_matches = list(re.finditer(rf"\b(?:class|struct)\s+(?:[\w\s()]*?)\b{re.escape(bare)}\b", head))
    if not head_matches:
        raise Held(f"{class_name} class head could not be parsed.")
    bases = _normal(head[head_matches[-1].end():])
    members, virtuals, other = [], [], []
    for start, end, _ in witness._statements(masked, open_, record["close"]):
        statement = _normal(masked[start:end])
        if not statement or statement == ";":
            continue
        name = witness._declared_name(statement)
        if name:
            declared = re.sub(r"\b" + re.escape(name) + r"\b", "", statement, count=1).rstrip(";")
            members.append((name, _normal(declared).replace(" [", "[")))
        elif re.search(r"\bvirtual\b", statement):
            virtuals.append(statement)
        else:
            other.append(statement)
    if len(members) > MAX_MEMBERS:
        raise Held(f"{class_name} has more than {MAX_MEMBERS} members.")
    if len({name for name, _ in members}) != len(members):
        raise Held(f"{class_name} declares a member name twice (a conditional?); this check cannot read it.")
    return {"keyword": keyword, "bases": bases, "members": members, "virtuals": virtuals, "other": other,
            "open": open_, "chain": [outer["open"] for outer in record["chain"]]}


_FORWARD_DECL = re.compile(r"^(?:class|struct|union|enum)\s+(?:[A-Za-z_]\w*\s*::\s*)*[A-Za-z_]\w*\s*;\Z")
_BARE_ENUM_DEF = re.compile(r"^enum(?:\s+[A-Za-z_]\w*)?\s*\{.*\}\s*;\Z", re.S)


def _layout_risk(statement, class_name):
    """Could this unreadable statement add, remove or move storage? Methods, typedefs and the like cannot."""
    bare = class_name.split("::")[-1]
    if re.match(r"(?:static|typedef|friend|using|template|inline|explicit|operator)\b", statement):
        return False
    if _FORWARD_DECL.fullmatch(statement) or _BARE_ENUM_DEF.fullmatch(statement):
        return False
    if re.match(r"(?:(?:class|struct|union|enum)\s+)?[A-Za-z_][\w:<>,\s\*&~]*[\s\*&]~?[A-Za-z_]\w*\s*\(", statement):
        return "(*" in statement                    # a method declaration; a function pointer member is storage
    if re.match(r"~?" + re.escape(bare) + r"\s*\(", statement):
        return False                                 # constructor or destructor
    return True


def befriend(text, opens, helper):
    """Insert `friend struct ::helper;` right after each given opening brace (same line: line numbers kept)."""
    for at in sorted(set(opens), reverse=True):
        text = text[:at + 1] + f" friend struct ::{helper};" + text[at + 1:]
    return text


def host_unit(unit, probe_source):
    """The host translation unit carrying a probe: the probe's global forward declarations go first (after a
    leading UTF-8 byte order mark, which stays at byte 0), ahead of the unit's first inclusion of the header; the
    probe's own #include line is dropped (only a unit that already includes the header can host it); the probe body
    is appended. Line numbers of the unit shift by one; the header's do not change."""
    lines = probe_source.split(b"\n")
    declarations = []
    while lines and re.fullmatch(rb"struct __bfme_\w+;", lines[0]):
        declarations.append(lines.pop(0))
    if not declarations or not lines or not lines[0].startswith(b'#include "'):
        raise Held("The probe source does not start with its forward declaration and header include.")
    body = b"\n".join(lines[1:])
    bom = b"\xef\xbb\xbf" if unit.startswith(b"\xef\xbb\xbf") else b""
    return bom + b" ".join(declarations) + b"\n" + unit[len(bom):] + b"\n" + body


def declaration_unit(unit, probe_source):
    """A declaration-only host: the unit's preprocessor lines only (every other line blanked, so includes, macros and
    conditionals and their line numbers stay, and no function body or global of the unit is compiled), hosting the
    probe like host_unit. Used for the Step 1 round trip, whose reverted member the unit's own code may not accept."""
    bom = b"\xef\xbb\xbf" if unit.startswith(b"\xef\xbb\xbf") else b""
    kept, directive = [], False
    for line in unit[len(bom):].split(b"\n"):
        directive = directive or line.lstrip().startswith(b"#")
        kept.append(line if directive else b"")
        directive = directive and line.rstrip(b"\r").endswith(b"\\")
    return host_unit(bom + b"\n".join(kept), probe_source)


def probe(header_bytes, header, class_name, *, abstract_safe=False):
    """(header with the friend lines, probe source, inventory) for one side."""
    inv = inventory(header_bytes, class_name)
    if re.search(r"\bvirtual\b", inv["bases"]):
        raise Held(f"{class_name} uses virtual inheritance; its member offsets are not measured (SAFE_OFF fails "
                   "closed on a virtual base).")
    tag = witness.tag(header, class_name, "")
    helper = f"__bfme_layout_{tag}"
    text = header_bytes.decode("ascii")
    friended = befriend(text, [inv["open"], *inv["chain"]], helper)
    include = header.removeprefix("include/")
    count = len(inv["members"])
    lines = [f"struct {helper};", f'#include "{include}"', KIND_TEMPLATES.rstrip("\n"), f"struct {helper} {{"]
    names = ["size", "align"] + (["tail_off"] if abstract_safe else []) + \
        [f"{p}{i}" for p in "owk" for i in range(count)]
    lines.append("    static const unsigned " + ", ".join(names) + ";")
    for i, (name, _) in enumerate(inv["members"]):
        lines.append(f"    typedef char pm{i}[sizeof(&{class_name}::{name})];")
        lines.append(f"    static void (*tid_{i}())() {{ return __bfme_tid_of(&{class_name}::{name}); }}")
    lines.append("};")
    lines.append(f"const unsigned {helper}::size = sizeof({class_name});")
    if abstract_safe:
        # VC7.1 rejects __alignof(T) with C2259 on abstract classes. Reset ambient pack, derive one probe struct,
        # and verify tail_off == sizeof(T) to reject indirect virtual bases and empty-base layouts.
        a1 = f"__bfme_align1_{tag}"
        lines.extend([
            "#pragma pack(push)",
            "#pragma pack()",
            f"struct {a1} : {class_name} {{ char _bfme_tail_{tag}; }};",
            "#pragma pack(pop)",
            f"const unsigned {helper}::align = (unsigned)(sizeof({a1}) - sizeof({class_name}));",
            f"const unsigned {helper}::tail_off = {safe_off_expr(a1, '_bfme_tail_' + tag)};",
        ])
    else:
        lines.append(f"const unsigned {helper}::align = __alignof({class_name});")
    for i, (name, _) in enumerate(inv["members"]):
        lines.append(f"const unsigned {helper}::o{i} = {safe_off_expr(class_name, name)};")
        lines.append(f"const unsigned {helper}::w{i} = sizeof((({class_name} *)0)->{name});")
        lines.append(f"const unsigned {helper}::k{i} = sizeof(__bfme_kind_of(&{class_name}::{name}));")
        lines.append(f"void (*(*__bfme_keep_{tag}_{i})())() = &{helper}::tid_{i};")
    return friended.encode("ascii"), ("\n".join(lines) + "\n").encode("ascii"), inv


def _constants(obj, helper, class_name):
    """The probe's initialized constants, each proven a compile-time constant: in .rdata or .data with raw bytes,
    no relocation in its bytes, and no relocation anywhere in the object targeting it (a dynamic initializer, which
    a virtual base forces, writes to it through one)."""
    table, symbols, _ = witness._coff(obj)
    relocations = witness.relocations(obj)
    targeted = {index for _, _, _, index, _ in relocations}
    values = {}
    for index, name, value, number, _, _ in symbols:
        match = re.fullmatch(r"\?(\w+)@" + re.escape(helper) + r"@@2IB", name)
        if not match or number <= 0:
            continue
        section = table[number - 1]
        if section["name"] not in (".rdata", ".data") or not section["raw"] or value + 4 > section["size"]:
            raise Held(f"The layout constant {match.group(1)} of {class_name} is not a compile-time constant "
                       "(a virtual base?).")
        if index in targeted or any(sec == number and value - 3 <= offset < value + 4
                                    for sec, offset, _, _, _ in relocations):
            raise Held(f"The layout constant {match.group(1)} of {class_name} has a relocation or a dynamic "
                       "initializer.")
        values[match.group(1)] = struct.unpack_from("<I", obj, section["raw"] + value)[0]
    initializers = [name for _, name, _, number, _, _ in symbols
                    if number > 0 and table[number - 1]["name"].startswith(".CRT$XC") and helper in name]
    if initializers or any(name.startswith("??__E") and helper in name for _, name, _, _, _, _ in symbols):
        raise Held(f"The layout probe of {class_name} needs a dynamic initializer.")
    return values


def type_identity(obj, helper, keeper, index, class_name):
    """The normalized decorated type of member `index`: the keeper's target tid_<index> refers to
    ?id@?$__bfme_tid@<T>@@SAXXZ directly or through one __bfme_tid_of instantiation."""
    _, symbols, _ = witness._coff(obj)
    keepers = [item for item in symbols if item[1] == keeper and item[3] > 0]
    if len(keepers) != 1:
        raise Held(f"The type identity keeper of {class_name} member {index} was not emitted.")
    prefix = f"?tid_{index}@{helper}@@"
    found = [item[1] for item in symbols if item[1].startswith(prefix) and item[3] > 0]
    if len(found) != 1:
        raise Held(f"The type identity function of {class_name} member {index} was not emitted.")
    _, relocs = witness.function(obj, found[0])
    seen = []
    for _, _, name in relocs:
        if name.startswith(TID_PREFIX) and name.endswith(TID_SUFFIX):
            seen.append(name)
        elif name.startswith("??$__bfme_tid_of@"):
            _, inner = witness.function(obj, name)
            seen.extend(n for _, _, n in inner if n.startswith(TID_PREFIX) and n.endswith(TID_SUFFIX))
    if len(set(seen)) != 1:
        raise Held(f"The type identity of {class_name} member {index} is not one relocation hop away.")
    return witness.normal_tid(seen[0][len(TID_PREFIX):-len(TID_SUFFIX)])


def measure(obj, header, class_name, inv, *, abstract_safe=False):
    """Read the probe's constants and type identities back from its compiled object."""
    tag = witness.tag(header, class_name, "")
    helper = f"__bfme_layout_{tag}"
    values = _constants(obj, helper, class_name)
    count = len(inv["members"])
    wanted = ["size", "align"] + (["tail_off"] if abstract_safe else []) + \
        [f"{p}{i}" for i in range(count) for p in "owk"]
    missing = [name for name in wanted if name not in values]
    if missing:
        raise Held(f"The probe of {class_name} did not emit {', '.join(missing[:4])}: not compile-time constants.")
    if abstract_safe and (values["tail_off"] != values["size"] or values["align"] == 0):
        raise Held(f"Abstract alignment probe for {class_name} saw tail_off={values['tail_off']} != "
                   f"size={values['size']} (virtual base or empty-base layout); held for review.")
    members = {}
    for i, (name, decl) in enumerate(inv["members"]):
        kind = values[f"k{i}"]
        if kind not in KINDS:
            raise Held(f"The probe of {class_name} measured an unknown kind {kind} for {name}.")
        members[name] = {"offset": values[f"o{i}"], "width": values[f"w{i}"], "type": decl, "kind": kind,
                         "tid": type_identity(obj, helper, f"?__bfme_keep_{tag}_{i}@@3P6AP6AXXZXZA", i,
                                              class_name)}
    return {"size": values["size"], "align": values["align"], "members": members}


def _bytes(members, names):
    covered = set()
    for name in names:
        item = members[name]
        covered.update(range(item["offset"], item["offset"] + item["width"]))
    return covered


def byte_array(member):
    """A char, unsigned char, UnsignedByte or Byte array: untyped storage (a padding carve-out)."""
    tid = member.get("tid") or ""
    if tid.startswith("$$BY"):
        try:
            node = witness.decode_type(tid)
        except Held:
            node = None
        if node and node[0] == "array" and node[2][0] == "basic" and node[2][1] in ("C", "D", "E"):
            return True
        if node:
            return False
    found = re.fullmatch(r"(.+?)\s*(?:\[[^\]]*\])+", member.get("type") or "")
    return bool(found and BYTE_ARRAY_TYPE.fullmatch(found.group(1).strip()))


MAX_VIRTUAL_OVERRIDES = 8
_VOVERRIDE_RE = re.compile(
    r"^virtual\s+(.+?)\s*(\b[A-Za-z_]\w*)\s*\(([^()]*)\)\s*(const)?\s*;$"
)
_VOVERRIDE_CC_RE = re.compile(r"\b(__cdecl|__stdcall|__fastcall)\s*$")
_VOVERRIDE_BAD_RET = re.compile(r"\b(?:virtual|static|inline|__inline|__forceinline|typedef|friend|operator|explicit)\b")


def added_virtual_overrides(before_inv, after_inv):
    """Return newly added virtual declarations if before_inv['virtuals'] is an order-preserving
    subsequence of after_inv['virtuals'] (no removals or reorderings), else None."""
    before_v = before_inv["virtuals"]
    after_v = after_inv["virtuals"]
    if len(after_v) <= len(before_v):
        return None
    added = []
    bi = 0
    for stmt in after_v:
        if bi < len(before_v) and stmt == before_v[bi]:
            bi += 1
        else:
            added.append(stmt)
    if bi != len(before_v) or not added or len(added) > MAX_VIRTUAL_OVERRIDES:
        return None
    return added


def parse_virtual_override(statement):
    """Parse a plain non-pure, non-inline virtual override into (ret, cc, name, params, cv) or None."""
    if any(tok in statement for tok in ("{", "}", "=", "~", "...", "operator", "throw")):
        return None
    m = _VOVERRIDE_RE.match(statement)
    if not m:
        return None
    ret, name, params, cv = m.group(1).strip(), m.group(2), m.group(3).strip(), (m.group(4) or "").strip()
    cc = ""
    cc_m = _VOVERRIDE_CC_RE.search(ret)
    if cc_m:
        cc = cc_m.group(1)
        ret = ret[:cc_m.start()].strip()
    if not ret or _VOVERRIDE_BAD_RET.search(ret) or re.search(r"\b(?:__cdecl|__stdcall|__fastcall)\b", ret):
        return None
    return ret, cc, name, params, cv


def vslot_probe(header_bytes, header, class_name, parsed_overrides):
    """Build (friended_header, probe_source) that takes &Class::method with exact PMF type for each override.
    VC7.1 emits identical function bytes and a ??_9 vcall-thunk relocation on base and head iff every override
    binds to the exact same existing base virtual slot and this-adjustment."""
    inv = inventory(header_bytes, class_name)
    tag = witness.tag(header, class_name, "vslot")
    helper = f"__bfme_vslot_{tag}"
    text = header_bytes.decode("ascii")
    friended = befriend(text, [inv["open"], *inv["chain"]], helper)
    include = header.removeprefix("include/")
    lines = [f"struct {helper};", f'#include "{include}"', f"struct {helper} {{"]
    keepers = []
    for i, (ret, cc, name, params, cv) in enumerate(parsed_overrides):
        cc_sp = f"{cc} " if cc else ""
        cv_sp = f" {cv}" if cv else ""
        pmf = f"{ret} ({cc_sp}{class_name}::**out)({params}){cv_sp}"
        pmf_t = f"{ret} ({cc_sp}{class_name}::**)({params}){cv_sp}"
        lines.append(f"    static void v{i}({pmf}) {{ *out = &{class_name}::{name}; }}")
        keepers.append(f"void (*__bfme_vslot_keep_{tag}_{i})({pmf_t}) = &{helper}::v{i};")
    lines.append("};")
    lines.extend(keepers)
    return friended.encode("ascii"), ("\n".join(lines) + "\n").encode("ascii")


def measure_vslots(obj, header, class_name, count):
    """Extract (body_bytes, relocs) for each v<i> probe function from the compiled COFF object."""
    _, symbols, _ = witness._coff(obj)
    helper = f"__bfme_vslot_{witness.tag(header, class_name, 'vslot')}"
    out = []
    for i in range(count):
        prefix = f"?v{i}@{helper}@@"
        matches = [s[1] for s in symbols if s[1].startswith(prefix) and s[3] > 0]
        if len(matches) != 1:
            raise Held(f"Virtual slot probe v{i} for {class_name} did not emit a unique definition.")
        out.append(witness.function(obj, matches[0]))
    return out


def verify_vslots(before_slots, after_slots):
    """True iff every override binds to the exact same VC7.1 ??_9 vcall thunk and bytes on both sides."""
    if not before_slots or len(before_slots) != len(after_slots):
        return False
    for (b_body, b_rels), (a_body, a_rels) in zip(before_slots, after_slots):
        if b_body != a_body or b_rels != a_rels:
            return False
        vcalls = [name for _, _, name in b_rels if name.startswith("??_9")]
        if len(vcalls) != 1:
            return False
    return True


def _interval(member):
    return member["offset"], member["offset"] + member["width"]


def atoms(header, class_name, before_inv, before, after_inv, after, *, verified_overrides=False):
    """The layout record's body for the layout join: {"complete", "compatible_shape", "atoms"}."""
    def atom(kind, identity, old, new):
        return {"header": header, "qualified_class": class_name, "kind": kind, "identity": identity,
                "before": old, "after": new}
    changed_other = sorted(set(before_inv["other"]) ^ set(after_inv["other"]))
    risky = [s for s in changed_other if _layout_risk(s, class_name)]
    if risky:
        raise Held(f"{class_name}: a changed statement this check cannot read may change layout: {risky[0][:80]}")
    out = []
    if before_inv["bases"] != after_inv["bases"]:
        out.append(atom("base", class_name, before_inv["bases"], after_inv["bases"]))
    if before_inv["virtuals"] != after_inv["virtuals"]:
        same_shape = (before_inv["bases"] == after_inv["bases"]
                      and (before["size"], before["align"]) == (after["size"], after["align"]))
        if not (verified_overrides and same_shape):
            out.append(atom("slot", class_name, len(before_inv["virtuals"]), len(after_inv["virtuals"])))
    if (before["size"], before["align"]) != (after["size"], after["align"]):
        out.append(atom("size", class_name, {"size": before["size"], "align": before["align"]},
                        {"size": after["size"], "align": after["align"]}))
    old, new = before["members"], after["members"]
    for name in sorted(set(old) & set(new)):
        if (old[name]["offset"], old[name]["width"]) != (new[name]["offset"], new[name]["width"]):
            out.append(atom("member", name, old[name], new[name]))
        elif old[name].get("tid") != new[name].get("tid"):
            out.append(atom("retype", name, old[name], new[name]))
    removed, added = sorted(set(old) - set(new)), sorted(set(new) - set(old))
    if removed or added:
        same_bytes = (_bytes(old, removed) == _bytes(new, added)
                      and (before["size"], before["align"]) == (after["size"], after["align"]))
        if same_bytes:
            # Pair exact equal-interval renames one to one; whatever is left is a split or a merge, which only a
            # byte array may take part in (typed splits and merges are ambiguous).
            pairs, rest_old, rest_new = [], [], list(added)
            for name in removed:
                same = [other for other in rest_new if _interval(new[other]) == _interval(old[name])]
                if len(same) == 1:
                    pairs.append((name, same[0]))
                    rest_new.remove(same[0])
                else:
                    rest_old.append(name)
            for name in rest_old:
                if not byte_array(old[name]):
                    raise Held(f"{class_name}: the typed member {name} is split or merged; held for review.")
            for name in rest_new:
                overlapped = [o for o in rest_old if set(range(*_interval(new[name]))) &
                              set(range(*_interval(old[o])))]
                if not overlapped:
                    raise Held(f"{class_name}: {name} takes bytes no removed member covered.")
            for old_name, new_name in pairs:
                if old[old_name].get("tid") != new[new_name].get("tid"):
                    out.append(atom("retype", new_name, dict(old[old_name], name=old_name), new[new_name]))
        else:
            if removed:
                raise Held(f"{class_name}: {removed[0]} was removed and its storage is not covered by renamed or "
                           "split members; that needs the declaration rules (H4), not a layout witness.")
            for name in added:
                out.append(atom("member", name, None, new[name]))
    return {"complete": True, "compatible_shape": not out, "atoms": out}


def hex_offset(name):
    """The offset a 0x-hex offset-shaped name states, else None."""
    if not OFFSET_SHAPED.match(name):
        return None
    found = HEX_NAME.search(name)
    return int(found.group(1), 16) if found else None


def typed_offset_member(name, member):
    return bool(OFFSET_SHAPED.match(name)) and not byte_array(member)


def safe_off(header, class_name, before, after, table):
    """Offset and width honesty for one measured class. table maps (qualified class, name) to (offset, width) from
    the base tree's config/member_names.tsv. Returns a list of held reasons (empty when every check passes):

      1. every head member listed in the table has SAFE_OFF == table offset and sizeof == table width (table names
         the class does not declare are skipped), and every typed offset-shaped member that leaves the class is
         replaced by exactly one member over exactly its bytes, which the table names or which is itself a 0x-hex
         offset-shaped name;
      2. every added or changed 0x-hex offset-shaped member has SAFE_OFF == the offset its name states;
      3. a new member that is not offset-shaped and overlaps a typed offset-shaped member of the base class is
         refused unless it is that member's one table-backed exact replacement (a union alias always holds)."""
    held = []
    old, new = before["members"], after["members"]
    for name, member in sorted(new.items()):
        row = table.get((class_name, name))
        if row and (member["offset"], member["width"]) != tuple(row):
            held.append(f"{class_name}::{name} measures offset {member['offset']} width {member['width']}; "
                        f"the member-name table says {row[0]} and {row[1]}.")
        stated = hex_offset(name)
        changed = name not in old or (old[name]["offset"], old[name]["width"], old[name].get("tid")) != \
            (member["offset"], member["width"], member.get("tid"))
        if stated is not None and changed and member["offset"] != stated:
            held.append(f"{class_name}::{name} measures offset {member['offset']:#x}, not the {stated:#x} its "
                        "name states.")
    replacements = {}
    for name, member in sorted(old.items()):
        if name in new or not typed_offset_member(name, member):
            continue
        span = _interval(member)
        same = [other for other, item in new.items() if _interval(item) == span and other not in old]
        overlapping = [other for other, item in new.items()
                       if set(range(*_interval(item))) & set(range(*span)) and other not in same]
        if len(same) != 1 or overlapping:
            held.append(f"{class_name}::{name} leaves the class without one exact replacement over its bytes.")
            continue
        successor = same[0]
        stated = hex_offset(successor)
        if (class_name, successor) not in table and stated is None:
            held.append(f"{class_name}::{name} is renamed to {successor} without a member-name table row.")
            continue
        exiting = hex_offset(name)
        row = table.get((class_name, successor))
        if row and exiting is not None and row[0] != exiting:
            held.append(f"{class_name}::{successor}: the table offset {row[0]:#x} differs from {name}.")
            continue
        replacements[successor] = name
    for name, member in sorted(new.items()):
        if name in old or OFFSET_SHAPED.match(name):
            continue
        span = set(range(*_interval(member)))
        for other, item in old.items():
            if not typed_offset_member(other, item) or not span & set(range(*_interval(item))):
                continue
            if other in new or replacements.get(name) != other:
                held.append(f"{class_name}::{name} overlaps the typed offset member {other}; a union alias or an "
                            "unpaired rename is held.")
                break
    return held


def read_table(data):
    """{(qualified class, derived name): (offset, width)} from config/member_names.tsv bytes
    (declaring_qualified_class, derived_name, offset, width, source_kind, locator). Raises Held for a malformed,
    duplicate or ambiguous table."""
    if data is None:
        return {}
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Held("config/member_names.tsv is not UTF-8.") from None
    out, names = {}, {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.split("\t")
        if fields[0] == "declaring_qualified_class":
            continue
        if len(fields) != 6:
            raise Held(f"config/member_names.tsv line {number} does not have 6 fields.")
        owner, name, offset, width = fields[:4]
        try:
            offset_value = int(offset, 16) if offset.lower().startswith("0x") else int(offset)
            width_value = int(width, 16) if width.lower().startswith("0x") else int(width)
        except ValueError:
            raise Held(f"config/member_names.tsv line {number} has an unreadable offset or width.") from None
        if not witness.QUALIFIED_CLASS.fullmatch(owner) or not witness.IDENT.fullmatch(name) or width_value <= 0 \
                or offset_value < 0:
            raise Held(f"config/member_names.tsv line {number} is malformed.")
        if (owner, name) in out or (owner, offset_value) in names:
            raise Held(f"config/member_names.tsv names {owner}::{name} or its offset twice.")
        out[(owner, name)] = (offset_value, width_value)
        names[(owner, offset_value)] = name
    return out
