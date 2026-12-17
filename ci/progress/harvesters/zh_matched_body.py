"""Matched-body Zero Hour token differences: member names for placeholders in byte-matched functions.

For every owned function whose verdict is MATCH, the body written in its owning source file is compared token by
token with the body of the same `Class::method` in the in-repository Zero Hour reference tree (`reference/`, read
only, never compiled). Where the two bodies differ by exactly one token in an otherwise aligned run and the source
token is a `0x`-hex offset-shaped placeholder (`m_unk0x24`) while the reference token is a member name (`m_x`), the
reference name is a candidate for that placeholder's interval (`zh:matched-body`). Bodies that are not unique on
either side (overloads, several definitions) are skipped, and a placeholder that one body aligns with two different
names proposes none. Nothing here reads the retail image or ledger name evidence.
"""
from collections import defaultdict
import difflib
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
from harvesters import placeholder_offset, valid_name  # noqa: E402

REFERENCE = "reference/CnC_Generals_Zero_Hour/GeneralsMD/Code/"
STRIP = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)
DEFINITION = re.compile(r"\b([A-Za-z_]\w*)\s*::\s*(~?[A-Za-z_]\w*)\s*\(([^;{}]*)\)\s*(?:const\s*)?"
                        r"(?::[^;{}]*)?\{")
WORD = re.compile(r"[A-Za-z_]\w*|\S")
MEMBER_NAME = re.compile(r"^m_[A-Za-z]\w*$")


def strip(text):
    return STRIP.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def bodies(text):
    """{(class, method): [body token lists]} of every out-of-class definition in TEXT."""
    s = strip(text)
    found = defaultdict(list)
    for m in DEFINITION.finditer(s):
        start, depth = m.end() - 1, 0
        for k in range(start, len(s)):
            c = s[k]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    found[(m.group(1), m.group(2))].append(WORD.findall(s[start + 1:k]))
                    break
    return found


def demangle(name):
    """(class, method) of `?method@Class@...@@...`, `??0Class@@` or `??1Class@@`, else None."""
    if name.startswith(("??0", "??1")):
        cls = name[3:].split("@", 1)[0]
        return (cls, cls if name[2] == "0" else "~" + cls) if cls else None
    m = re.match(r"^\?([A-Za-z_]\w*)@([A-Za-z_]\w*)@", name)
    return (m.group(2), m.group(1)) if m else None


def reference_index(root):
    index = defaultdict(list)
    base = Path(root) / REFERENCE
    if base.is_dir():
        for path in sorted(base.rglob("*.cpp")):
            for key, found in bodies(path.read_bytes().decode("latin-1")).items():
                index[key].extend(found)
    return index


def differences(ours, theirs):
    """{placeholder: {reference name}} for single-token replacements inside aligned bodies."""
    pairs = defaultdict(set)
    matcher = difflib.SequenceMatcher(None, ours, theirs, autojunk=False)
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "replace" and i2 - i1 == j2 - j1:
            for a, b in zip(ours[i1:i2], theirs[j1:j2]):
                if placeholder_offset(a) is not None and MEMBER_NAME.match(b):
                    pairs[a].add(b)
    return pairs


def candidates(files, root, matched):
    """Candidates from MATCHED [(owning source file, decorated name)], plus counts."""
    wanted = defaultdict(set)
    for tu, name in matched:
        key = demangle(name)
        if key and tu in files and "0x" in files[tu]:
            wanted[tu].add(key)
    reference = reference_index(root) if wanted else {}
    rows, compared = [], 0
    for tu in sorted(wanted):
        ours_all = bodies(files[tu])
        for key in sorted(wanted[tu]):
            ours, theirs = ours_all.get(key, []), reference.get(key, [])
            if len(ours) != 1 or len(theirs) != 1:
                continue
            if not any(placeholder_offset(t) is not None for t in ours[0]):
                continue
            compared += 1
            for placeholder, names in sorted(differences(ours[0], theirs[0]).items()):
                if len(names) != 1 or not valid_name(next(iter(names))):
                    continue
                rows.append({"cls": key[0], "name": next(iter(names)), "offset": placeholder_offset(placeholder),
                             "width": None, "kind": "zh:matched-body",
                             "locator": f"{tu} {key[0]}::{key[1]} {placeholder}"})
    return rows, {"matched_functions": len(matched), "bodies_compared": compared, "candidates": len(rows)}
