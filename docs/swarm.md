# Running Agent Swarms on BFME2-Rebuild

This guide is for running **1 to N autonomous coding agents** safely and productively against `Open-BFME/BFME2-Rebuild`.
Every eligible Ready PR is verified in a sealed, network-isolated Visual C++ 7.1 (`cl.exe 13.10.3077`) compiler sandbox (Boat) and eligible green PRs auto-merge into `main`.

Use the [local workflow](local-workflow.md) to find a function, check an edit and verify the committed revision.

## 0. Mission router

Every worker takes exactly one lane per pull request, in this order (details in [AGENTS.md](../AGENTS.md#mission-router-pick-one-lane-per-pr)):

1. **Priority 0 — `FIX_KNOWN_DEFECTS`.** A nightly `hybrid-link` or lockstep replay regression stops the swarm until a maintainer has it fixed. Otherwise: `WRONG_REFERENCE` → `MISNAMED` → `PARTIAL` rows to `MATCH`, then unproven `MATCH` rows to proof and objects to `VERIFIED`. They land on today's ordinary lanes.
2. **`GAIN`** — Top-250 TU-first matching (`PASS (gained)`).
3. **`PROMOTE`** — maintainer-approved Draft retirement (`Cleanup: promote`, at most 2 open per author, never auto-landing; the 6 address-named Drafts and the 1,864 unused Drafts are maintainers' work).

Workers never open Class A or Class C cleanups (maintainer `trusted-batch` codemods), never open Class B (closed by `CLASS_B_ENABLED = False`), and never emit `Cleanup: attested-drift` or apply the `trusted-batch` or `boat-ok` labels.

## 1. Before launching a swarm

1. **Assign disjoint slices up front** so agents never collide on the same TU or RVA:
   - Run `git fetch upstream state` and `python3 tools/local_check/precheck.py --base upstream/main --pick-cleanup --shard K/N --json /tmp/pick-K.json` once per worker K of N: Priority-0 defects come first, and items named by open pull requests are already excluded. Then use `worklist/top250_high_bytes.tsv` for `GAIN`, sliced by **file** (1 file = 1 agent).
   - Always check open PRs before starting:
     ```sh
     gh pr list -R Open-BFME/BFME2-Rebuild --state open --search "<file or RVA>"
     ```
2. **Respect daily admission budgets:**
   - **Narrow (`.cpp`-only, 1–8 files, <= 8 affected TUs):** fastest lane with the largest daily budget. Per-commit daily deduplication means `main` moving does **not** burn extra quota.
   - **Wide (`include/` edits):** lower daily budget (H10). Prefer `.cpp`-only rows first, and only edit `include/` when a declaration is genuinely missing or promoting an `include/Draft/` header.
3. **Never burn Boat runs on local failures — verify with VC++ 7.1 locally first:**
   - Run `python3 tools/local_check/setup_toolchain.py` ONCE on the host before launching workers. This automatically sparse-fetches and SHA-256-verifies Visual C++ 7.1 (`cl.exe 13.10.3077`) from `Open-BFME/Open-BFME-1` and the support tree from `Open-BFME/Open-BFME-2` into a per-user cache outside Git (~10–20 s).
   - Every worker MUST commit locally and run `python3 tools/local_check/precheck.py --base upstream/main` (runs `gate.py` + VC++ 7.1 `judge.py` via Wine, WSL, or Docker; see [tools/README.md](../tools/README.md)) until it exits `0` (`PASS (gained)` for `GAIN` or a fixed defect row; a proof or `VERIFIED` gain for an unproven-`MATCH` fix; plain `PASS` for `PROMOTE`) BEFORE pushing or opening a PR!
   - Do **not** open empty Draft claim PRs (Draft PRs still consume GitHub Actions quota) and do **not** flood blind `PARTIAL` PRs. If a restricted sandbox truly lacks Wine/WSL/Docker, fall back to `gate.py` with at most 1–2 open PRs at a time.
4. **Never retry indefinitely or leave failed PRs piling up:**
   - Cap Boat iterations at **3 rounds per function**. If a function doesn't match after 3 informed iterations, record the compiler/ABI finding in an issue or `docs/hard_rows.md`, close the PR, and move on. A held `PROMOTE` PR is the exception: it waits for maintainer approval and is neither iterated nor closed after 3 rounds.
5. **Handling `Held: merge-forbidden` (HTTP 403):**
   - Passing PRs are automatically enqueued into GitHub's Merge Queue (`ci/queue/enqueue.py`) once `BFME II / source rules` and `BFME II / Boat` (and `BFME II / Header rules` for `include/` edits) pass.

---

## 2. Ready-to-use prompts

### Prompt A — Single Autonomous Contributor Agent (copy-paste ready)

```text
You are contributing to https://github.com/Open-BFME/BFME2-Rebuild (a clean-room
1-to-1 C++ rebuild of Battle for Middle-earth II 1.06 compiling under Visual C++ 7.1).

First, read AGENTS.md, docs/agents.md, docs/swarm.md, and CONTRIBUTING.md in full.

Your task: fix ONE known defect (Priority 0), or implement and auto-land one clean,
byte-matching function or cohesive set of functions in a single high-byte TU.

Workflow:
1. Sync your fork with upstream `main` (https://github.com/Open-BFME/BFME2-Rebuild)
   and keep local `main` at `upstream/main` (`git branch -f main upstream/main`).
   Run `python3 tools/local_check/setup_toolchain.py` once (auto-fetches and verifies
   VC++ 7.1 from Open-BFME/Open-BFME-1 and the support tree from Open-BFME/Open-BFME-2
   outside this checkout).
2. Pick one unclaimed target: run `git fetch upstream state` and
   `python3 tools/local_check/precheck.py --base upstream/main --pick-cleanup` and take
   a Priority-0 defect (`WRONG_REFERENCE`, `MISNAMED`, `PARTIAL`, then unproven `MATCH`);
   if none is left, take an unfinished TU from `worklist/top250_high_bytes.tsv`.
   Verify no open PR mentions its RVA or TU (`gh pr list -R Open-BFME/BFME2-Rebuild --state open --search "<RVA>"`).
   Do NOT open an empty Draft claim PR.
3. Disassemble the exact bytes in `baseline/game.dat` at `VA = RVA + 0x400000`,
   and read the Zero Hour counterpart under `reference/` if present. Where Zero Hour
   and `baseline/game.dat` disagree, follow `baseline/game.dat`.
4. Write clean, idiomatic, properly typed C++ directly below the owning `// FUNCTION:`
   line using shared headers under `include/`.
   - Never add inline asm, `__emit`, `#pragma optimize`, `void *` stand-ins,
     duplicate class/global definitions, or address/date/author comments in source.
   - Never edit `// FUNCTION:` or `// cl:` lines, `expected/`, `config/`, `tools/`,
     `ci/`, or anything under `src/Code/Tools/`.
   - Only add `// dxsdk` or `// platformsdk` (non-vendored `.c`/`.cpp`, LF-only) if
     an included header genuinely requires DirectX or Platform SDK headers.
   - Only edit an `include/` header if a required member declaration is missing
     (keep edits within H1-H10's supported subset).
   - Add the EA/GPL `NOTICE` line if adapting Zero Hour code or comments.
5. Commit on top of fresh upstream `main` with an imperative subject (<= 72 chars)
   and evidence in the commit body (RVA, size, retail vtable slot for virtuals,
   Zero Hour `path:line`, and any retail differences). Do NOT paste raw disassembly dumps.
6. Run the local gate + VC++ 7.1 byte-match precheck on your committed tree BEFORE pushing:
   `python3 tools/local_check/precheck.py --base upstream/main`
   Fix every G1-G8, compile, `MISMATCH` and `REGRESSION` finding locally (use
   `judge.py --diff HEAD <tu>` to inspect byte diffs) until `precheck.py` exits 0
   with `PASS (gained)` for the target (or a proof/`VERIFIED` gain for an unproven
   `MATCH`). (Only fall back to `gate.py`-only if your sandbox
   truly has neither Wine, WSL, nor Docker, keeping <= 2 open PRs at a time.)
7. Push to your fork and open a **Ready for review** PR against
   `Open-BFME/BFME2-Rebuild:main` with `Claim: <RVA>` and your local precheck +
   evidence summary. (Keep `Allow edits by maintainers` enabled.)
8. Monitor the PR statuses (`Admission`, `source rules`, `Boat`, `Header rules`) and Merge Queue:
   - Wait patiently on `Held: daily limit` or `checking the source rules` (auto-retried).
   - If `Boat` refuses the patch, inspect the diff report, refine locally with
     `precheck.py`, and push — at most 3 Boat rounds total.
   - Eligible green PRs auto-merge without human approval. Never leave failing PRs
     piling up: if still blocked after 3 rounds, record the concrete blocker in an
     issue or `docs/hard_rows.md`, close the PR, and report the outcome.
```

---

### Prompt B — Parent Agent + Parallel Subagents Swarm (N workers in isolated worktrees)

```text
You are the parent agent running a swarm of N parallel subagents contributing to
https://github.com/Open-BFME/BFME2-Rebuild (a clean-room 1-to-1 C++ rebuild of
Battle for Middle-earth II 1.06 compiling under Visual C++ 7.1).

First, read AGENTS.md, docs/swarm.md, docs/agents.md, and tools/README.md in full.
Never run with the repository owner's GitHub token — always push from a non-owner
contributor/bot fork.

Setup (parent agent):
1. Clone (or update) your fork locally alongside upstream `https://github.com/Open-BFME/BFME2-Rebuild.git`,
   fetch fresh `upstream/main`, and sync local `main` (`git branch -f main upstream/main`).
2. Run `python3 tools/local_check/setup_toolchain.py` ONCE before launching workers so
   every subagent shares the verified VC++ 7.1 toolchain cache (`Open-BFME/Open-BFME-1` +
   `Open-BFME/Open-BFME-2`) and `toolchain.json` without re-downloading.
3. Query all currently open PRs on `Open-BFME/BFME2-Rebuild` (titles + bodies):
   `gh pr list -R Open-BFME/BFME2-Rebuild --state open --limit 200 --json number,title,body,files`
   Build an exclusion set of every claimed RVA, `.cpp` TU, and `include/` header.
4. Select N strictly disjoint targets: Priority-0 defects first
   (`git fetch upstream state`, then `precheck.py --base upstream/main --pick-cleanup --shard K/N`
   for worker K), then unfinished TUs from `worklist/top250_high_bytes.tsv`:
   - Aim for ~80% narrow `.cpp`-only targets (high daily budget, fastest auto-land)
     and at most ~20% clean header/Draft targets (wide budget H10).
   - Never assign two subagents to the same `.cpp` file or the same `include/` header.
5. Create ONE isolated git worktree & branch per subagent off `upstream/main`:
   `git worktree add ../wt-<slug> -b swarm/<slug> upstream/main`

Subagent instructions (pass one disjoint target + worktree path to each subagent):
- Work ONLY inside your assigned worktree (`../wt-<slug>`). Keep any scratch scripts,
  layout probes, or compile outputs in `/tmp/bfme-<slug>/` (never inside the repo).
- Confirm the target RVA still has an empty body below its `// FUNCTION:` line.
  Do NOT open an empty Draft claim PR; your parent already assigned an exclusive slice.
- Use local tools on this machine to verify exact byte match BEFORE pushing:
  * Disassemble `baseline/game.dat` at `VA = RVA + 0x400000` (`objdump`, Python, etc.)
    and verify offsets, constants, vtable slots, and calling conventions; where Zero Hour
    (`reference/`) disagrees with `baseline/game.dat`, follow `baseline/game.dat`.
  * Write clean, idiomatic C++ (no inline asm, `__emit`, `#pragma optimize`, `void *`
    stand-ins, duplicate class/global definitions, address/date/author comments, or
    edits under `src/Code/Tools/`, `config/`, `expected/`, `tools/`, `ci/`).
  * Commit on top of `upstream/main` (imperative subject <= 72 chars; evidence in body,
    no raw disassembly dumps; add `NOTICE` attribution if adapting Zero Hour code).
  * Run the full local gate + VC++ 7.1 byte-match precheck on the committed tree until
    it exits 0 with zero regressions and the gain its lane needs (`PASS (gained)`, or a
    proof/`VERIFIED` gain for an unproven `MATCH`):
    `python3 tools/local_check/precheck.py --base upstream/main --json /tmp/precheck-<slug>.json`
    Iterate locally on any `COMPILE ERROR` or `PARTIAL`/`MISMATCH` — do NOT push blind
    `PARTIAL` PRs to Boat!
- Push to your fork and open a Ready PR (with `Allow edits by maintainers`).
- Return a structured handoff to the parent agent containing:
  `pr_url`, `head_sha`, `precheck_status`, `local_check_summary`, and any CI status.

Parent orchestration loop:
1. Verify every subagent handoff passed `precheck.py` (gate + VC++ 7.1 `MATCH`) on its
   exact pushed `head_sha` before monitoring Boat. (Hosted Boat remains the sole
   authoritative proof; never let blind `PARTIAL` PRs pile up.)
2. Poll PR statuses (`Admission`, `source rules`, `Boat`, `Header rules`) and Merge Queue:
   - Wait on `Held: daily limit`, `checking the source rules`, or `runners unavailable`.
   - If `Boat` refuses a PR, send the exact diff report back to that subagent for
     refinement — cap at 3 Boat rounds per function. If still blocked after 3 rounds,
     record the blocker in an issue or `docs/hard_rows.md` and close the PR.
3. As subagents finish (auto-merged or cleanly closed), remove their worktrees
   (`git worktree remove ../wt-<slug>`), re-fetch `upstream/main`, re-scan open PRs,
   and launch the next wave until the target count or daily budget is reached.
```

---

### Prompt C — Header & Draft Promotion Specialist

```text
You are promoting one `include/Draft/` header (or adding missing verified
declarations to an existing shared header) on https://github.com/Open-BFME/BFME2-Rebuild.

Read AGENTS.md, RULES.md, and docs/swarm.md first.

Rules for H1-H10 auto-landing:
1. Pick one unclaimed entry from `precheck.py --pick-cleanup --tier promote` (or
   `worklist/draft_headers_in_use.tsv`). Confirm no open PR claims it (do not open
   an empty Draft claim PR). `PROMOTE` is maintainer-approved: all four header rules
   (`H2`, `H4`/`H6`, `H5`, `H7`) hold a Draft deletion with a canonical addition, so it
   never auto-lands. Keep at most 2 open `PROMOTE` PRs, put `Cleanup: promote` in the
   description, and leave the 6 address-named Drafts to maintainers.
2. Verify every class size, field offset, and vtable slot against `baseline/game.dat`
   (and Zero Hour `reference/` only where retail agrees).
3. For Draft promotions: create the permanent header under `include/`, update every
   includer `.cpp` to include the permanent header, and delete the `include/Draft/`
   file in the same PR.
4. For existing shared headers:
   - Adding non-virtual method declarations whose compiled symbol matches the ledger
     (H2) or plain non-inline, non-pure virtual overrides of existing base virtual
     slots (without default arguments or private-base visibility errors, H5) can
     auto-pass H1-H10 without human approval.
   - H5 needs no witness when members are renamed, split, merged or retyped over exactly
     the same bytes with the same size and alignment. A member whose offset or width
     changes, or a new member, needs a witness: a function newly matched with proof in the
     same PR whose code accesses that member (H5 records `access`, not read or write).
     Changes of class size, alignment, base classes or virtual slots, bit-fields, several
     names in one declaration, members under `#if`, nested classes, templates, unions and
     edits to more than 4 classes per header are held for a maintainer, never auto-landed.
   - Cite the retail vtable slot in the commit message / PR description for any
     virtual method declaration.
   - Never remove an existing declaration without a `Removed-Declaration: <Name>`
     commit trailer.
   - Never add forced inlining (`__forceinline` / `WWINLINE`) unless it corresponds
     to an existing Zero Hour inline declaration (H8).
5. Run `python3 tools/local_check/precheck.py --base upstream/main` (gate + VC++ 7.1
   compile/match check on all affected includers) until it exits 0 with no regressions,
   then open a Ready PR with full evidence. A held `PROMOTE` waits for maintainer
   approval: do not keep pushing rounds at it and do not close it after 3 Boat rounds.
```
