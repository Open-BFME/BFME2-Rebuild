# Multi-Game Bootstrap Playbook (RotWK, BFME1, and VC++ 7.1 / SAGE Titles)

This playbook is the practical engineering blueprint for standing up a matching C++ decompilation repository for *The Rise of the Witch-King* (RotWK), *The Battle for Middle-earth* (BFME1), or any other x86 Visual C++ 7.1 (`cl.exe 13.10.3077`) / SAGE-engine binary using the lean architecture now running on `BFME2-Rebuild`.

Following the Lean Foundation cleanup (`#2794`), `ci/` and `tools/` contain zero orphaned modules. Roughly **85–90%** of the verification, compiler-isolation, auto-landing, and hybrid-linking infrastructure transfers verbatim to sibling VC++ 7.1 / SAGE titles; only the binary-specific ledger, reference object base, and game-smoke hook table must be generated once per target executable.

---

## 1. What Transfers Verbatim (~85–90% for RotWK & BFME1)

| Component | Repository Path | Transferability | What to Adjust on Port |
| --- | --- | --- | --- |
| **Source & header anti-slop gates (G1–G8, H1–H10)** | [`tools/gates/`](../tools/gates/) (`gate.py`, `rules.py`, `header_checks.py`, `workflow.py`) | **~100% verbatim** | Update path rules/caps in `tools/gates/config.json` and reset `tools/gates/baseline.json` for the new repo. |
| **Exact VC++ 7.1 byte-match judge & relocation proof** | [`tools/judge/`](../tools/judge/) (`bin/judge.py`, `relocation_proof.py`, `binary_model.py`, `emission_policy.py`, `import_aliases.py`, `asm_policy.py`, `demangle.cpp`, `runner-tools/`) | **~98% verbatim** | Point to the target `baseline/game.dat`, adjust `STATIC_CRT_LIBRARIES` in `tools/judge/bin/judge.py` if static-CRT (`/MT`) subtrees differ, and regenerate `tools/judge/bundle.sha256`. |
| **Local VC++ 7.1 precheck & fork precheck** | [`tools/local_check/`](../tools/local_check/) (`setup_toolchain.py`, `verify_toolchain.py`, `precheck.py`, `Dockerfile`) + [`.github/workflows/fork-precheck.yml`](../.github/workflows/fork-precheck.yml) | **~98% verbatim** | Update the upstream GitHub repo slug in `fork-precheck.yml`. Supports native Windows (`--compile-only`), WSL, Linux Wine (`host`), and Docker out of the box. |
| **Sealed Boat compiler snapshot** | `boat-small/from=bfme2-compiler-v1` ([`docs/compiler-image.md`](compiler-image.md)) + [`tools/compiler-image/`](../tools/compiler-image/) (`run`, `managed_probe.py`) | **100% verbatim** for VC++ 7.1 + DXSDK Aug 2005 + STLport 4.6 | Reuse the exact `bfme2-compiler-v1` snapshot directly for RotWK / BFME1 (same `cl.exe 13.10.3077`, Platform SDK, DXSDK, and STLport 4.6). For a different compiler or SDK, recover the VM build scripts from git commit `cfd431eb2` (`git checkout cfd431eb2 -- tools/compiler-image/`) and seal a new snapshot. |
| **Paired Boat, protected `main` state, admission & Merge Queue** | [`ci/managed-check/`](../ci/managed-check/), [`ci/managed-nt2/`](../ci/managed-nt2/), [`ci/managed-state/`](../ci/managed-state/), [`ci/admission/`](../ci/admission/), [`ci/header/`](../ci/header/), [`ci/header-witness/`](../ci/header-witness/), [`ci/queue/`](../ci/queue/), [`ci/landing/`](../ci/landing/), [`ci/public-text/`](../ci/public-text/) + `.github/workflows/` | **~95% verbatim** | Update `REPO`, `REPO_ID`, `CONTEXT`, and `baseline_sha256` in `ci/managed-check/common.py`; update `ci/landing/landing.json` maintainers, workflow `github.repository == '...'` guards, and regenerate every `bundle.sha256` manifest. Keeps `state.yml` 2-worker batching (`BFME_STATE_COMPILE_WORKERS`), 360 s lazy-fs hydration wait, heavy-run concurrency serialization (`bfme-heavy-boat-full`), and the `trusted-batch` maintainer lane. |
| **Nightly sharded compile, hybrid linker & lockstep replay CLI** | [`ci/nightly/`](../ci/nightly/) (`compile_main.py`, `local.py`, `link_play.py`, `checks.py`, `link_census.py`, `planner/`) + [`.github/workflows/nightly.yml`](../.github/workflows/nightly.yml) | **~90% verbatim** | Planner (`ci/nightly/planner/hybrid.py`) is game-neutral except for three constants — `IMPORT_ROOTS`, `PLACEHOLDER`, and image base `0x400000` (all shared across VC++ 7.1 SAGE binaries; see [`ci/nightly/LOCAL.md`](../ci/nightly/LOCAL.md)). Replace `checks.TESTS` (maps/seeds/frames), `ci/nightly/inputs/`, and `ci/nightly/link-names/library-names.txt`, then regenerate `ci/nightly/files.sha256`. |

