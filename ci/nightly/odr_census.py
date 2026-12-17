"""Whole-tree one-definition census: names defined differently in two files of src/ and include/.

  python3 -B ci/nightly/odr_census.py tree REV [--out CENSUS.json]
  python3 -B ci/nightly/odr_census.py diff BASE HEAD [--out DIFF.json]
  python3 -B ci/nightly/odr_census.py dir ROOT [--out CENSUS.json]

Reads every C++ file (.cpp, .h, .hh, .hpp, .inl) under src/ and include/ of one commit (`tree`, read from Git) or
one directory (`dir`), outside the vendored libraries and src/Code/Tools/ (a separate program). A class, struct,
union or enum defined at namespace scope (and each class nested in one) is recorded under its qualified name with
the token sequence of its definition, comments and preprocessor lines left out. A collision is a name with two
token sequences that differ, coming from two different files: two translation units that include those files then
hold different definitions of one entity, which the one-definition rule forbids. Definitions inside a function, an
initializer or an anonymous namespace have no linkage and are not recorded; identical copies are not collisions.

`tree` writes {schema, revision, files, definitions, collisions: [{name, kind, files: [[path, line, body_sha256]]}]}
and exits 0. `diff` measures both commits and exits 1 when HEAD has a collision BASE does not have, or one whose
set of differing definitions grew; collisions that were already there are reported, never failed again.
"""
import argparse
import collections
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "bfme2-odr-census/1"
DIFF_SCHEMA = "bfme2-odr-diff/1"
EXTENSIONS = (".cpp", ".h", ".hh", ".hpp", ".inl")
ROOTS = ("src/", "include/")
EXCLUDED = ("include/upstream/", "src/gamespy-sdk/", "src/lua-4.0.1/", "src/lua-4.0.1-bfme/", "src/lzhl-1.0/",
            "src/stlport-4.6/", "src/zlib-1.1.4/", "src/Code/Tools/")
KEYWORDS = ("class", "struct", "union", "enum")
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
TOKEN = re.compile(r"""
    (?P<id>[A-Za-z_]\w*)
  | (?P<num>\.?\d(?:[\w.]|[eEpP][+-])*)
  | (?P<str>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
  | (?P<op>::|->\*?|\.\*|<<=?|>>=?|[-+*/%&|^!=<>]=|&&|\|\||\+\+|--|\.\.\.|[{}()\[\];:,.<>?~!=+\-*/%&|^#])
""", re.X)
SPECIFIERS = {"__declspec", "alignas", "__attribute__"}


def in_scope(path):
    """True for a C++ file of the game program under src/ or include/."""
    return (path.startswith(ROOTS) and path.lower().endswith(EXTENSIONS)
            and not any(path.startswith(prefix) for prefix in EXCLUDED))


def strip(text):
    """The text with comments removed, string and character literals kept, preprocessor lines blanked and every
    `#if 0` block dropped. Line numbers are preserved (removed text keeps its newlines)."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            while j > i and text[j - 1] == "\\" and j < n:         # a continued line comment
                k = text.find("\n", j + 1)
                out.append("\n")
                j = n if k < 0 else k
            i = j
        elif c == "/" and text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(" " + "\n" * text.count("\n", i, j))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    lines = "".join(out).split("\n")
    kept, skip, depth, continued = [], 0, 0, False
    for line in lines:
        directive = line.lstrip()
        if continued or directive.startswith("#"):
            continued = line.rstrip().endswith("\\")
            word = directive[1:].strip().split(None, 1) if directive.startswith("#") else []
            head = word[0] if word else ""
            rest = word[1].strip() if len(word) > 1 else ""
            if head in ("if", "ifdef", "ifndef"):
                depth += 1
                if not skip and head == "if" and rest in ("0", "(0)"):
                    skip = depth
            elif head in ("else", "elif") and skip == depth:
                skip = 0
            elif head == "endif":
                if skip == depth:
                    skip = 0
                depth = max(depth - 1, 0)
            kept.append("")
        else:
            kept.append("" if skip else line)
    return "\n".join(kept)


def tokens(text):
    """[(token, line)] of stripped text."""
    out, line, last = [], 1, 0
    for m in TOKEN.finditer(text):
        line += text.count("\n", last, m.start())
        last = m.start()
        out.append((m.group(), line))
    return out


def skip_balanced(toks, i, opening, closing):
    """Index after the token closing the bracket opened at toks[i]."""
    depth = 0
    while i < len(toks):
        t = toks[i][0]
        if t == opening:
            depth += 1
        elif t == closing:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return i


def skip_angles(toks, i):
    """Index after a template argument list opened at toks[i] ('<'); parentheses inside are skipped whole."""
    depth = 0
    while i < len(toks):
        t = toks[i][0]
        if t == "(":
            i = skip_balanced(toks, i, "(", ")")
            continue
        if t == "<":
            depth += 1
        elif t == ">":
            depth -= 1
        elif t == ">>":
            depth -= 2
        elif t in (";", "{", "}"):
            return i
        i += 1
        if depth <= 0:
            return i
    return i


def definitions(text):
    """[(qualified name, kind, line, body)] of every class, struct, union or enum defined at namespace scope or
    nested in such a class. body is the definition's token sequence from its keyword to its closing brace."""
    toks = tokens(strip(text))
    found = []
    scan(toks, 0, len(toks), [], found)
    return found


