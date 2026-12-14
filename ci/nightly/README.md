# Nightly build and compare

Every night answers one question: **how much of the rebuilt source can replace the original program while the game
plays exactly as the original does?** It runs in three parts.

1. **Compile** (`.github/workflows/nightly.yml`, every night, 16 parallel jobs on the compiler image
   `boat-small/from=bfme2-compiler-v1`). Every `.c` and `.cpp` file under `src/` at the main commit is compiled with
   the same sealed compiler and judged with the same comparison as a pull request. A file whose functions all match
   the original is a candidate. Each job has a 40-minute deadline and records its machine's CPU count, model, busy
   and hypervisor-taken (steal) time, so a slow night shows whether a machine was slow or starved. The full source
   projection the compiler receives is built once per job, not once per batch of 8 files. The sealed compiler takes
   one request at a time, and each batch logs its compiler and comparison seconds. The three ledger files under
   `config/` (about 160 MB) are written once per job into a read-only folder and hard-linked into every batch, and
   the judge reads and checks them once per job (`compile_main.share_config`); `shard.json` counts both under
   `config`. Each `judge.jsonl` row also keeps the judge's percent and proof fields, and `shard.json` the checker,
   which the state parity check (`ci/state/parity.py compare-nightly`) compares with the `state` branch.

   **Hybrid link from public inputs** (same workflow, one standard runner, after the compile jobs). Links the same
   hybrid image as part 2 with no game file: the compile shards, the public link base (release
   `hybrid-link-ref-a4df5d39b2`, downloaded without a token, its archive SHA-256 pinned in `hybrid_link.py` and every
   file checked against its own `MANIFEST.sha256`) and the verified VC++ 7.1 `link.exe` under Wine
   (`local.py link`, see [LOCAL.md](LOCAL.md)). The result is published every night as `hybrid_link` in
   `latest.json` and as a row of the summary: `linked` (an image, 0 unresolved, 0 duplicate names, 0 blocking size
   findings), `refused` (the plan, the link or the size check stopped: a link regression, with the reason) or
   `not measured` (a download did not arrive, a compile shard is missing, or `link.exe` did not run to a verdict).
   It never changes the night's result or an alarm, and the image itself is not uploaded. The job makes a new
   32-bit Wine prefix (`wineboot -i`, no Mono or Gecko) and hands it to `local.py link --wine-prefix`; a refused
   link (`local.py link` exits 1) is recorded as `refused`, never as `not measured`. A `linked` record always
   states its substituted files, candidate files and functions as whole numbers.
2. **Link, check and play** (a separate private repository, two hours later, one machine that holds the game). The link
   planner starts from the original program's own object files and substitutes every candidate file it can link
   safely. It links that image without forcing unresolved names, checks the size of every data object, and plays
   five fixed games under Wine. Each game records a checksum of the whole game state every 25 frames:
   | Test | What must happen |
   | --- | --- |
   | Udun, seed 1, to frame 1000 | all 40 checksums equal the original's |
   | the same with a deliberate change at frame 500 | the comparison must notice it at frame 500 (negative control) |
   | Fords of Isen II, seed 2, to frame 1000 | all 40 checksums equal |
   | Udun, seed 1, to frame 5000 | all 200 checksums equal |
   | save at frame 600, load, play on | outcome pass, at least 6 checksums before the save and 20 after the load, all equal |

   In every test the game must also exit with code 0 and leave an exit record: a run whose checksums all held but
   which crashed while shutting down counts as a crash.

3. **Publish the game result** (`nightly.yml` again, two hours after part 2, only when the repository variable
   `BFME_NIGHTLY_GAME_REPO` names the private repository). Reads the game run's result file from that repository with
   one read-only token and publishes it here, replacing the compile result for the same commit and keeping that
   run's linking figure. A run that played also writes `game/latest.json` on the `nightly` branch, which the
   compile run never touches, so the last game result and its date stay visible between game runs. When no fresh game
   result is there to publish, this part raises the `Nightly build did not produce a checked image` alarm with the
   reason.

Parts 1 and 3 write `nightly.json` and a readable summary to the `nightly` branch. Failures open or update one issue
per kind of failure; a clean night closes it. Run by hand: **Actions → Nightly build and compare → Run workflow** on
`main` (tick `fold_game_result` for part 3).

## Where the result is

