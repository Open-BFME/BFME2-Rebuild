"""Create an atomic, revision-bound search index. This is never verifier input."""
from collections import Counter, OrderedDict, defaultdict, deque
from functools import cache
import hashlib
import io
from itertools import islice
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from msvc_symbol import MSVC_OPERATORS, mangled_name as _mangled_name, parse_symbol

VERSION = 5
LIMIT = 128 * 1024**2
MAX_SOURCE_FILE = 1024**2
MAX_RESULTS = 100
DONOR_WORKLIST = "worklist/unwritten_with_zero_hour_counterpart.tsv"
ANCHOR = re.compile(rb"^\s*//\s*FUNCTION:\s+BFME2\s+0x([\da-f]{1,8})\b", re.I)
METHOD = re.compile(rb"\b([a-zA-Z_]\w{1,120})\s*\(")
TYPE = re.compile(rb"\b(?:class|struct|union|enum)\s+([a-zA-Z_]\w{1,120})")
WORD = re.compile(r"[A-Za-z_]\w*(?:::[~\w]+)*", re.ASCII)
IDENT = re.compile(r"[A-Za-z_]\w*", re.ASCII)
QUAL_IDENT = re.compile(r"~?[A-Za-z_]\w*", re.ASCII)
OPERATOR_SUFFIX = (
    r"operator(?:\s+(?:new|delete)(?:\[\])?"
    r"|\s*(?:\(\)|\[\]|->\*|->|<<=|>>=|<<|>>|<=|>=|==|!=|&&|\|\||\+\+|--|[+\-*/%^&|~!=<>,]))"
)
LABEL_NAME = re.compile(
    rf"(?<![\w:~])(?:::)?((?:[A-Za-z_]\w*::)*(?:{OPERATOR_SUFFIX}|~?[A-Za-z_]\w*))\s*$",
    re.ASCII,
)
STOP = {"public", "private", "protected", "void", "__thiscall", "__cdecl", "__stdcall",
        "virtual", "class", "struct", "static", "if", "for", "while", "return", "sizeof",
        "switch", "case", "else", "int", "unsigned", "bool", "const", "float", "long"}

TABLE_SCHEMA = """
CREATE TABLE metadata(record TEXT NOT NULL);
CREATE TABLE prepared(rva INTEGER PRIMARY KEY, payload BLOB NOT NULL);
CREATE TABLE functions(rva INTEGER PRIMARY KEY, role TEXT, name TEXT, size INTEGER, owner TEXT,
                       tu TEXT, line INTEGER, tier TEXT, confidence TEXT, evidence TEXT,
                       status TEXT, percent REAL, proven INTEGER, verified INTEGER);
CREATE TABLE function_ranges(lo INTEGER, hi INTEGER, rva INTEGER,
                             PRIMARY KEY(lo,rva)) WITHOUT ROWID;
CREATE TABLE names(name TEXT, rva INTEGER, label TEXT, PRIMARY KEY(name,rva)) WITHOUT ROWID;
CREATE TABLE alias_search(rva INTEGER, name TEXT, search TEXT, PRIMARY KEY(rva,name)) WITHOUT ROWID;
CREATE TABLE tokens(token TEXT, rva INTEGER, PRIMARY KEY(token,rva)) WITHOUT ROWID;
CREATE TABLE sources(path TEXT PRIMARY KEY, filename TEXT, sha TEXT) WITHOUT ROWID;
CREATE TABLE source_paths(suffix TEXT, path TEXT, is_tu INTEGER, PRIMARY KEY(suffix,path)) WITHOUT ROWID;
CREATE TABLE mentions(word TEXT, path TEXT, line INTEGER, PRIMARY KEY(word,path,line)) WITHOUT ROWID;
CREATE TABLE includes(target TEXT, path TEXT, PRIMARY KEY(target,path)) WITHOUT ROWID;
CREATE TABLE ambiguous_includes(target TEXT, path TEXT, PRIMARY KEY(target,path)) WITHOUT ROWID;
CREATE TABLE impact(target TEXT PRIMARY KEY, count INTEGER, units TEXT) WITHOUT ROWID;
CREATE TABLE donors(rva INTEGER, path TEXT, line INTEGER, name TEXT, kind TEXT);
CREATE TABLE declarations(path TEXT, line INTEGER, name TEXT, kind TEXT);
CREATE TABLE search_keys(domain TEXT, word TEXT, subject INTEGER,
                         PRIMARY KEY(domain,word,subject)) WITHOUT ROWID;
"""

INDEX_SCHEMA = """
CREATE INDEX by_donor ON donors(rva,path,line,name,kind);
CREATE INDEX by_declaration ON declarations(path,line,name,kind);
CREATE INDEX by_includer ON includes(path,target);
CREATE INDEX ambiguous_by_includer ON ambiguous_includes(path,target);
CREATE INDEX aliases ON names(rva,name);
CREATE INDEX by_file ON sources(filename);
CREATE INDEX unit_paths ON source_paths(suffix,path) WHERE is_tu=1;
CREATE INDEX by_tu ON functions(tu,role,rva);
CREATE INDEX pending ON functions(tu,role,rva) WHERE status<>'MATCH';
CREATE INDEX by_status ON functions(status,size DESC,rva);
"""

SCHEMA = TABLE_SCHEMA + INDEX_SCHEMA


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def _invalid_number(token):
    raise ValueError(f"invalid JSON number {token!r}")


def document(data):
    value = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_keys,
                       parse_constant=_invalid_number)
    require(isinstance(value, dict), "expected a JSON object")
    return value