def scan(toks, i, end, scope, found):
    """Walk toks[i:end] at namespace scope `scope` (or inside the class `scope` names), recording definitions."""
    while i < end:
        t = toks[i][0]
        if t == "template":
            i += 1
            if i < end and toks[i][0] == "<":
                i = skip_angles(toks, i)
            continue
        if t == "namespace":
            j = i + 1
            name = toks[j][0] if j < end and re.match(r"[A-Za-z_]", toks[j][0]) else None
            if name:
                j += 1
            if j < end and toks[j][0] == "{":
                close = skip_balanced(toks, j, "{", "}")
                if name:                                         # an anonymous namespace has no linkage outside
                    scan(toks, j + 1, close - 1, scope + [name], found)
                i = close
                continue
            i = j
            continue
        if t == "extern" and i + 2 < end and toks[i + 1][0].startswith('"') and toks[i + 2][0] == "{":
            close = skip_balanced(toks, i + 2, "{", "}")
            scan(toks, i + 3, close - 1, scope, found)
            i = close
            continue
        if t in KEYWORDS:
            i = definition(toks, i, end, scope, found)
            continue
        if t == "{":
            i = skip_balanced(toks, i, "{", "}")                  # a function body or an initializer
            continue
        if t == "(":
            i = skip_balanced(toks, i, "(", ")")                  # parameters: `enum` or `struct` there declares nothing
            continue
        i += 1
    return i


def definition(toks, i, end, scope, found):
    """Read the class-key or enum at toks[i]; record it when it is a definition. Returns the index to continue at."""
    keyword, line = toks[i]
    start = i
    j = i + 1
    if keyword == "enum" and j < end and toks[j][0] in ("class", "struct"):
        j += 1
    name = []
    while j < end:
        t = toks[j][0]
        if t in SPECIFIERS and j + 1 < end and toks[j + 1][0] == "(":
            j = skip_balanced(toks, j + 1, "(", ")")
            continue
        if re.match(r"[A-Za-z_]", t):
            if name and name[-1] != "::":
                name = []                                         # `class DLLEXPORT Name`: the last word names it
            name.append(t)
            j += 1
            continue
        if t == "::":
            name.append(t)
            j += 1
            continue
        if t == "<" and name:
            k = skip_angles(toks, j)
            name.append(" ".join(x for x, _ in toks[j:k]))
            j = k
            continue
        break
    if j < end and toks[j][0] == ":" and keyword != "enum":
        while j < end and toks[j][0] not in ("{", ";"):
            j = skip_angles(toks, j) if toks[j][0] == "<" else j + 1
    if j >= end or toks[j][0] != "{":
        return max(j, i + 1)
    close = skip_balanced(toks, j, "{", "}")
    body = " ".join(x for x, _ in toks[start:close])
    qualified = "".join(name)
    if not qualified and close < end and toks[close - 1][0] == "}":
        # `typedef struct { ... } Name;`: the typedef name is the class's name for linkage
        if start > 0 and toks[start - 1][0] == "typedef" and close < end and re.match(r"[A-Za-z_]", toks[close][0]):
            qualified = toks[close][0]
            if close + 1 < end and toks[close + 1][0] == ";":
                body = "typedef " + body + " " + qualified
    if qualified:
        full = "::".join(scope + [qualified])
        found.append((full, keyword, line, body))
        if keyword != "enum":
            scan(toks, j + 1, close - 1, scope + [qualified], found)
    return close


def census(files):
    """{schema-less census} from {path: text}: every definition and the collisions among them."""
    defs = collections.defaultdict(list)
    count = 0
    for path in sorted(files):
        for name, kind, line, body in definitions(files[path]):
            count += 1
            defs[name].append((path, line, kind, hashlib.sha256(body.encode()).hexdigest()))
    collisions = []
    for name in sorted(defs):
        rows = defs[name]
        bodies = {b for _, _, _, b in rows}
        if len(bodies) < 2:
            continue
        # two differing definitions from two different files (one file's own #if branches are not a collision)
        if any(p != q and b != c for p, _, _, b in rows for q, _, _, c in rows):
            kinds = sorted({k for _, _, k, _ in rows})
            collisions.append({"name": name, "kind": "/".join(kinds), "definitions": len(bodies),
                               "files": sorted([p, ln, b] for p, ln, _, b in rows)})
    return {"files": len(files), "definitions": count, "collisions": collisions}