---

## 2. What Must Be Generated Once per Target Binary (~10–15%)

Every target binary requires five one-time ground-truth artifacts before Day-1 contributors can land PRs:

1. **Canonical retail binary pin (`baseline/game.dat`):**
   Pick a single canonical patch (for example, RotWK 2.01 or BFME1 1.03), record its SHA-256 in `config/symbols.json` (`retail_sha256`) and `ci/managed-check/common.py` (`PIN["baseline_sha256"]`), and never mix patches.
2. **Exact compiler, CRT & SDK verification:**
   Inspect the binary's PE Rich header and import table to confirm `cl.exe` build (`13.10.3077` for VC++ 7.1), runtime DLL (`msvcr71.dll`), DirectX SDK header generation, STLport version & EA overlays (see [`docs/stlport-ea-configuration.md`](stlport-ea-configuration.md)), and any static-CRT (`/MT`) static libraries (`STATIC_CRT_LIBRARIES` in `tools/judge/bin/judge.py`).
3. **Address & symbol ledgers plus per-TU compiler profiles (`config/` & `expected/`):**
   - `config/map.json`: every owned function RVA, size, owning TU path, COMDAT fold aliases, and class/vtable metadata.
   - `config/symbols.json` + `config/demangled.json`: retail data symbols, vtables, evidence classes, and demangled names.
   - `config/header_manifest.json`, `config/asm_allowlist.json`, `config/identity_overlays.json`: header inventory, allowed assembly exceptions, and identity overrides.
   - Scaffolded `src/` translation units carrying exact `// FUNCTION:` / `// DATA:` / `// cl:` / `// stlport46` / `// dxsdk` annotations, plus baseline `expected/` check records and `worklist/` priority queues.
