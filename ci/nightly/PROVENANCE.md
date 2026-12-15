# Where the nightly's files come from

`planner/` is the project's link planner, copied from the tool that builds the hybrid image by hand, at the version
whose SHA-256 values `planner/PROVENANCE.json` lists. It was copied mechanically, with no change to its logic:

1. a fixed list of text replacements: file locations become the `NIGHTLY_*` environment settings that
   `link_play.py` sets, and environment switch names get the `NIGHTLY_` prefix;
2. every comment removed and every docstring replaced by a neutral one;
3. a check that the program text after step 2 parses to exactly the same syntax tree as after step 1.

`planner/PROVENANCE.json` lists, for each file, the SHA-256 of the original and of the copy and the number of step 1
replacements. Step 1 also renames one column header of the size check's report. One change was made after the
copy, and `PROVENANCE.json` names it (`local_edit`): `hybrid.py` reads the link base's index through the new
`refindex.py` (data-only `index.json`, checked field by field and against the base's manifest; the legacy pickle only
with `NIGHTLY_INDEX_PICKLE=1`) instead of unpickling `index.pkl`. The index it returns is the same object. A second
`local_edit` lets `inputs/rebinds.json` cover names the base leaves unresolved (those the diagnostic stub object
traps): such an entry becomes a name bridge to its target, and the stub object is linked from a copy in which those
names are local, so the bridge resolves them instead of the trap. A third `local_edit` checks every name bridge with
the new `abi.py` before making it: a bridge whose two names disagree on the argument bytes a `__thiscall` or
`__stdcall` callee pops leaves the caller's stack off by the difference (the first hybrid image crashed in
`GameLogic::update` that way, at logic frame 6: `Object::getProductionUpdateInterface(bool)` had been bridged by its
spelling to the no-argument overload). A bridge by address (two names of one original address) or by a
`rebinds.json` entry is refused only on a proven difference; a bridge by spelling alone needs both signatures read
and equal in convention, argument bytes and return kind. Refused bridges are listed in `stage2.json` under
`linkable.bridges_refused_abi`, and the name is then left unresolved, so the planner keeps the original's object for
the files that call it. The modules are:

| File | Role |
| --- | --- |
| `hybrid.py` | the planner: substitutes rebuilt files into the original program's link, bridges names, links |
| `resolve.py` | static symbol resolution over the ordered object list |
| `coffsym.py` | reads COFF objects and archives |
| `refindex.py` | (new) reads, checks and builds the base's `index.json` and `MANIFEST.sha256` |
| `abi.py` | (new) reads the calling convention and argument bytes of decorated names, so no bridge unbalances the stack |
| `localize2.py`, `padobj.py` | patch copies of the original's objects (local names, padded data objects) |
| `libguard.py` | keeps rebuilt library and inline copies from replacing the original's |
| `extents.py` | the size check of every data object in the planned link |

A replay of the copied planner against the hand-built inputs of one development commit reproduced the hand-built plan:
the same 366 files, an identical link response file, and byte-identical patched objects. The size check found no
new and no blocking findings, the same verdict as the hand run.

`play.sh` follows the steps of the hand-run game job: per-run copies of the prefix and the small game files,
private display, registry setup by `regset.py` (copied unchanged), then the test tool. `checks.py` compares
checksum records the same way as the hand-run comparison: frames both records hold, equal count, first differing
frame. `link_census.py` runs the same resolution as the hand-run census of the rebuilt objects (the vendored
`resolve.py` and `coffsym.py`), with the libraries given as the list of names they define
(`link-names/library-names.txt`, 12,860 names from the 29 libraries and one helper object that census links). On the
3,253 objects of the development commit that census last measured, it gives the same result: 3,130 names missing and
7 defined twice. The rest of `ci/nightly/` is new.