def git(*args, data=None):
    return subprocess.run(["git", "--no-replace-objects", *args], input=data, capture_output=True, check=True).stdout


def tree_files(rev):
    """{path: text} of every file in scope at commit `rev`, read with one ls-tree and one cat-file batch."""
    listing = git("ls-tree", "-rz", rev, "--", "src", "include")
    wanted = []
    for entry in listing.rstrip(b"\0").split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode, kind, oid = meta.split()
        name = path.decode("utf-8")
        if kind == b"blob" and mode != b"120000" and in_scope(name):
            wanted.append((name, oid.decode()))
    raw = git("cat-file", "--batch", data="".join(oid + "\n" for _, oid in wanted).encode())
    out, pos = {}, 0
    for name, oid in wanted:
        nl = raw.index(b"\n", pos)
        header = raw[pos:nl].split()
        if header[0].decode() != oid or header[1] != b"blob":
            raise ValueError(f"expected blob {oid} for {name}; found {raw[pos:nl][:80]!r}")
        size = int(header[2])
        out[name] = raw[nl + 1:nl + 1 + size].decode("utf-8", "replace")
        pos = nl + 1 + size + 1
    return out


def dir_files(root):
    root = Path(root)
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_file() and not p.is_symlink() and in_scope(rel):
            out[rel] = p.read_bytes().decode("utf-8", "replace")
    return out


def measure(rev):
    if not HEX40.match(rev):
        rev = git("rev-parse", "--verify", "--end-of-options", rev + "^{commit}").decode().strip()
    return dict(schema=SCHEMA, revision=rev, **census(tree_files(rev)))


def signature(collision):
    return {(p, b) for p, _, b in collision["files"]}


def diff(old, new):
    """Collisions HEAD added (a new name, or more differing definitions or files than BASE had) and those it
    resolved; an unchanged collision is neither."""
    before = {c["name"]: c for c in old["collisions"]}
    after = {c["name"]: c for c in new["collisions"]}
    added, grown, kept = [], [], []
    for name, c in sorted(after.items()):
        if name not in before:
            added.append(c)
        elif signature(c) - signature(before[name]):
            grown.append(c)
        else:
            kept.append(name)
    return {"schema": DIFF_SCHEMA, "base": old["revision"], "head": new["revision"],
            "base_collisions": len(before), "head_collisions": len(after), "new": added, "grown": grown,
            "unchanged": kept, "resolved": sorted(set(before) - set(after))}


def report(c):
    return f"  {c['name']} ({c['kind']}, {c['definitions']} definitions): " + ", ".join(
        f"{p}:{ln}" for p, ln, _ in c["files"])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="odr_census.py")
    sub = ap.add_subparsers(dest="mode", required=True)
    t = sub.add_parser("tree")
    t.add_argument("rev")
    t.add_argument("--out")
    d = sub.add_parser("diff")
    d.add_argument("base")
    d.add_argument("head")
    d.add_argument("--out")
    r = sub.add_parser("dir")
    r.add_argument("root")
    r.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        if a.mode == "tree":
            res = measure(a.rev)
        elif a.mode == "dir":
            res = dict(schema=SCHEMA, revision=None, **census(dir_files(a.root)))
        else:
            res = diff(measure(a.base), measure(a.head))
    except (subprocess.CalledProcessError, ValueError, OSError, IndexError) as e:
        print(f"odr census: expected readable source trees; found {e}", file=sys.stderr)
        return 2
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    if a.mode != "diff":
        print(f"odr census of {res['revision'] or a.root}: {res['files']} files, {res['definitions']} definitions, "
              f"{len(res['collisions'])} names defined differently in two files")
        for c in res["collisions"]:
            print(report(c))
        return 0
    print(f"odr census {res['base'][:12]} -> {res['head'][:12]}: {res['base_collisions']} -> {res['head_collisions']} "
          f"collisions; {len(res['new'])} new, {len(res['grown'])} grown, {len(res['resolved'])} resolved")
    for c in res["new"] + res["grown"]:
        print("::error::" + report(c).strip())
    for name in res["resolved"]:
        print(f"  resolved: {name}")
    return 1 if res["new"] or res["grown"] else 0


if __name__ == "__main__":
    sys.exit(main())