- `git show origin/nightly:latest.json` (and `history/<date>-<commit>.json`, `SUMMARY.md`)
- the compile run's summary page and its `nightly-result-a<attempt>` artifact (90 days)
- issues titled `Alarm: Nightly build did not produce a checked image`, `Alarm: Nightly game run crashed or
  stopped early`, `Alarm: Nightly game state differs from the original`, `Alarm: Nightly comparison missed a
  deliberate change`

## `nightly.json` (schema `bfme2-nightly/1`)

| Field | Meaning |
| --- | --- |
| `headline` | one sentence, for example `compiles (3253 of 3253 files compile, 407 match completely); game run not live yet` |
| `sha`, `date`, `run_url` | main commit built, UTC date, the public compile run |
| `result` | `pass` (everything ran and held), `fail`, or `partial` (compiled; the game run is not live or has not run yet) |
| `stages` | `compile` and `link_and_play`: the job results, `runs separately` or `not live` |
| `compile` | files, compiled, compile_errors, fully_matching, shards, slowest/fastest shard seconds, `per_shard` machine facts |
| `provided_required_symbols` | the Linking figure the card shows, `[provided, total]` (see "Linking" below); `null` when not measured |
| `linking_unit` | `names` (names our written code refers to) or `functions` (functions of the whole original program) |
| `link_census` | Counts of objects, needed and covered names, missing kinds, duplicates, `program_functions`, `revision`, `names_sha256`, `resolution` and optional `sidecar` digests |
| `files_substituted`, `functions` | rebuilt files and their functions in the linked image |
| `plan`, `link`, `size_check` | planner counts, link result (image, unresolved, duplicates), blocking size findings |
| `starts`, `menu`, `skirmish`, `save_load`, `simulation_equal`, `control_caught` | `true`, `false` or `null` (not run) |
| `equal_frames`, `frames` | checksum frames equal in total; per test first differing frame |
| `tests` | per test: status `pass`, `differs`, `crash` or `control-blind`, frames compared and equal, a sentence |
| `image_sha256`, `image_manifest_sha256` | the linked image and the private image's manifest |
| `timings` | stage seconds, wall minutes and runner minutes per stage |

A `partial` night is not a failure: everything that ran passed, and the game run has not reported. `starts` and
`menu` are both shown by the first game reaching its first recorded frame: the test tool reaches a skirmish only
through the main menu.

## Linking

Linking counts the distinct names (functions and data) that the rebuilt source files refer to, and a name counts as
provided when one of our compiled files, or one of the standard and import libraries the original program also links,
defines it. It is measured in the publish step of every compile run by `link_census.py`, from that run's own objects
and the list of names those libraries define (`link-names/library-names.txt`). This is a static count.
Even 100% name coverage can coexist with duplicate strong definitions, a different definition selected by the
linker, an ABI mismatch or a program that fails to start. New code can increase the number of required names.

`BFME_LINKING_HEADLINE` selects required names by default. With `program` it selects the proportion of
distinct owned function addresses in `config/map.json` for which the compiled files define at least one
accepted name. Both pairs appear in `link_census` in the nightly result. `linking_unit` identifies the
displayed pair. The nightly branch also publishes `link-missing.tsv` with distinct referring object counts
and one example source per missing name, in descending order of that count.

### Interpreting static providers

The published name count retains the planner's existing rules for aliases and weak defaults. For example,
when one object declares an undefined name and a different object supplies a weak default for that name,
the planner can still count the former as missing. The inventory marks this as `weak-default-elsewhere`.
`duplicates` comes from the planner and includes strong definitions alongside common storage. It is a
diagnostic count. For each needed name, `resolution.by_status` records one of the following.

| Status | Meaning |
| --- | --- |
| `missing` | At least one referring object still needs a definition under the planner's rules. |
| `multiply_defined` | Multiple strong definitions, strong plus COMDAT, or conflicting sizes with SAME_SIZE or EXACT_MATCH. |
| `ambiguous` | The planner cannot settle the mix of kinds, size or selection, or verify identical contents for EXACT_MATCH. This includes strong plus common, for which the planner prefers strong. |
| `strong`, `common`, `comdat` | A single strong definition, common storage alone, or compatible COMDAT metadata. |
| `library` | Only the library name list contains this definition. |
| `alias`, `weak_default` | No direct definition. The planner uses an alternate name or a weak reference, which may have no default. |

