# AGENTS.md

Rebuild *Battle for Middle-earth II* (`game.dat` 1.06) as clean, readable C++ compiling 1-to-1 with Visual C++ 7.1 (`cl.exe 13.10.3077`).
Swarm prompts & playbooks: [docs/swarm.md](docs/swarm.md) · [docs/agents.md](docs/agents.md) · [docs/bootstrap-playbook.md](docs/bootstrap-playbook.md) · [tools/README.md](tools/README.md) · [RULES.md](RULES.md).

## Repo map

| Path | Role |
|---|---|
| `src/` | Game TUs (`src/unk/O<addr>.cpp` = unconfirmed filename; **`src/Code/Tools/` is exporter code, banned by G1**) |
| `include/` | Shared headers (`include/Draft/` = temporary layouts awaiting promotion); unified names: `Matrix4x4` (`WWMath/Matrix4.h`), `DXWrapper` (`WW3D2/dxwrapper.h`), `BitChannelClass` (`WW3D2/motchan.h`) |
| `baseline/game.dat` | Retail 1.06 binary (**ground truth**, `VA = RVA + 0x400000`) |
| `reference/` | Zero Hour source (names/structure reference only; never compiled; ~60% of remaining bytes are BFME2-only with no Zero Hour counterpart — always follow `baseline/game.dat`) |
| `worklist/` | Priority queues: `unwritten_with_zero_hour_counterpart.tsv`, `files.tsv`, `draft_headers_in_use.tsv` |
| `config/`, `expected/`, `tools/`, `ci/` | Ledger (`config/map.json`), check records, local precheck (`tools/local_check/precheck.py`), local gate (`tools/gates/gate.py`), local judge (`tools/judge/bin/judge.py`), CI — **never edit in contributor PRs** |

## Mission router (pick one lane per PR)

| Order | Lane | Who | Done when | Lands |
|---|---|---|---|---|
| **0** | **`FIX_KNOWN_DEFECTS`** — (a) a nightly `hybrid-link` / lockstep CRC regression, if any: drop everything; (b) `WRONG_REFERENCE` → `MISNAMED` → `PARTIAL` rows → `MATCH`; (c) unproven `MATCH` → proven, objects → `VERIFIED` | Agents (highest priority); maintainers for link/lockstep regressions | `precheck.py` exits `0` with `PASS (gained)` for the fixed rows, or a proof/`VERIFIED` gain | Auto-lands today on the existing narrow/wide lanes |
| 1 | **`GAIN`** — new matched bytes (Top-250 TU-first) | Agents | `precheck.py` exits `0` with `PASS (gained)` | Auto-lands |
| 2 | **`PROMOTE`** — replace a non-address-named active `include/Draft/` header with a canonical header, move its includers, delete the Draft (`Cleanup: promote`) | Agents, **maintainer-approved** | `precheck.py` exits `0` (`PASS`, no regression) with zero new unresolved dependencies | **Never auto-lands**: all four header rules (`H2`, `H4`/`H6`, `H5`, `H7`) hold Draft-delete/canonical-add for a maintainer. At most **2 open `PROMOTE` PRs per author**; do not iterate or close them after 3 Boat rounds. |
| — | **Class A / Class C cleanup** (`Cleanup: class-A`, `Cleanup: class-C`) — `FieldParse` offsets → `offsetof`, `(Enum)N` → enumerator, byte-neutral comment cleanup, table-backed renames | **Maintainer `trusted-batch` codemods only** (closed to public agents; `include/` edits that add an `#include` also hold `H2`/`H4`/`H6`) | `precheck.py --cleanup --trusted-batch-preview` reports `CLEANUP PASS: N/N` (`N >= 1`) whole-object COFF identity | Maintainer lane |
| — | **Class B** (`Cleanup: class-B`) — evidenced stand-in removal, header retypes | **Closed** (`CLASS_B_ENABLED = False` in `precheck.py --pick-cleanup`) until hosted `object-drift` enforcement is calibrated | — | — |