def ledger_index(ledger):
    from expected_rows import ledger_index as _ledger_index
    return _ledger_index(ledger)


def authoritative_units(repository, main):
    managed = str(ROOT / "ci/managed-state")
    if managed not in sys.path:
        sys.path.insert(0, managed)
    from state_snapshot import authoritative_units as _fn
    return _fn(repository, main)


def load(path, limit):
    managed = str(ROOT / "ci/managed-state")
    if managed not in sys.path:
        sys.path.insert(0, managed)
    from state_snapshot import load as _fn
    return _fn(path, limit)


def _unit_status(item):
    managed = str(ROOT / "ci/managed-state")
    if managed not in sys.path:
        sys.path.insert(0, managed)
    from state_snapshot import unit_status as _fn
    return _fn(item)


def is_tu(path):
    return path.startswith("src/") and path.lower().endswith((".c", ".cpp"))


@cache
def _include_parser():
    for rel in ("ci/managed-check", "ci/managed-nt2"):
        directory = str(ROOT / rel)
        if directory not in sys.path:
            sys.path.insert(0, directory)
    from source_includes import _includes
    return _includes


def read_blobs(git, oids, limit):
    """Yield (size, data) per object ID, batched when the reader supports it."""
    if hasattr(git, "blobs"):
        return git.blobs(oids, limit)
    return (git.read_blob(oid, limit) for oid in oids)


def literal_includes_bytes(raw):
    """Read literal include operands, with None for a computed operand."""
    require(len(raw) <= MAX_SOURCE_FILE, "Decoded artifact exceeds its size limit.")
    return _include_parser()(raw)


_OPAQUE_NON_TYPE_KEYWORDS = frozenset({
    "alignas", "alignof", "and", "and_eq", "asm", "auto", "bitand", "bitor",
    "break", "case", "catch", "class", "compl", "const_cast", "constexpr",
    "continue", "decltype", "default", "delete", "do", "dynamic_cast", "else",
    "enum", "explicit", "export", "extern", "false", "for", "friend", "goto",
    "if", "inline", "mutable", "namespace", "new", "noexcept", "not", "not_eq",
    "nullptr", "operator", "or", "or_eq", "private", "protected", "public",
    "register", "reinterpret_cast", "return", "sizeof", "static", "static_assert",
    "static_cast", "struct", "switch", "template", "this", "throw", "true", "try",
    "typedef", "typeid", "typename", "union", "using", "virtual", "while", "xor",
    "xor_eq", "__asm", "__declspec", "__try", "__except", "__finally", "__leave",
})
_OPAQUE_MEMBER_SPECIFIERS = frozenset({"inline", "virtual", "explicit", "static", "__inline", "__forceinline"})
_OPAQUE_CALL_CONVS = frozenset({"__cdecl", "__stdcall", "__fastcall", "__thiscall"})
_OPAQUE_NON_STATIC_SUFFIX = frozenset({"const", "volatile", "&", "&&", "override", "final"})
_OPAQUE_DEFAULT_FORBIDDEN = frozenset({
    ";", "{", "}", "=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=",
    "++", "--", "...", "#", "##", "return", "if", "else", "for", "while", "do",
    "switch", "case", "break", "continue", "goto", "try", "catch", "throw",
    "typedef", "namespace", "class", "struct", "union", "enum", "public",
    "private", "protected", "friend", "using", "template", "virtual", "inline",
    "explicit",
})


def _build_operator_tokens():
    table = {}
    for name in MSVC_OPERATORS.values():
        rest = name[len("operator"):]
        if rest == " new":
            table[("new",)] = name
        elif rest == " new[]":
            table[("new", "[", "]")] = name
        elif rest == " delete":
            table[("delete",)] = name
        elif rest == " delete[]":
            table[("delete", "[", "]")] = name
        elif rest == "()":
            table[("(", ")")] = name
        elif rest == "[]":
            table[("[", "]")] = name
        else:
            table[(rest,)] = name
    return table


_OPERATOR_TOKENS = _build_operator_tokens()


@cache
def _header_lexer():
    for rel in ("tools/gates", "ci/managed-nt2/engine/gen"):
        full = str(ROOT / rel)
        if full not in sys.path:
            sys.path.insert(0, full)
    from cpp import Source, matching
    from definitions import CLASS_HEAD, LINKAGE, NAMESPACE
    import header_lexical_inventory as hli
    from header_removal import NAME
    return hli, Source, matching, CLASS_HEAD, LINKAGE, NAMESPACE, NAME


def _header_inventory():
    return _header_lexer()[0].inventory


def _strict_plain_type(values, hli):
    if not hli.plain_type(values):
        return False
    if any(v in _OPAQUE_NON_TYPE_KEYWORDS for v in values):
        return False
    if values[0] in ("*", "&", "&&", ",", ">", ">>") or values[-1] in ("::", "<", ","):
        return False
    if not any(IDENT.fullmatch(v) and v not in ("const", "volatile") for v in values):
        return False
    depth = 0
    for i, v in enumerate(values):
        if v == "::":
            if i + 1 >= len(values) or not IDENT.fullmatch(values[i + 1]):
                return False
            if i > 0 and values[i - 1] in hli.SPECIFIERS:
                return False
        elif v in hli.TEMPLATES:
            depth += hli.TEMPLATES[v]
            if depth < 0:
                return False
        elif v == "," and depth == 0:
            return False
    return depth == 0


def _strict_param_type(values, hli):
    if not _strict_plain_type(values, hli):
        return None
    base = hli.parameter_type(values)
    if base is None or not _strict_plain_type(base, hli):
        return None
    return base