4. **Split reference object base (`REF/`) & planner inputs (`ci/nightly/inputs/`):**
   - Compiled split reference objects (`build/match/*.obj`), link response file (`build/exit_link/exit.rsp`, `retail.def`, `retail_*.obj`, `absolute.obj`, `imports/*.lib`), and `reverse/{functions,data_rows,exports}.csv`.
   - Deterministic plain-JSON index and integrity manifest (`REF/index.json` + `REF/MANIFEST.sha256`) generated via `python3 ci/nightly/local.py build-index REF` (never distribute `index.pkl`), published as a public GitHub Release archive (following the BFME2 pattern: [`hybrid-link-ref-a4df5d39b2`](https://github.com/Open-BFME/BFME2-Rebuild/releases/tag/hybrid-link-ref-a4df5d39b2)).
   - Target-binary planner overrides under `ci/nightly/inputs/` (`rebinds.json`, `pads.json`, `data_twins.json`, `exclude.json`, `libguard.json`) — including proven rebinds for any names trapped by diagnostic stubs.
5. **Target-game lockstep smoke harness table (`game_smoke.py` + `checks.TESTS`):**
   - `game_smoke.py` is **not** game-neutral: it carries retail hook addresses (`GameLogic::getCRC`, engine-update breakpoint, save/load entry points) that must be located once per binary.
   - Define deterministic skirmish, long-run, save/reload, and deliberate-perturbation negative-control scenarios in `ci/nightly/checks.py`, and record once-validated retail control JSONs.

---

## 3. Exact 5-Step RotWK / BFME1 Stand-Up Checklist

From a single retail executable to **Day-1 zero-human auto-landing PRs + Day-1 hybrid bootable skirmish**:

### Step 1 — Pin Retail Binary, Compiler & Local Toolchain
- [ ] Commit the canonical retail executable at `baseline/game.dat` and record its SHA-256.
- [ ] Confirm compiler/SDK parity (`cl.exe 13.10.3077`, DXSDK, STLport 4.6). For RotWK / BFME1, reuse the sealed `boat-small/from=bfme2-compiler-v1` snapshot directly; otherwise build and seal a fresh snapshot from `git checkout cfd431eb2 -- tools/compiler-image/` following [`docs/compiler-image.md`](compiler-image.md).
- [ ] Run `python3 tools/local_check/setup_toolchain.py` and verify one trivial canary TU compiles and matches through `tools/judge/bin/judge.py`.

### Step 2 — Generate Ledger, Scaffolds & Repo Pins
- [ ] Generate `config/map.json`, `config/symbols.json`, `config/demangled.json`, `config/header_manifest.json`, `config/asm_allowlist.json`, `expected/`, scaffolded `src/` files with `// FUNCTION:` markers, and `worklist/` queues.
- [ ] Update target repo identity and baseline hashes in `ci/managed-check/common.py`, `ci/landing/landing.json`, `tools/gates/config.json`, `tools/gates/baseline.json`, and `.github/workflows/*.yml`.
- [ ] Regenerate every integrity manifest (`ci/*/bundle.sha256`, `tools/judge/bundle.sha256`, `ci/nightly/files.sha256`) and verify the full CI unit-test suite (`.github/workflows/ci-tests.yml`) and `python3 -B ci/public-text/check.py` pass with 0 findings.

### Step 3 — Enable Paired Boat, Protected State & Merge Queue
- [ ] Configure GitHub repository variables:
  - `BFME_AUTO_ADMISSION=yes`, `BFME_AUTO_HEADERS=yes`, `BFME_TRUSTED_BATCH_LANE=yes`
  - `BFME_ADMISSION_DAILY_TOTAL` / `BFME_ADMISSION_DAILY_PER_AUTHOR` and `BFME_ADMISSION_WIDE_DAILY_TOTAL` / `BFME_ADMISSION_WIDE_DAILY_PER_AUTHOR`
  - `BFME_STATE_WORKFLOW_ENABLED=yes`, `BFME_STATE_COMPILE_WORKERS=2`, `BFME_NIGHTLY_COMPILE_WORKERS=1` (or `2`), `BFME_PR_RUNNER=boat-small/from=bfme2-compiler-v1`
- [ ] Apply [`ci/landing/ruleset-main-queue.json`](../ci/landing/ruleset-main-queue.json) to `main` (squash-only via Merge Queue requiring `BFME II / Boat` and `BFME II / source rules` — renamed if using a game-specific status prefix).
- [ ] Trigger one protected baseline seed via `.github/workflows/state.yml` (`workflow_dispatch`, `seed=true`) so `main` has a cryptographically verified state receipt before admitting PRs.
- [ ] Open permanent refusal canary PRs (bad path, bad annotation, bad construct, etc.) and record their PR numbers in the queue/admission hold list to continuously guard against accidental rule regressions.

### Step 4 — Publish the Public Hybrid Reference Base (`REF/`)
- [ ] Build the split reference objects (`build/match/*.obj`), link response/import files (`build/exit_link/`), and `reverse/*.csv` for the target binary.
- [ ] Run `python3 ci/nightly/local.py build-index REF` to emit deterministic `REF/index.json` + `REF/MANIFEST.sha256`, and upload the compressed `REF/` bundle as a public GitHub Release with the manifest SHA-256 published beside it.
- [ ] Populate `ci/nightly/inputs/` (including `rebinds.json` for any diagnostic-stub-trapped calls verified against `baseline/game.dat`) and confirm `python3 ci/nightly/local.py link SHARDS REF OUT` emits `OUT/image/exit.exe` with `0` unresolved symbols, `0` duplicates, and `0` blocking data-size findings.

### Step 5 — Wire Lockstep Replay & Open Day-1 Contributor Lanes
- [ ] Port `game_smoke.py`'s retail address table to the target binary and configure `ci/nightly/checks.py` with at least: one short skirmish (`udun`-style), one **perturbed negative control** (seed flip mid-match that *must* diverge at the exact target frame), one second map, one long skirmish, and one save/load test.
- [ ] Run `python3 ci/nightly/local.py play OUT --game-dir <GAME> --harness <HARNESS> --records <RECORDS>` on Windows to generate verified retail controls and confirm 100% frame-by-frame CRC parity on the Day-1 hybrid `exit.exe` (and keep any private nightly game-install runner in an isolated Boat org with no secrets or PR reachability; see [`ci/nightly/README.md`](../ci/nightly/README.md)).
- [ ] Verify end-to-end auto-landing on one narrow fork PR (`src/` only), one wide fork PR (`include/`), and one same-repo maintainer `trusted-batch` PR.

---

## 4. Hard Lessons Learned from BFME2

1. **Real VC++ 7.1 precheck beats fast-judge and heuristics.**
   MSVC 7.1 (`cl.exe 13.10.3077`) codegen is hypersensitive to register allocation, CSE ordering, `/O1`/`/O2` flags, exception-handling states, STLport inline layouts, and COMDAT folding. Approximate checks or modern-compiler heuristics produce false confidence and burn hosted Boat runner minutes on `PARTIAL` diffs. Making `tools/local_check/precheck.py` (and `.github/workflows/fork-precheck.yml` for fork-only sandboxes) mandatory before opening a PR cut blind CI churn dramatically.

2. **Anti-slop gates (`G1–G8`, `H1–H10`) must complement byte-matching.**
   Byte-matching alone can be gamed with hand `dllimport` declarations, `_CRTIMP` overrides, `__asm`, `void *` stand-ins, duplicate class definitions, or mismatched `// cl:` lines. Every workaround that lands spreads by copy-paste and eventually breaks real linking or cross-TU ABI. Enforcing [`RULES.md`](../RULES.md) and [`docs/anti-patterns.md`](anti-patterns.md) automatically at intake ensures that every matched byte also moves the codebase closer to a clean standalone build.

3. **Whole-class header-first + TU-first beats nibbling ~50 B stubs.**
   Submitting dozens of tiny single-function PRs bottlenecks on Merge Queue serialization and `state.yml` remeasurement overhead. Freezing a class layout once in a clean header PR (proved by H1–H10 and H5 typed-access/vtable witnesses), then matching multiple high-byte functions in the owning TU in a single G6-clean PR (`<= 3` substantive files) — or landing curated multi-TU compositions via the maintainer `trusted-batch` lane — yields an order of magnitude more matched bytes per Boat runner minute.

4. **Hybrid lockstep replay catches semantic bugs that per-function byte-matching misses.**
   A translation unit can report 100% function `MATCH` and still crash or desync the running game due to wrong data-object sizes, duplicate COMDAT/vtable selection, static-CRT thunk mismatches, or unresolved calls silently trapped by diagnostic stubs (as with the 18 rebound names fixed in `ci/nightly/inputs/rebinds.json`). Linking a real hybrid executable without `/FORCE`, checking every substituted data object's size, and running deterministic skirmish + save/load CRC replays — **always paired with a perturbed negative-control run** to prove the harness actually detects divergence — turns static matching into ground-truth behavioral verification.
