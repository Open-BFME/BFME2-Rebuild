# Running the nightly's link and game checks yourself

`local.py` runs the nightly's own stage-2 code (`link_play.stage_link`, `stage_static`, `checks.TESTS`, the vendored
`planner/`) on your machine. Nothing is reimplemented: the same plan, link, size check and checksum comparison.

## Mode A: link a hybrid image (no game files needed)

```sh
python3 tools/local_check/setup_toolchain.py              # once: the verified VC++ 7.1 (link.exe included)
python3 ci/nightly/local.py shards SHARDS                 # last night's public compile shards (gh; ~75 MB)
python3 ci/nightly/local.py link SHARDS REF OUT           # plan, link (no /FORCE), size check, receipt
```

It substitutes every fully matching rebuilt file the planner proves safe into the original program's link, links it
with `link.exe` and refuses unless the image exists with 0 unresolved and 0 duplicate names and the size check of
every data object has no blocking finding. Output: `OUT/stage2.json` and `OUT/image/{exit.exe,exit.map,
image_receipt.json}`. Windows runs link.exe natively (two `subst` drives keep its paths under 260 characters);
Linux runs it under Wine (`--wine-prefix`).

`REF` is the link base, 281 MB: the original program's link inputs as compiled object files. They come from the
public Open-BFME-2 project at commit `a4df5d39b28c5d28f74dc53e9d81b8838e043007`:

| `REF/` | made by (in an Open-BFME-2 checkout at that commit) |
| --- | --- |
| `build/match/*.obj` (17,523) | `python3 tools/link_census.py --build` |
| `build/exit_link/` (`exit.rsp`, `retail.def`, `retail_*.obj`, `absolute.obj`, `diagnostic_stubs_main.obj`, `imports/*.lib`) | `python3 tools/exit_link.py --diagnostic` |
| `reverse/{functions,data_rows,exports}.csv`, `reference/open-bfme-1/` | copied from the checkout |
| `index.pkl` | every `exit.rsp` input's defined and undefined names (`planner/coffsym.py`, as the nightly image's indexer) |

Planner inputs (`inputs/*.json`, 14 KB: library guard, data twins, pads, rebinds) are in `ci/nightly/inputs/` and
replace the image's copies, as `link_play.py` already does.

## Mode B: play the five game tests (needs your own BFME II 1.06 install)

```sh
python ci/nightly/local.py play OUT --game-dir "C:\Games\BFME2" --harness OPEN_BFME_2 --records RECORDS
```

Runs `checks.TESTS` (Udun 1000 seed 1, the frame-500 negative control, Fords of Isen II 1000 seed 2, Udun 5000,
save at 600 and reload) with Open-BFME-2's `tools/game_smoke.py --real-image`, each in a private copy of the
game folder (big archives hard-linked, never written). A missing record in `RECORDS` is first made by the same test
on the install's own `game.dat` (`--retail`), so the comparison needs nothing private. Windows only; on Linux the
nightly image's `play.sh` does the same under Wine. Expect several hours for all five.

## The nightly runner image (`bfme2-nightly-v1`)

The image is the same three inputs plus a game install: `ref/` (Mode A's `REF`), `inputs/`, `toolchain/vc71` (from
`setup_toolchain.py`), `toolchain/linkwine` (a Wine prefix), `game/`, `prefix64/`, `py64/`, `appdata/`,
`harness/` (Open-BFME-2 at the harness commit) and `records/` (made once by Mode B's retail runs). Layout and
build steps: [IMAGE.md](IMAGE.md).

## Other games (RotWK, BFME1)

The plan, link and size check are game-neutral apart from three planner constants (`IMPORT_ROOTS`, the
`PLACEHOLDER` name pattern, image base `0x400000`), all true of the same SAGE/VC++ 7.1 lineage. A port supplies its
own `REF` (that game's reference link inputs, built the same way), `inputs/`, `baseline/game.dat` and
`checks.TESTS` (maps, seeds, frame counts). The game test tool is not neutral: `game_smoke.py` carries BFME II's
retail addresses (GameLogic::getCRC, the engine-update breakpoint, the save call) and needs a table per game.