def _default_expr_valid(tokens):
    if not tokens:
        return False
    has_value = False
    for t in tokens:
        if not t or t in _OPAQUE_DEFAULT_FORBIDDEN or t.startswith("(("):
            return False
        if (IDENT.fullmatch(t) or t[0].isdigit() or t[0] in ('"', "'", ".")
                or (len(t) >= 2 and t[0] in ("L", "u", "U") and t[1] in ('"', "'"))
                or t.startswith(('u8"', "u8'"))):
            has_value = True
    return has_value


def _split_opaque_params(values, hli):
    """Split a balanced parameter list with optional default arguments."""
    if not values:
        return [], False
    pairs = {"(": ")", "[": "]", "{": "}"}
    closers = {")", "]", "}"}
    stack = []
    tdepth = 0
    start = 0
    params = []
    for i, v in enumerate(values):
        if stack:
            if v == stack[-1]:
                stack.pop()
            elif v in pairs:
                stack.append(pairs[v])
            elif v in closers:
                return None, False
        else:
            if v in pairs:
                stack.append(pairs[v])
            elif v in closers:
                return None, False
            elif v in hli.TEMPLATES:
                tdepth += hli.TEMPLATES[v]
                if tdepth < 0:
                    return None, False
            elif v == "," and tdepth == 0:
                if start == i:
                    return None, False
                params.append(values[start:i])
                start = i + 1
    if stack or tdepth != 0 or start == len(values):
        return None, False
    params.append(values[start:])

    has_default = False
    for p in params:
        eq = None
        st = []
        td = 0
        for i, v in enumerate(p):
            if st:
                if v == st[-1]:
                    st.pop()
                elif v in pairs:
                    st.append(pairs[v])
            else:
                if v in pairs:
                    st.append(pairs[v])
                elif v in hli.TEMPLATES:
                    td += hli.TEMPLATES[v]
                elif v == "=" and td == 0:
                    eq = i
                    break
        if eq is not None:
            has_default = True
            lhs, rhs = p[:eq], p[eq + 1:]
            base = _strict_param_type(lhs, hli)
            if base is None or base == ("void",) or not _default_expr_valid(rhs):
                return None, False
        else:
            if has_default:
                return None, False
            base = _strict_param_type(p, hli)
            if base is None or (base == ("void",) and len(params) > 1):
                return None, False
    return params, has_default


def _opaque_member_candidate(item, type_guards, hli, matching):
    """Extract a clearly identified class-scope operator or default-arg candidate."""
    if not item.owner:
        return None
    scope = item.owner[0]
    guards_for_scope = type_guards.get(scope)
    if not guards_for_scope:
        return None
    item_guard = item.owner[1:]
    if not any(item_guard[:len(g)] == g for g in guards_for_scope):
        return None
    toks = item.tokens
    if not toks or toks[0] in hli.OPAQUE_HEAD or toks[0].startswith("(("):
        return None

    head = toks
    has_body = False
    if toks[-1] == "}":
        i = 0
        brace = None
        while i < len(toks):
            t = toks[i]
            if t in ("(", "["):
                close = matching(toks, i)
                if close is None:
                    return None
                i = close + 1
                continue
            if t == "{":
                brace = i
                break
            i += 1
        if brace is None or matching(toks, brace) != len(toks) - 1:
            return None
        head = toks[:brace]
        has_body = True
    if not head or ";" in head or "{" in head or "}" in head or "(" not in head:
        return None

    first_paren = head.index("(")
    if "operator" in head[:first_paren]:
        op_idx = head.index("operator")
        if op_idx >= 1 and head[op_idx - 1] == "::":
            return None
        op_name = after_op = None
        for length in (3, 2, 1):
            seq = head[op_idx + 1:op_idx + 1 + length]
            if seq in _OPERATOR_TOKENS:
                op_name = _OPERATOR_TOKENS[seq]
                after_op = op_idx + 1 + length
                break
        if op_name is None or after_op >= len(head) or head[after_op] != "(":
            return None
        left = after_op
        right = matching(head, left)
        if right is None:
            return None
        raw_prefix = head[:op_idx]
        has_static = "static" in raw_prefix
        if (has_static and "virtual" in raw_prefix) or "explicit" in raw_prefix:
            return None
        prefix = tuple(w for w in raw_prefix if w not in _OPAQUE_MEMBER_SPECIFIERS and w not in _OPAQUE_CALL_CONVS)
        if not _strict_plain_type(prefix, hli):
            return None
        suffix = head[right + 1:]
        if not has_body and suffix[-2:] == ("=", "0"):
            if has_static:
                return None
            suffix = suffix[:-2]
        if any(t not in hli.CALL_SUFFIX for t in suffix):
            return None
        if has_static and any(t in _OPAQUE_NON_STATIC_SUFFIX for t in suffix):
            return None
        params, _ = _split_opaque_params(head[left + 1:right], hli)
        if params is None:
            return None
        return f"{scope}::{op_name}", "opaque-operator"

    left = first_paren
    right = matching(head, left)
    if left == 0 or right is None or not IDENT.fullmatch(head[left - 1]):
        return None
    leaf_tok = head[left - 1]
    if leaf_tok in _OPAQUE_NON_TYPE_KEYWORDS or leaf_tok in hli.SPECIFIERS:
        return None
    if left >= 2 and head[left - 2] in ("::", "~"):
        return None
    raw_prefix = head[:left - 1]
    has_static = "static" in raw_prefix
    if has_static and "virtual" in raw_prefix:
        return None
    prefix = tuple(w for w in raw_prefix if w not in _OPAQUE_MEMBER_SPECIFIERS and w not in _OPAQUE_CALL_CONVS)
    scope_leaf = scope.rsplit("::", 1)[-1]
    is_ctor = leaf_tok == scope_leaf and not prefix and not has_static and "virtual" not in raw_prefix
    if not is_ctor:
        if "explicit" in raw_prefix or not _strict_plain_type(prefix, hli):
            return None
    suffix = head[right + 1:]
    if not has_body and suffix[-2:] == ("=", "0"):
        if has_static or is_ctor:
            return None
        suffix = suffix[:-2]
    if ":" in suffix:
        split = suffix.index(":")
        if not is_ctor or not has_body or not hli.constructor_initializers(suffix[split + 1:]):
            return None
        suffix = suffix[:split]
    if any(t not in hli.CALL_SUFFIX for t in suffix):
        return None
    if (has_static or is_ctor) and any(t in _OPAQUE_NON_STATIC_SUFFIX for t in suffix):
        return None
    params, has_default = _split_opaque_params(head[left + 1:right], hli)
    if params is None or not has_default:
        return None
    return f"{scope}::{leaf_tok}", "opaque-function"


