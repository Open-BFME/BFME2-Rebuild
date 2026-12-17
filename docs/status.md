# Status in detail

The live figures are on the
[`progress` branch](https://github.com/Open-BFME/BFME2-Rebuild/tree/progress), measured by a workflow
after every change to `main`. This page records one measured revision. The two use different
measures: the progress card's *finished functions* must be matched, proven, in a properly named file
and declared in a real header, so it is lower than the count of functions *credited MATCH* below.

## Counts

These counts come from the published `state` branch record for `main` commit `64f24c204e`
(2026-12-15): 3,241 measured source files. The `state` branch is rewritten after every
change to `main`; read the current figures with `git fetch upstream state` and
`git show upstream/state:index.json`.

Terms ([full definitions](ledger-and-checks.md#read-the-verdict)): an
*owned function* is one the ledger assigns to a source file here; *credited
MATCH* means it compiles to the original bytes; *proven* means its references
(calls, data) were checked too; a *VERIFIED* object is a whole source file
whose object code equals the original's; a *placeholder* name is a stand-in
for an unknown real name ([naming](naming.md)).

| Measure | `main` `64f24c204e` |
| --- | ---: |
| Owned functions in measured files | 41,436 |
| Credited MATCH | 23,342 |
| Credited MATCH with proven references | 19,009 |
| Whole objects VERIFIED | 446 / 3,241 |
| Headers outside `include/Draft/` | 2,198 |

## Known defects (Priority 0, `FIX_KNOWN_DEFECTS`)

These rows are already written but wrong or unproven. Fixing them is the first lane of the
[mission router](../AGENTS.md#mission-router-pick-one-lane-per-pr), ahead of new matches, and lands
on the ordinary lanes today. `python3 tools/local_check/precheck.py --base upstream/main --pick-cleanup`
lists them in this order.

| Verdict | Rows |
| --- | ---: |
| `WRONG_REFERENCE` (compiles to the right bytes, references the wrong target) | 380 |
| `MISNAMED` (the body exists under the wrong name) | 223 |
| `PARTIAL` (a body that does not yet match; lowest score 26.7%) | 105 |
| Credited `MATCH` without proven references | 4,333 |

A nightly `hybrid-link` or lockstep replay regression, when one is reported, comes before all of these.

## Source debt

`tools/gates/debt_inventory.py` measures the debt below from source alone (it never reads
`baseline/game.dat` unless given an explicit path). On the same tree:

| Debt | Count |
| --- | ---: |
| `include/Draft/` headers in use (46 included from `src/` or real headers, 2 only from other Drafts; 6 address-named) | 48 |
| Unused `include/Draft/` headers (deferred maintainer retirements) | 1,864 |
| `FieldParse` entries with a bare non-zero offset | 808 |
| `(Enum)N` casts of an integer literal to a known enum | 709 |
| `ratchets.py` stand-in sites in first-party `src/` (`c_pointer_cast` 3,255, `void_pointer` 2,434) | 7,302 |
| Data members named after an offset (`m_unk0x18` and similar; 2,085 typed, 987 byte arrays) | 3,072 |
| Files that depend on line numbers (`__LINE__`, `#line`) | 3 |

Cleanup of this debt is maintainer `trusted-batch` work proved by whole-object COFF identity
(`precheck.py --cleanup`); agents do not open cleanup pull requests.

## Link and runtime history

The game does not yet build from this source alone. A link of the rebuilt
objects by themselves, at working revision `04194f7449`, still lacked 3,130
symbols; 1,052 of them belong to functions nobody has written yet.

In the project's substitution test of 2026-11-20, an executable used
**366 rebuilt translation units** (6,147 functions) alongside the remaining
engine code from the reference build. Its recorded simulation checksums
agreed with the reference build's on **40 of 40** compared frames to frame
1000 on Udun, **40 of 40** to frame 1000 on Fords of Isen II and **200 of
200** to frame 5000 on Udun, and its save-and-reload run passed. A
deliberately perturbed control run diverged at frame 500, so the comparison
does detect a difference.

## The earlier project

The earlier [Open-BFME-2](https://github.com/Open-BFME/Open-BFME-2) project
reports **100%** code byte matching and measures largely one-function source
files in its published phase-two baseline. Its
[2026-11-09 boot receipt](https://github.com/Open-BFME/Open-BFME-2/blob/master/docs/linking_obstacles/fx-module-class-eager-instances-2026-11-06.md)
records reaching the menu. This repository starts from shared definitions and
groups recovered functions into evidenced translation units: the earlier
project proved per-function byte matching, this one organises the result into
real source files. Its match count
uses the owned-function ledger shown above. The older project's percentage
measures executable code bytes.
