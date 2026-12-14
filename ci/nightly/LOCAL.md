# Running the nightly's link and game checks yourself

`local.py` runs the nightly's own stage-2 code (`link_play.stage_link`, `stage_static`, `checks.TESTS`, the vendored
`planner/`) on your machine. Nothing is reimplemented: the same plan, link, size check and checksum comparison.

## Mode A: link a hybrid image (no game files needed)

```sh
python3 tools/local_check/setup_toolchain.py              # once: the verified VC++ 7.1 (link.exe included)
python3 ci/nightly/local.py shards SHARDS                 # last night's public compile shards (gh; ~75 MB)
python3 ci/nightly/local.py link SHARDS REF OUT           # plan, link (no /FORCE), size check, receipt
```

`shards` downloads only each shard's latest attempt (the nightly's own `select_shards.py` rule) into a new or empty
`SHARDS`, and refuses a run missing any shard.

`link` substitutes every fully matching rebuilt file the planner proves safe into the original program's link, links
it with `link.exe` and refuses unless the image exists with 0 unresolved and 0 duplicate names and the size check of
every data object has no blocking finding. Output: `OUT/stage2.json` and `OUT/image/{exit.exe,exit.map,
image_receipt.json}`. `OUT/image/` and `OUT/stage2.json` are removed when `link` starts, before the shards are
even read (so an empty, unreadable or mixed-commit shard set also leaves no image), and the image appears again only after the link, the size
check and the receipt all succeed, as one rename of a staged directory whose receipt was checked against the staged
image's and map's SHA-256 and the commit; a failed link leaves no image for `play`. `OUT/work/base/ref` is reused
only when it points exactly to `REF` (otherwise use a fresh `OUT`), and the work directory's inputs, planner copy
and link outputs are made fresh every run, as is the staged rebuilt-object directory: every object and compile
sidecar comes from this run's shards, never from an earlier link of the same commit. Windows runs link.exe natively behind two `subst` drives (they keep its
paths under 260 characters; a drive another process takes first is skipped, and both are released and checked
released on every exit, Ctrl+C included; each drive is released only if the `subst` table, read just before, still
maps it to our target, so a letter another process has since remapped is left alone with a warning); Linux runs it under Wine (`--wine-prefix`).

`REF` is the link base, 281 MB: the original program's link inputs as compiled object files. They come from the
public Open-BFME-2 project at commit `a4df5d39b28c5d28f74dc53e9d81b8838e043007`:

| `REF/` | made by (in an Open-BFME-2 checkout at that commit) |
| --- | --- |
| `build/match/*.obj` (17,523) | `python3 tools/link_census.py --build` |
| `build/exit_link/` (`exit.rsp`, `retail.def`, `retail_*.obj`, `absolute.obj`, `diagnostic_stubs_main.obj`, `imports/*.lib`) | `python3 tools/exit_link.py --diagnostic` |
| `reverse/{functions,data_rows,exports}.csv`, `reference/open-bfme-1/` | copied from the checkout |
| `index.json`, `MANIFEST.sha256` | `python3 ci/nightly/local.py build-index REF` (below) |

### The index: `index.json`, never a downloaded pickle