def _verified_class_member_spans(text, hli, Source, matching, CLASS_HEAD, LINKAGE, NAMESPACE, NAME):
    """Collect exact (class_scope, line, tokens) spans cleanly terminated inside class bodies."""
    source = Source(text)
    omitted = {i for start, end in source.directives() for i in range(start, end)}
    tokens = tuple(tok for idx, tok in enumerate(source.tokens) if idx not in omitted)
    values = tuple(tok.value for tok in tokens)
    spans = Counter()

    def walk(owner, start, stop, is_class=False):
        cursor = start
        while cursor < stop:
            tok = values[cursor]
            if cursor == start and is_class and tok in hli.ACCESS and values[cursor + 1:cursor + 2] == (":",):
                cursor = start = cursor + 2
                continue
            if tok in ("(", "[", "{"):
                close = matching(values, cursor)
                if close is None or close >= stop:
                    return
                if tok == "{":
                    head = values[start:cursor]
                    spelling = " ".join(head)
                    ns = NAMESPACE.fullmatch(spelling)
                    rt = CLASS_HEAD.fullmatch(spelling)
                    after = close + 1
                    if ns and ns[1]:
                        nested = "".join(ns[1].split())
                        walk((hli.join_name(owner, nested),), cursor + 1, close, False)
                    elif LINKAGE.fullmatch(spelling):
                        walk(owner, cursor + 1, close, is_class)
                    elif rt and not rt["args"] and values[after:after + 1] == (";",):
                        if rt["kind"] != "enum":
                            qualified = hli.join_name(owner, "".join(rt["name"].split()))
                            if NAME.fullmatch(qualified):
                                walk((qualified,), cursor + 1, close, True)
                    elif rt or (head and head[0] == "typedef"):
                        while after < stop and values[after] != ";":
                            after += 1
                        after = min(after + 1, stop)
                    elif is_class and owner:
                        spans[(owner[0], tokens[start].line, values[start:after])] += 1
                    cursor = start = after
                    continue
                cursor = close
            elif tok == ";":
                if is_class and owner and start < cursor:
                    spans[(owner[0], tokens[start].line, values[start:cursor])] += 1
                start = cursor + 1
            cursor += 1

    walk((), 0, len(values), False)
    return spans


def header_declarations(path, text, inventory_fn=None):
    """Return (entries, gate_decl_count, opaque_region_count, opaque_candidate_count).

    Combines gate lexical declarations with strictly vetted class-scope opaque
    search candidates (default arguments and operators) from header.unknown.
    """
    hli, Source, matching, CLASS_HEAD, LINKAGE, NAMESPACE, NAME = _header_lexer()
    header = (inventory_fn or hli.inventory)(path, text)
    decls = []
    type_guards = {}
    for site in header.declarations:
        identity, guard = json.loads(site.identity)
        kind = identity[0]
        decls.append((site.line, site.qualified, kind))
        if kind == "type":
            type_guards.setdefault(site.qualified, []).append(
                tuple(repr(tuple(g)) for g in guard)
            )
    candidates = []
    if type_guards and header.unknown:
        for item in header.unknown:
            parsed = _opaque_member_candidate(item, type_guards, hli, matching)
            if parsed is not None:
                candidates.append((item, parsed[0], parsed[1]))
    opaque_candidates = 0
    if candidates:
        valid = _verified_class_member_spans(
            text, hli, Source, matching, CLASS_HEAD, LINKAGE, NAMESPACE, NAME
        )
        for item, qualified, kind in candidates:
            span = (item.owner[0], item.line, item.tokens)
            if valid[span] > 0:
                valid[span] -= 1
                decls.append((item.line, qualified, kind))
                opaque_candidates += 1
    decls.sort()
    return decls, len(header.declarations), len(header.unknown), opaque_candidates


def resolve(repo, rev):
    from tools.gates.git_objects import Git
    return Git(repo).run("rev-parse", "--verify", "--end-of-options",
                         rev + "^{commit}").decode("ascii").strip()


def read(git, entry, limit=LIMIT):
    require(entry.regular, "expected a regular tracked file")
    _, contents = git.read_blob(entry.oid, limit)
    require(contents is not None, "oversize Git blob")
    return contents