- **Find work:** `python3 tools/local_check/precheck.py --base upstream/main --pick-cleanup` lists Priority-0 defects first (from the published `state` branch: `git fetch upstream state`), then `--tier promote`. It excludes items named by open PRs (paginated `gh` query); another picker can still take the same item first, so open your PR promptly. Use `--shard K/N` to split a swarm.
- **Leave to maintainers:** the 6 active address-named Drafts (`Rva001805E0.h`, `Rva0025BFE3.h`, `Rva0053FADE.h`, `Rva0056616B.h`, `Rva005D8883.h`, `Rva005D9CD5.h`) and the 1,864 unused zero-impact Draft headers (deferred retirements; never counted as a `0/0` identity pass).
- **Typed `m_unk…` members:** give the member its real type and keep the name (`Int m_unk0x14` → `const ThingTemplate *m_unk0x14`), never a guessed name. Names for existing offset members come only from `config/member_names.tsv`. If a layout fix moves a `0x`-hex offset before a table rename, use two PRs (respell first, then rename). For a `FieldParse` table on a class with private members, make the member `public` or use a function-scope table.
- **Never, from an autonomous agent:** emit `Cleanup: attested-drift`, apply `trusted-batch`, or apply `boat-ok`. Attested-drift batches (STLport hack removal, emitted-forcer removal, deleting `PARTIAL` rows under 25%) belong to the repository owner, who keeps `BFME_MERGE_QUEUE_ENABLED=yes`, pauses only `enqueue.yml`, drains in-flight enqueues, enqueues the batch alone and resumes `enqueue.yml` after it finishes.

## Zero-human auto-landing lanes

- **Merge Queue:** passing Ready PRs are **automatically enqueued into GitHub's Merge Queue** — batched and squash-merged after `BFME II / source rules` and `BFME II / Boat` pass (plus `Header rules` on wide PRs).
- **Narrow (`src/` only, fastest — public Ready fork PRs):** 1–8 files (`<= 3` substantive per G6), `<= 8` affected TUs, configured via `BFME_ADMISSION_DAILY_*` (same-day per-commit dedup). Auto-enqueues on `source rules` + `Boat` pass (`Inline virtual` pending can land; fresh failure blocks).
- **Wide (`include/` — public Ready fork PRs):** up to 60 `src/`+`include/` paths and up to **`512` affected TUs**, configured via `BFME_ADMISSION_WIDE_DAILY_*` (H10), with dependency-verified hosted wide base-object caching (`#2425`) and isolated `state.yml` Seed concurrency (`#2421`). Auto-enqueues on `Boat` + `Header rules` (H1–H10) pass: H2 ledger-matched methods, access updates, H5 plain non-inline/non-pure virtual overrides (no default args/private-base errors), non-virtual-base abstract classes, and H5 typed-access member witnesses. Anything outside H5's subset (`> 4` classes, unproved layout/base edits, virtual-base abstract, H9 ledger requests) holds safely for a maintainer.
- **Maintainer `trusted-batch` lane (LIVE, `BFME_TRUSTED_BATCH_LANE=yes`):** for same-repo maintainer (`OWNER`/`MEMBER`/`COLLABORATOR`) PRs labeled `trusted-batch` — maintainers do **not** need forks for `trusted-batch` or maintenance PRs. Waives only G6 multi-file count (up to `60` paths / `512` affected TUs) while enforcing `G1–G5`/`G7–G8`, `Header rules`, and full paired `Boat` on the exact final composed tree. **Public contributors still use Ready fork PRs with unchanged rules and daily budgets.**
- **Never touch canary PRs** (`#3`, `#4`, `#21`, `#27`, `#29` — intentional permanent refusal controls).

## High-impact strategy (TU-first & BFME2-only subsystems)

- **Top-250 TU-First / Whole-Class Header-First (`gencher` pattern):** prioritize high-byte TUs (`>= 257 B` functions; the Top-250 TUs hold ~71% of remaining unmatched bytes). Freeze the owning class/header layout first in one clean header PR, then match multiple functions in that TU in a single G6-clean PR (`<= 3` substantive files) rather than nibbling single ~50 B stubs across many PRs.
- **BFME2-only subsystems (~60% of remaining bytes):** `reference/` (Zero Hour) does **not** cover BFME2-only subsystems — Apt UI, Living World, Horde, Hero/Ring, Fortress, SkirmishAI, BFME2 shaders, and `src/unk/`. Do not guess Zero Hour names; derive types and logic from `baseline/game.dat` disassembly, RTTI/vtable slots, typed member-offset witnesses, and Ghidra pseudo-C verified byte-for-byte against `baseline/game.dat`.