The planner needs every `exit.rsp` input's defined and undefined names. `build-index` reads them from `REF`'s own
objects with `planner/coffsym.py` (the nightly image's indexer) and writes `REF/index.json`: plain JSON, schema
`bfme2-link-index` version 1, inputs in link order, deterministic (the same `REF` gives the same bytes). It then
writes `REF/MANIFEST.sha256` (sha256sum format, every file of `REF` except `index.pkl`) and verifies it. The planner
(`planner/refindex.py`) checks every field of `index.json` when it reads it, and when `REF` has a manifest, checks
`index.json` against it first; `link` checks every file of `REF` against the manifest before linking, and refuses
a manifest that does not list every file the link reads (`index.json`, every input it lists, `retail.def`,
`retail_resources.obj`, `reverse/functions.csv` and `reverse/data_rows.csv`, and `exit.rsp`, `base_repairs.rsp` and
the diagnostic stub object when present) (`--no-verify-ref` skips that). On the 2026-12-13 base, the index built from the objects equals the older
`index.pkl` in all 17,554 inputs (434,867 defined names); only the order of each import library's names differs,
which the pickle took from a Python set.

Share a base as `REF` with `index.json` and `MANIFEST.sha256`, and publish the manifest's own SHA-256 beside the
download so the receiver can check it. An older base may carry `index.pkl` instead. Unpickling runs code, so
`index.pkl` is read only from a base you built yourself, and only when you say so: `link --allow-legacy-pkl`
(sets `NIGHTLY_INDEX_PICKLE=1`), with a warning. Better, convert it once: `build-index REF`, or
`build-index REF --from-legacy-pkl` to convert your own pickle as it is. Never download an `index.pkl`.

Planner inputs (`inputs/*.json`, 14 KB: library guard, data twins, pads, rebinds, exclusions) are in
`ci/nightly/inputs/` and replace the image's copies, as `link_play.py` already does.

## Mode B: play the game tests (needs your own BFME II 1.06 install)

```sh
python ci/nightly/local.py play OUT --game-dir "C:\Games\BFME2" --harness OPEN_BFME_2 --records RECORDS [--tests udun,control] [--audio]
```

Runs `checks.TESTS` with Open-BFME-2's `tools/game_smoke.py --real-image`:

| Test | Scenario | Compared |
| --- | --- | --- |
| `udun` | Udun, seed 1, to frame 1000, checksum every 25 frames | 40 frames equal to the original's |
| `control` | the same run with the logic seed changed at frame 500 | must differ first at frame 500 |
| `fords` | Fords of Isen II, seed 2, to frame 1000 | 40 frames equal |
| `long` | Udun, seed 1, to frame 5000 | 200 frames equal |
| `save` | a player skirmish, saved at frame 125 (`--save-frame`), loaded in game at frame 175 (`--load-frame`), played to frame 600 | at least 6 frames before the load and 20 after it equal |

`--tests` takes names from that table; an unknown name, an empty list or an empty entry is refused before anything
runs. `play` exits 0 only when every requested test ran and passed: a test skipped because `udun` failed is
reported `not-run` and fails the run. Each run gets a private copy of the game folder (big archives hard-linked,
never written) and a private harness (its `tools/` copied, so `build/game/`, where game_smoke.py writes its record,
belongs to that run alone; the other folders linked read-only). The record is read by the exact name game_smoke.py
gives it, never by searching a shared folder. Expect several hours for all five.

The game runs muted. Each run's user data goes to its own sandbox profile, `OUT/games/<test>/appdata/My Battle for
Middle-earth II Files/` (game_smoke.py points the game's application-data folder there), and `play` writes that
profile's `Options.ini` before the game starts: game_smoke.py's own fixed options plus `AmbientVolume`,
`MovieVolume`, `MusicVolume`, `SFXVolume` and `VoiceVolume` at `0.000000`, the original's five volume settings.
Your own `%APPDATA%` profile is never written (`play` refuses a sandbox inside it, and game_smoke.py fails a run that
changes it). `--audio` leaves the profile to game_smoke.py, which seeds the same options without the volume lines,
so the game plays at its default volumes. `OUT/play.json` records which (`"audio": "muted"` or `"on"`). Sound never
reaches the game logic: a muted retail Udun run gives the same 40 checksums as an unmuted one.

### The original's records (retail controls)

Every test compares the image with a record of the same scenario on the original program, kept in `RECORDS`
(`udun-1000.json`, `fords-1000.json`, `udun-5000.json`, `reload.json`). A missing record is made first by the same
test with `game_smoke.py --retail`. `--retail` does not run the install's `game.dat`: it runs the harness
checkout's own `baselines/bfme2/workshop-vanilla-1.06/files/game.dat` (game_smoke.py's `build.EXE`). So `play`
first checks that this file's SHA-256 equals this repository's `baseline/game.dat`
(`f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640`), and that the harness is Open-BFME-2
`ef528328c2b65ce9ac02568b73a98c3f5f2dd30c` (the revision whose `real_image` check accepts the hybrid image and places
all 28 of game_smoke's addresses) with unchanged `tools/` and `baselines/`; `--any-harness` runs another revision
and records it in `OUT/play.json` (`any_harness`, the revision, and whether `git status` verified it clean: a failed
`git status` never counts as clean).

Every record, retail or hybrid, is held to the test exactly (`checks.identity_problems` and
`checks.completeness_problems`, which the nightly's `link_play.py` uses too): every field game_smoke.py's
`scenario_of` writes (map, seed, players, player, AI, difficulty, fast, mode, checksum interval, last frame, and for
`save` the save and load frames 125 and 175), and no other; checksums only at the frames the test takes (every 25
up to the last frame; for `save`, every 25 before the load, and after it the loaded frame then every 25 after the
save); the deliberate change at exactly frame 500 for `control` and none otherwise; outcome `pass`; and every one of
those frames present. A retail record is kept only when the retail run exited 0, its record meets all that, and its
receipt names a retail image with `baseline/game.dat`'s SHA-256. A record already in `RECORDS` is checked the same
way and refused (delete it to record it again) if it falls short. The hybrid run's record must name
`OUT/image/exit.exe`'s SHA-256 (the one in `image_receipt.json`) and the test's scenario, or the test is `invalid`;
a hybrid run missing any frame or without outcome `pass` is a `crash`, never a pass. `control` passes only with all
40 frames, the change recorded at frame 500, every frame before it equal and the first difference at 500.

Windows only; on Linux the nightly image's `play.sh` does the same under Wine.

## The nightly runner image (`bfme2-nightly-v1`)

The image is the same three inputs plus a game install: `ref/` (Mode A's `REF`), `inputs/`, `toolchain/vc71` (from
`setup_toolchain.py`), `toolchain/linkwine` (a Wine prefix), `game/`, `prefix64/`, `py64/`, `appdata/`,
`harness/` (Open-BFME-2 at the harness commit) and `records/` (made once by Mode B's retail runs). The image's
own `ref/` may still carry the legacy `index.pkl`: it is built by the maintainers and checked against the image's
manifest before every run, so `link_play.py` reads it when no `index.json` is there. Layout and build steps:
[IMAGE.md](IMAGE.md).

## Other games (RotWK, BFME1)

The plan, link and size check are game-neutral apart from three planner constants (`IMPORT_ROOTS`, the
`PLACEHOLDER` name pattern, image base `0x400000`), all true of the same SAGE/VC++ 7.1 lineage. A port supplies its
own `REF` (that game's reference link inputs, built the same way), `inputs/`, `baseline/game.dat` and
`checks.TESTS` (maps, seeds, frame counts). The game test tool is not neutral: `game_smoke.py` carries BFME II's
retail addresses (GameLogic::getCRC, the engine-update breakpoint, the save call) and needs a table per game.