def bind_measurements(repo, rev, path, checker, owned):
    if path is None:
        require(checker is None, "--checker requires --state")
        return {}
    require(checker and re.fullmatch(r"[0-9a-f]{64}", checker),
            "pin the expected --checker SHA-256 for the supplied measurements")
    state = load(path, LIMIT)
    require(type(state) is dict and type(state.get("schema")) is int and state["schema"] == 1
            and state.get("sha") == rev and state.get("checker") == checker
            and isinstance(state.get("tus"), dict), "stale or incompatible snapshot")
    require(set(state["tus"]) == set(authoritative_units(repo, rev)), "incomplete TU inventory")
    measured = {}
    for path, item in state["tus"].items():
        unit = _unit_status(item)
        proven = set(unit["proven"])
        if unit["verified"]:
            # unit_status restricts proof to MATCH rows in this same unit.
            require(not unit["gate_sha256"] and proven and proven == unit["rows"].keys(),
                    f"contradictory object status for {path}")
        for addr, (status, percent) in unit["rows"].items():
            rva = int(addr, 16)
            require(owned.get(rva) == path and rva not in measured, f"unexpected owner for {addr}")
            require(status != "MATCH" or percent == 100, f"inconsistent percentage for {addr}")
            measured[rva] = status, percent, addr in proven, unit["verified"]
    require(measured.keys() == owned.keys(), "incomplete owned-row coverage")
    return measured


def add_keys(db, domain, name, subject):
    """Index each scope suffix, including the leaf. A subject is a row id or an RVA."""
    parts = name.casefold().split("::")
    db.executemany("INSERT OR IGNORE INTO search_keys VALUES (?,?,?)",
                   ((domain, "::".join(parts[i:]), subject) for i in range(len(parts))))


def source_sites(path, body, *, anchors_only=False):
    """Keep physical line numbers and mention tokenization identical on refresh."""
    anchors, mentions = [], []
    anchor_match = ANCHOR.match
    if anchors_only:
        if b"//" in body:
            for number, line in enumerate(body.splitlines(), 1):
                if b"//" in line:
                    match = anchor_match(line)
                    if match:
                        anchors.append((int(match[1], 16), number))
        return anchors, mentions
    method_findall = METHOD.findall
    type_findall = TYPE.findall
    stop = STOP
    fold_cache = {}
    has_slash = b"//" in body
    for number, line in enumerate(body.splitlines(), 1):
        if has_slash and b"//" in line:
            match = anchor_match(line)
            if match:
                anchors.append((int(match[1], 16), number))
            line = line.partition(b"//")[0]
        if not line:
            continue
        tokens = None
        if b"(" in line:
            found = method_findall(line)
            if found:
                tokens = set(found)
        if b"class" in line or b"struct" in line or b"union" in line or b"enum" in line:
            found = type_findall(line)
            if found:
                if tokens is None:
                    tokens = set(found)
                else:
                    tokens.update(found)
        if tokens:
            for token in tokens:
                word = fold_cache.get(token)
                if word is None:
                    word = token.decode("ascii").lower()
                    fold_cache[token] = word
                if word not in stop:
                    mentions.append((word, path, number))
    return anchors, mentions


def include_targets(name, lookup):
    """Resolve the same conservative suffixes in memory or in source_paths."""
    pieces = name.split("/")
    key = "/".join(p for p in pieces if p not in {"", ".", ".."})
    targets = lookup(key) or set()
    if ".." in pieces:
        targets = targets | (lookup(pieces[-1]) or set())
    return targets


def _parse_source_chunk(chunk):
    inventory = None
    out = []
    for path, body in chunk:
        decls = None
        counts = None
        if not path.lower().endswith((".cpp", ".c")):
            if inventory is None:
                inventory = _header_inventory()
            # Gate lexical subset plus explicitly opaque class search candidates
            # vetted from header.unknown. Calls, comments and unresolved syntax
            # must not be promoted from text mentions to declarations.
            text = body.decode("utf-8-sig", "replace").replace("\r\n", "\n")
            decls, gate_decls, unknown_count, opaque_cands = header_declarations(path, text, inventory)
            counts = (gate_decls, unknown_count, opaque_cands)
        incs = literal_includes_bytes(body)
        sites, mentions = source_sites(path, body)
        out.append((path, decls, counts, incs, sites, mentions))
    return out


def _parse_workers():
    # Spawn and forkserver re-import the caller. An interactive or stdin
    # invocation has no module file, so use the same parser in this process.
    main = getattr(sys.modules.get("__main__"), "__file__", None)
    if not main or main.startswith("<"):
        return 1
    try:
        cpus = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        cpus = os.cpu_count() or 1
    return min(12, cpus)