## Workflow (local VC++ 7.1 pre-check first — do NOT submit blind PRs)

1. **Clone & fetch the verified VC++ 7.1 toolchain once (automatic, ~10 s):**
   ```sh
   python3 tools/local_check/setup_toolchain.py
   ```
   This sparse-fetches the exact Visual C++ 7.1 compiler (`cl.exe 13.10.3077`) from `Open-BFME/Open-BFME-1` and the support tree from `Open-BFME/Open-BFME-2` into a per-user cache outside Git, verifies every SHA-256 against [docs/compiler-image.md](docs/compiler-image.md), and saves `toolchain.json`. `precheck.py` also runs this automatically on first use. Branch off fresh `upstream/main` (one `git worktree` per subagent) and keep local `main` synced (`git branch -f main upstream/main`).
2. **Check open PRs first:** `gh pr list -R Open-BFME/BFME2-Rebuild --state open --search "<RVA|file>"` + `git grep` `src/`/`include/` to avoid duplicating work. Do not open empty Draft claim PRs (Draft PRs still consume GitHub Actions quota); only open a Ready fork PR after passing locally.
3. **Verify against retail:** disassemble `baseline/game.dat` and run local math/offset/layout scripts in `/tmp` freely.
4. **Write clean C++:** directly under the owning `// FUNCTION:` line with real types/shared headers and zero regressions. Add `NOTICE` attribution if adapting Zero Hour code; cite the retail vtable slot in the commit/PR for virtuals; add `Removed-Declaration: <Qualified::Name>` trailer when removing a declaration.
5. **Mandatory local gate + VC++ 7.1 byte-match precheck on committed `HEAD` BEFORE pushing:**
   ```sh
   python3 tools/local_check/precheck.py --base upstream/main
   ```
   This runs `tools/gates/gate.py` first, then compiles and judges the affected TUs with the real VC++ 7.1 compiler (`host` Wine on Linux, `wsl` on Windows, or `--backend docker` on any OS; see [tools/README.md](tools/README.md)). **Do NOT push a PR that reports `COMPILE ERROR`, `MISMATCH` or any `REGRESSION`** — iterate locally (use `tools/judge/bin/judge.py HEAD <tu> --diff 0x<RVA>` to inspect byte diffs) until `precheck.py` exits `0`. What `0` must show depends on the lane: `PASS (gained)` for `GAIN` and for a defect row fixed to `MATCH`; a proof or `VERIFIED` gain for an unproven-`MATCH` fix; `PASS` with no regression for `PROMOTE`; `CLEANUP PASS: N/N` from `--cleanup` for a byte-neutral cleanup. Untouched rows print as `UNCHANGED (PARTIAL 87.2%)`. Keep all scratch files/objects outside Git; never paste raw disassembly dumps.
   - *Restricted sandboxes without Wine, WSL, or Docker:* run `python3 tools/gates/gate.py . <upstream-main-ref> HEAD --json /tmp/gate-<slug>.json` (plus `precheck.py --compile-only` on Windows if available), keep at most **1–2 open PRs** at a time, and fix or close failures before opening more.
   - *Web/cloud sandboxes attached only to your fork:* enable GitHub Actions once on your fork (Actions tab → Enable workflows). Every push to a non-`main` branch on your fork automatically runs `.github/workflows/fork-precheck.yml` (`gate.py` + cached Wine/VC++ 7.1 `precheck.py --backend host` on free Ubuntu runners) and writes the full verdict to `refs/precheck/<branch>` on your fork. Read it autonomously with plain git — no org membership or manual copy/pasting needed:
     ```sh
     git fetch origin refs/precheck/<branch> && git show FETCH_HEAD:report.md
     ```
     Iterate until `report.md` shows `PASS`, then open a Ready PR to `Open-BFME/BFME2-Rebuild`. (If outbound read-only HTTPS is allowed, you can also inspect upstream PR comments with `curl -s https://api.github.com/repos/Open-BFME/BFME2-Rebuild/issues/<PR>/comments`.)