`resolution.pair` includes strong, common, comdat and library candidates. It measures metadata compatibility.
Equal sizes cannot prove equal bodies. For multiple candidates the planner holds the first strong definition
in object-name order, otherwise the first candidate in that order. Adding a file can move that choice
even if the actual link would select the same definition. Use a link map to establish a selected provider.

### Comparing two builds

The nightly job retains the compressed provider inventory as the `nightly-link-providers-a<attempt>`
workflow artifact for 14 days. It contains one row per compiled object (path and SHA-256) and one per
required name (distinct callers, providers, selection, held or unique candidate, alternate names).
Library-only entries retain just the caller count. Keep the artifact with its measured revision. Compare
its header and record digests to the corresponding `link_census.sidecar` fields in the published result.
These hashes detect changed files. They cannot authenticate an untrusted producer.

To reproduce on a checkout with the compiled shard directories, supply the full commit and its names file.
`--check-source-set` compares the judged paths to that commit's complete source tree. A missing shard, compile
error, duplicate unit, mismatched object receipt, wrong revision or source set stops publication of a fresh
figure. The card identifies a carried figure by its earlier date and revision.

```sh
python3 -B ci/nightly/link_census.py SHARDS --revision "$(git rev-parse HEAD)" --check-source-set \
  --names ci/nightly/link-names/library-names.txt --map config/map.json --out link.json \
  --sidecar NEW.jsonl.gz --missing-out missing.tsv
python3 -B ci/nightly/link_census.py delta OLD.jsonl.gz NEW.jsonl.gz --out delta.json
```

The second command compares two inventories after validating both (schema, digests, object set, unique sorted names, indexes in
range, and records whose status, providers, chosen or held provider and alternate names agree; any defect refuses
the comparison). It refuses two different names files unless `--allow-names-change`. It reports the missing names
ranked by callers in each revision, new direct candidates, indirect or conflicting providers, names no longer needed, providers that moved to another
source file or to or from a library, new `multiply_defined` or `ambiguous` names, and status transitions.

## Why a pull request cannot reach the game

The game's files may not be published, so the machine image that holds them must never serve a job that someone
outside the project can write. A workflow file cannot promise that by itself: anyone can open a pull request that
adds a workflow, and on Boat a job asks for a machine image only by naming it in `runs-on`. Boat looks the name up
among the saved images of the Boat organization that the repository's GitHub account is connected to; it has no
setting that limits an image to one repository, workflow, branch or event. So the protection is where the image
lives, not what our files say:

1. The game image is saved in a **separate Boat organization** that is connected only to a separate **private**
   repository. This repository's connection cannot see it: a job here that names it is refused before any machine
   starts ("a `from=` snapshot that does not exist"). One deliberate probe from this repository shows that refusal.
2. No file in this repository names a machine image that holds game files. The compile image holds the compiler and
   public headers only.
3. The private repository's workflow runs only on its own schedule or by hand, reads this repository's public
   compile results, and writes its result to its own branch. It holds no credential for this repository.
4. This repository reads that result with one token that can only read the private repository, used only by a
   scheduled or hand-started job on `main` (pull requests from forks never receive secrets). Only this repository's
   own workflows write here.
5. What is published passes `ci/nightly/scrub.py` twice (on the game machine and again here): paths are cut to their
   last part and anything the public-text check flags is removed. It never publishes an image, an object, a log or
   a checksum value.

## What stays private

The original program's object files, the game's assets, the Wine prefixes and the original's checksum records live
only on the private image. The compile stage handles only public source and its own objects.

## Files

`compile_main.py` and `plan_shards.py` (part 1), `link_play.py`, `play.sh`, `regset.py`, `checks.py`, `planner/`
(part 2, run by the private repository from this repository's code), `result.py`, `publish_branch.py`, `alarms.py`,
`scrub.py` (all), `fold_in.py` (part 3), `link_census.py` and `link-names/` (Linking). Image layout: [IMAGE.md](IMAGE.md). Origin of the planner files: [PROVENANCE.md](PROVENANCE.md).
Tests: `python3 -B -m unittest discover -s ci/nightly/tests`.

The delta lists newly missing names separately, including new demands. An absent previous status means the name was not needed. A changed provider set can also appear under new_conflicts even when its conflict type stayed the same. A local count without a revision is ineligible for publication.