def index_sources(db, git, files):
    """Use the checker's conservative include parser. Mentions are search hints."""
    anchors, aliases, reverse = {}, defaultdict(set), defaultdict(set)
    coverage = {"headers": 0, "declarations": 0, "opaque_regions": 0, "opaque_candidates": 0}
    items = list(files.items())
    for _, entry in items:
        require(entry.regular, "expected a regular tracked file")

    for path, _ in items:
        pieces = path.casefold().split("/")
        for i in range(len(pieces)):
            aliases["/".join(pieces[i:])].add(path)
    source_path_rows = sorted(
        (key, path, is_tu(path))
        for key, group in aliases.items()
        for path in group
    )
    db.executemany("INSERT INTO source_paths VALUES (?,?,?)", source_path_rows)
    source_rows = sorted((path, Path(path).name.casefold(), entry.oid) for path, entry in items)
    db.executemany("INSERT INTO sources VALUES (?,?,?)", source_rows)

    raw_blobs = read_blobs(git, (entry.oid for _, entry in items), 4 * 1024**2)
    pairs = []
    for (path, _), (_, body) in zip(items, raw_blobs, strict=True):
        require(body is not None, "oversize Git blob")
        pairs.append((path, body))

    parsed = None
    workers = _parse_workers()
    if len(pairs) >= 256 and workers > 1:
        try:
            from concurrent.futures import ProcessPoolExecutor
            from concurrent.futures.process import BrokenProcessPool
            n_chunks = workers * 4
            chunks = [pairs[i::n_chunks] for i in range(n_chunks)]
            with ProcessPoolExecutor(max_workers=workers) as executor:
                chunk_results = list(executor.map(_parse_source_chunk, chunks))
            parsed = [chunk_results[idx % n_chunks][idx // n_chunks] for idx in range(len(pairs))]
        except (OSError, BrokenProcessPool):
            parsed = None
    if parsed is None:
        parsed = _parse_source_chunk(pairs)

    next_decl_id = db.execute("SELECT coalesce(max(rowid), 0) FROM declarations").fetchone()[0] + 1
    decl_rows = []
    decl_keys = []
    ambiguous_rows = set()
    all_mentions = []

    for path, decls, counts, incs, sites, mentions in parsed:
        if decls is not None:
            gate_decls, unknown_count, opaque_cands = counts
            coverage["headers"] += 1
            coverage["declarations"] += gate_decls
            coverage["opaque_regions"] += unknown_count
            coverage["opaque_candidates"] += opaque_cands
            for line, qualified, kind in decls:
                rowid = next_decl_id
                next_decl_id += 1
                decl_rows.append((rowid, path, line, qualified, kind))
                parts = qualified.casefold().split("::")
                if len(parts) == 1:
                    decl_keys.append(("decl", parts[0], rowid))
                else:
                    for i in range(len(parts)):
                        decl_keys.append(("decl", "::".join(parts[i:]), rowid))
        for name in incs:
            if name is None:
                reverse["*"].add(path)
                continue
            targets = include_targets(name, aliases.get)
            if len(targets) > 1:
                for target in targets:
                    ambiguous_rows.add((target, path))
            for target in targets:
                reverse[target].add(path)
        for rva, number in sites:
            anchors[path, rva] = number
        if mentions:
            all_mentions.extend(mentions)

    if decl_rows:
        db.executemany("INSERT INTO declarations(rowid,path,line,name,kind) VALUES (?,?,?,?,?)", decl_rows)
    if decl_keys:
        db.executemany("INSERT OR IGNORE INTO search_keys VALUES (?,?,?)", sorted(set(decl_keys)))
    if ambiguous_rows:
        db.executemany("INSERT OR IGNORE INTO ambiguous_includes VALUES (?,?)", sorted(ambiguous_rows))
    if all_mentions:
        db.executemany("INSERT OR IGNORE INTO mentions VALUES (?,?,?)", sorted(set(all_mentions)))
    include_rows = sorted((k, path) for k, group in reverse.items() for path in group)
    if include_rows:
        db.executemany("INSERT INTO includes VALUES (?,?)", include_rows)
    index_impact(db, reverse, files, is_tu)
    return anchors, coverage


def index_impact(db, reverse, files, is_unit):
    db.executemany("INSERT INTO impact VALUES (?,?,?)", impact_rows(reverse, files, is_unit))


def impact_rows(reverse, files, is_unit, targets=None):
    """Propagate TU bitsets once, including cycles and computed includes."""
    units = sorted(p for p in files if is_unit(p))
    masks = defaultdict(int, {p: 1 << i for i, p in enumerate(units)})
    parents = defaultdict(set)
    for target, paths in reverse.items():
        for path in paths:
            parents[path].add(target)
    queue = deque(units)
    while queue:
        child = queue.popleft()
        for parent in parents[child]:
            union = masks[parent] | masks[child]
            if union != masks[parent]:
                masks[parent] = union
                queue.append(parent)
    star = masks["*"]
    for path in sorted(files if targets is None else targets):
        bits = masks[path] | star
        total = bits.bit_count()
        result = []
        # Only the ordered sample is exposed. Avoid decoding thousands of
        # paths per request for widely included headers.
        while bits and len(result) < MAX_RESULTS:
            lowest = bits & -bits
            result.append(units[lowest.bit_length() - 1])
            bits ^= lowest
        yield path, total, json.dumps(result)


def _ends_with_operator(text):
    stripped = text.rstrip()
    return stripped.endswith("operator") and (
        len(stripped) == 8 or not (stripped[-9].isalnum() or stripped[-9] == "_"))


def _is_operator_lt(text, pos):
    return _ends_with_operator(text[:pos]) or (pos > 0 and text[pos - 1] == "<" and _ends_with_operator(text[:pos - 1]))


def _strip_templates(text):
    """Drop balanced <...> template argument lists without touching operator< or ->."""
    out = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "<" and not _is_operator_lt(text, i):
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if text[j] == "<":
                    depth += 1
                elif text[j] == ">":
                    depth -= 1
                j += 1
            if depth == 0:
                i = j
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _param_split(label):
    """Find the outer parameter '(' outside template arguments, keeping operator() intact."""
    depth = 0
    i, n = 0, len(label)
    while i < n:
        ch = label[i]
        if ch == "<" and not _is_operator_lt(label, i):
            depth += 1
        elif ch == ">" and depth > 0:
            depth -= 1
        elif ch == "(" and depth == 0:
            if label[i:i + 2] == "()" and _ends_with_operator(label[:i]):
                i += 2
                continue
            pdepth = 1
            j = i + 1
            while j < n and pdepth > 0:
                if label[j] == "(":
                    pdepth += 1
                elif label[j] == ")":
                    pdepth -= 1
                j += 1
            inner = label[i + 1:j - 1] if pdepth == 0 else ""
            return label[:i], inner
        i += 1
    return None, ""


def _label_name(label):
    if not label:
        return ""
    head, inner = _param_split(label)
    if head is not None:
        cleaned = _strip_templates(head)
        match = LABEL_NAME.search(cleaned)
        if match and match[1] not in STOP:
            name = re.sub(r"\s+", " ", match[1])
            return re.sub(r"\boperator\s+(?!(?:new|delete)\b)", "operator", name)
        # Function-pointer return type: void (__cdecl * __thiscall Foo::getFn(int))(float)
        if inner and "(" in inner:
            return _label_name(inner)
        return ""
    cleaned = _strip_templates(label).strip()
    if cleaned.startswith("::"):
        cleaned = cleaned[2:]
    if (WORD.fullmatch(cleaned) or QUAL_IDENT.fullmatch(cleaned)) and cleaned not in STOP:
        return cleaned
    return ""


def _symbol_identities(spelling, label):
    """Return (declaration_name, searchable_names) without guessing on unsupported syntax."""
    parsed = parse_symbol(spelling)
    if parsed is not None:
        return parsed.decl_name, parsed.search_names
    bare = spelling[2:] if spelling.startswith("::") else spelling
    if (WORD.fullmatch(bare) or QUAL_IDENT.fullmatch(bare)) and bare not in STOP:
        return bare, (bare,)
    decl = _label_name(label)
    return decl, (decl,) if decl else ()


def symbol_name(spelling, label):
    """Best simple function name, excluding types mentioned in a signature."""
    return _symbol_identities(spelling, label)[0]


def symbol_search_names(spelling, label):
    """All verified `name:` search identities for a ledger symbol."""
    return _symbol_identities(spelling, label)[1]


def search_words(spelling, label, qualified=None):
    result = set()
    findall = WORD.findall
    if spelling:
        for token in findall(spelling):
            low = token.lower()
            result.add(low)
            if "::" in low:
                result.update(low.split("::"))
    if label:
        for token in findall(label):
            low = token.lower()
            result.add(low)
            if "::" in low:
                result.update(low.split("::"))
    if qualified is None:
        qualified = symbol_name(spelling, label)
    if qualified:
        low_q = qualified.lower()
        if "::" not in low_q:
            result.add(low_q)
        else:
            parts = low_q.split("::")
            for i in range(len(parts)):
                result.add("::".join(parts[i:]))
    return result - STOP


def function_ranges(rows):
    """Split at every start and exclusive end, retaining all roles, including folds."""
    ends = defaultdict(list)
    for start, row in rows.items():
        ends[min(start + row["size"], 1 << 32)].append(start)
    active = OrderedDict()
    lo = 0
    for hi in sorted(rows.keys() | ends.keys()):
        # Starts enter in ascending order. Show an exact start first and keep
        # one extra hit for truncation, even under arbitrarily deep overlap.
        for start in islice(reversed(active), MAX_RESULTS + 1):
            yield lo, hi, start
        for start in ends.get(hi, ()):
            del active[start]
        if hi in rows:
            active[hi] = None
        lo = hi


def _append_name_keys(key_rows, search_names, address):
    for qualified in search_names:
        low_q = qualified.casefold()
        if "::" not in low_q:
            key_rows.append(("name", low_q, address))
        else:
            parts = low_q.split("::")
            for i in range(len(parts)):
                key_rows.append(("name", "::".join(parts[i:]), address))


def insert_rows(db, rows, owners, anchors, labels, measured):
    name_rows, alias_rows, key_rows, token_rows, func_rows = [], [], [], [], []
    default_measured = (None, None, None, None)
    stop = STOP
    for address, row in rows.items():
        owner = row.get("object")
        path = owners.get(owner)
        name = row.get("name") or ""
        accepted = row["accepted_names"]
        if not accepted:
            if name:
                label = labels.get(name, "")
                name_rows.append((name, address, label))
                if not label and name.isascii() and name.isidentifier():
                    low = name.lower()
                    if name not in stop:
                        key_rows.append(("name", low, address))
                    if low not in stop:
                        token_rows.append((low, address))
                else:
                    qualified, search_names = _symbol_identities(name, label)
                    if search_names:
                        _append_name_keys(key_rows, search_names, address)
                    for w in search_words(name, label, qualified):
                        token_rows.append((w, address))
        else:
            symbols = set(accepted)
            if name:
                symbols.add(name)
            words = set()
            for symbol in symbols:
                label = labels.get(symbol, "")
                name_rows.append((symbol, address, label))
                qualified, search_names = _symbol_identities(symbol, label)
                if search_names:
                    _append_name_keys(key_rows, search_names, address)
                if symbol != name:
                    folded = "\n".join(q.casefold() for q in search_names)
                    alias_rows.append((address, symbol, folded))
                words.update(search_words(symbol, label, qualified))
            for w in words:
                token_rows.append((w, address))
        func_rows.append((address, row["role"], name, row["size"], owner, path, anchors.get((path, address)),
                          row.get("seed_tier"), row.get("confidence"), row.get("name_evidence"),
                          *measured.get(address, default_measured)))
    if name_rows:
        name_rows.sort()
        db.executemany("INSERT INTO names VALUES (?,?,?)", name_rows)
    if alias_rows:
        alias_rows.sort()
        db.executemany("INSERT INTO alias_search VALUES (?,?,?)", alias_rows)
    if key_rows:
        db.executemany("INSERT OR IGNORE INTO search_keys VALUES (?,?,?)", sorted(set(key_rows)))
    if token_rows:
        token_rows.sort()
        db.executemany("INSERT INTO tokens VALUES (?,?)", token_rows)
    if func_rows:
        func_rows.sort()
        db.executemany("INSERT INTO functions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", func_rows)
    db.executemany("INSERT INTO function_ranges VALUES (?,?,?)", function_ranges(rows))


def index_donors(db, git, entry, known):
    if entry is None:
        return 0
    import csv
    next_id = db.execute("SELECT coalesce(max(rowid), 0) FROM donors").fetchone()[0] + 1
    donor_rows = []
    key_rows = []
    content = io.StringIO(read(git, entry).decode("utf-8-sig"))
    for row in csv.DictReader((s for s in content if not s.startswith("#")), delimiter="\t"):
        path = row["zero_hour_file"]
        if path.startswith("reference/") and path in known and row["zero_hour_line"].isdigit():
            rowid = next_id
            next_id += 1
            fn_name = row["zero_hour_function"]
            donor_rows.append((rowid, int(row["rva"], 16), path, int(row["zero_hour_line"]),
                               fn_name, row["reference_kind"]))
            parts = fn_name.casefold().split("::")
            for i in range(len(parts)):
                key_rows.append(("zh", "::".join(parts[i:]), rowid))
    if donor_rows:
        db.executemany("INSERT INTO donors(rowid,rva,path,line,name,kind) VALUES (?,?,?,?,?,?)", donor_rows)
        db.executemany("INSERT OR IGNORE INTO search_keys VALUES (?,?,?)", sorted(set(key_rows)))
    return len(donor_rows)


def populate(db, repo, rev, state, checker, objects, references, prepare):
    from tools.gates.git_objects import Git
    with Git(repo) as git:
        files = dict(git.tree(rev, "src", "include", "reference", "config", "worklist"))
        meta = {"schema": VERSION, "revision": rev, "tree": git.tree_oid(rev),
                "checker": checker, "hosted_verified": False}
        blob = read(git, files["config/map.json"])
        meta["map_sha256"] = hashlib.sha256(blob).hexdigest()
        ledger = document(blob)
        del blob
        rows = ledger_index(ledger)["rows"]
        owners = {o["object_id"]: o.get("tu") for o in ledger["objects"]}
        owned = {a: owners[r["object"]] for a, r in rows.items()
                 if r["role"] == "owned" and owners.get(r.get("object"))}
        measured = bind_measurements(repo, rev, state, checker, owned)
        meta.update(rows=len(rows), assigned=len(owned), measured=len(measured))
        db.executescript(TABLE_SCHEMA)
        sources = {p: e for p, e in files.items() if p.startswith(("src/", "include/"))
                   and p.lower().endswith((".cpp", ".c", ".h", ".hpp", ".hh", ".inl", ".inc", ".tbl"))}
        anchors, meta["header_inventory"] = index_sources(db, git, sources)
        labels = document(read(git, files["config/demangled.json"]))
        insert_rows(db, rows, owners, anchors, labels, measured)
        meta["donor_hints"] = index_donors(db, git, files.get(DONOR_WORKLIST), files)
        db.executescript(INDEX_SCHEMA)
        if references:
            import reference_index
            symbols = document(read(git, files["config/symbols.json"]))
            require(ledger["snapshot"] == symbols["map_snapshot"], "different map snapshots")
            meta["references"] = reference_index.build(db, repo, rev, ledger=ledger, symbols=symbols)
        if objects:
            import link_index
            meta["link"] = link_index.build(db, repo, rev, objects)
        if prepare:
            from navigate import render_owned
            meta["prepared"] = render_owned(db, meta)
        db.execute("INSERT INTO metadata VALUES (?)", (json.dumps(meta, sort_keys=True),))
        return meta


def create(repo, target, rev, *, state=None, checker=None, objects=None, references=True, prepare=True):
    """Keep the last usable DB if building a newer version fails."""
    import tempfile
    rev = resolve(repo, rev)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or target.is_symlink():
        require(target.is_file() and not target.is_symlink(), "invalid destination")
        # Never replace an unrelated file, even if it happens to be a SQLite database.
        with target.open("rb") as src:
            require(src.read(16) == b"SQLite format 3\0" and
                    int.from_bytes(src.read(56)[-4:], "big") == 0x42464D45,
                    "destination is not a navigator index")
    fd, name = tempfile.mkstemp(prefix=".building-", dir=target.parent)
    os.close(fd)
    try:
        db = sqlite3.connect(name)
        try:
            db.executescript(
                "PRAGMA application_id=0x42464D45;"
                "PRAGMA temp_store=MEMORY;"
                "PRAGMA synchronous=OFF;"
                "PRAGMA journal_mode=MEMORY;"
                "PRAGMA locking_mode=EXCLUSIVE;"
                "PRAGMA cache_size=-131072;"
            )
            with db:
                meta = populate(db, repo, rev, state, checker, objects, references, prepare)
            require(db.execute("PRAGMA quick_check").fetchone() == ("ok",), "inconsistent index")
        finally:
            db.close()
        os.replace(name, target)
        return meta
    finally:
        Path(name).unlink(missing_ok=True)