6. **Push & open a Ready PR:** public contributors push to a fork and enable `Allow edits by maintainers` (auto-admission requires a Ready fork PR; drafts are ignored); maintainers may use same-repo branches for `trusted-batch` or maintenance PRs. Put concise target/evidence and your local `precheck.py` / `gate.py` summary in the PR body (hosted Boat remains the sole authoritative proof).
7. **Iterate cleanly (max 3 Boat rounds):** wait on `Held: daily limit` / `checking the source rules` / `runners unavailable` (auto-retried); once `source rules` and `Boat` pass, the PR is automatically queued into GitHub's Merge Queue and merged in a batch. Never leave failing PRs piling up: if still refused after 3 Boat rounds, log findings in `docs/hard_rows.md` or an issue and close the PR. (A `PROMOTE` PR held by the header rules is not refused: it waits for maintainer approval and is neither iterated nor closed.)

## Local Hybrid Link & Lockstep Replay

Anyone on Windows can link and boot-test a hybrid `game.dat` locally in ~2 minutes using [`ci/nightly/local.py`](ci/nightly/local.py) (full guide: [ci/nightly/LOCAL.md](ci/nightly/LOCAL.md)) and the public 48.2 MB Reference Base Release ([`hybrid-link-ref-a4df5d39b2`](https://github.com/Open-BFME/BFME2-Rebuild/releases/tag/hybrid-link-ref-a4df5d39b2), backed by the 18 proven diagnostic-stub rebinds in `ci/nightly/inputs/rebinds.json`).
Download nightly compile shards (`python3 ci/nightly/local.py shards SHARDS`), link the hybrid executable (`python3 ci/nightly/local.py link SHARDS REF OUT` — verified manifest, 0 unresolved, 0 duplicates, strict data-size check), and optionally run deterministic skirmish & save/load lockstep CRC replay against your BFME II 1.06 install (`python3 ci/nightly/local.py play OUT --game-dir <GAME> --harness <OPEN_BFME_2> --records <RECORDS> --tests udun,control`).
Nothing modifies your game install or harness checkout; `link` uses native VC++ 7.1 `link.exe` on Windows (Wine on Linux) from `tools/local_check/setup_toolchain.py`.

## Hard rules (G1–G8 & H1–H10)

- **G1 Paths:** existing `src/` (never `src/Code/Tools/`) & eligible `include/` only; no new `.cpp`; UTF-8 regular files.
- **G2 Annotations:** never edit `// FUNCTION:` / `// DATA:` / `// cl*` / `// stlport*` / `// psdk`; only `// dxsdk` or `// platformsdk` additions allowed at top of existing non-vendored `.c`/`.cpp` (LF, no duplicates/trailing space).
- **G3 Forbidden:** no `__asm`, `__emit`, `#pragma optimize`, or banned casts/pragmas; no runtime, SDK or STLport workarounds (hand `dllimport`, `__imp_`, runtime or Windows declarations, `_CRTIMP`/`_STLP_*` defines, repeated includes, `extern "C"` on game C++ code). See [docs/anti-patterns.md](docs/anti-patterns.md).
- **G4 Types:** no `void *` or raw integer stand-ins where real engine types exist.
- **G5 Comments:** no hex addresses (`0x...`), dates, or author/model tags in new source comments (evidence belongs in commits/PRs).
- **G6 Scope:** one logical item per PR (`<= 3` substantive source files, except Draft promotions).
- **G7 One definition:** never duplicate a class/struct/global already defined in `include/`.
- **G8 Names:** no address-derived identifiers (`rva...`, `sub_...`, `g_00...`).
- **H1–H10 Headers:** wide Boat parity (H1), compiled symbol-to-ledger match (H2), qualified identities (H3), complete declaration diff (H4), layout & virtual-slot proof (H5), inline bodies (H6), Draft hygiene (H7), inlining/macros (H8), ledger-request hold (H9), wide budget (H10).
