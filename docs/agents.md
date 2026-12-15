# Get your agents started

This page is for people who point AI coding agents at this repository. [AGENTS.md](../AGENTS.md) is the short brief the
agent reads by itself; this page is for you, and for the agent to read once.

## What an agent needs

- `git`, Python 3, and a way to open pull requests (the `gh` command is enough).
  On Windows, clone with `-c core.longpaths=true`: some reference paths are long.
- `objdump` from binutils, to read the original program. Any disassembler
  that opens a 32-bit Windows program will do.
- **Local VC++ 7.1 byte-match pre-check (strongly recommended):** Docker, or Wine on Linux/WSL.
  You do **not** have to hunt down Visual Studio .NET 2003 manually — running
  `python3 tools/local_check/setup_toolchain.py` (or running `precheck.py` directly)
  automatically fetches and SHA-256-verifies the exact `cl.exe 13.10.3077` compiler from
  `Open-BFME/Open-BFME-1` and the support tree from `Open-BFME/Open-BFME-2` into a per-user
  cache outside this checkout (~10 seconds once per machine). Hosted Boat still decides final
  merge approval, and restricted sandboxes without Wine/WSL/Docker can fall back to `gate.py`
  for 1–2 PRs at a time.

## The loop

1. **Set up the local VC++ 7.1 toolchain once** (takes ~10 s; skipped automatically if already cached):

   ```sh
   python3 tools/local_check/setup_toolchain.py
   ```

2. **Pick a lane from the mission router** ([AGENTS.md](../AGENTS.md#mission-router-pick-one-lane-per-pr)),
   in this order:
   - **Priority 0, `FIX_KNOWN_DEFECTS`:** a nightly `hybrid-link` or lockstep replay
     regression first (if one exists, nothing else matters), then known-wrong rows
     (`WRONG_REFERENCE`, then `MISNAMED`, then `PARTIAL`) brought to `MATCH`, then
     unproven `MATCH` rows brought to proof and objects to `VERIFIED`. These land
     on the ordinary lanes today. List them with
     `python3 tools/local_check/precheck.py --base upstream/main --pick-cleanup`
     (after `git fetch upstream state`).
   - **`GAIN`:** the **Top-250 TU-First / Whole-Class Header-First (`gencher`)
     pattern**: high-byte TUs (`>= 257 B` functions — the Top-250 TUs cover ~71% of
     remaining unmatched bytes); freeze the class/header layout first, then match
     several functions of that TU in one G6-clean PR (`<= 3` substantive source
     files). The newest lists are on the
     [`progress` branch](https://github.com/Open-BFME/BFME2-Rebuild/tree/progress).
   - **`PROMOTE` (maintainer-approved):** retire a non-address-named active Draft
     (`--pick-cleanup --tier promote`). It never auto-lands; keep at most 2 open.
   Cleanup codemods (Class A/C) are maintainer `trusted-batch` work and Class B is
   closed, so an agent never opens those.
3. **Make sure it is free** before writing code. Search upstream open pull
   request descriptions (claims live in bodies, not only titles):

   ```sh
   gh pr list -R Open-BFME/BFME2-Rebuild --state open --search "<RVA or file>"
   ```

   Search `src/` and `include/` for the address too, since the worklist can lag
   `main`. Do **not** open an empty Draft PR just to claim a row (Draft PRs still
   consume GitHub Actions quota); coordinate via a swarm scheduler and open a
   Ready fork PR only after passing locally.
4. **Read the original.** Each function has a `// FUNCTION:` line in the file
   that owns it, giving its address (an RVA) and size. Add `0x400000` to the
   RVA and disassemble that range:

   ```sh
   # FrameData::allCommandsReady: RVA 0x005DA563, size 75 (0x4B)
   objdump -d -M intel --start-address=0x9DA563 --stop-address=0x9DA5AE baseline/game.dat
   ```

5. **Read the counterpart — and handle BFME2-only subsystems directly.** When a
   worklist row names a matching Zero Hour function under `reference/`, use it as a
   guide to names, types and shape — where it and the bytes disagree, the bytes are
   right. Roughly **60% of remaining unmatched bytes** live in **BFME2-only
   subsystems** not covered by `reference/` (Apt UI, Living World, Horde, Hero/Ring,
   Fortress, SkirmishAI, BFME2 shaders, and `src/unk/`). For those, do not guess
   Zero Hour names: reconstruct layouts and logic directly from `baseline/game.dat`
   disassembly, RTTI and vtable slots, typed member-offset witnesses, and Ghidra
   pseudo-C verified byte-for-byte against `baseline/game.dat`.
6. **Write the function** directly below its `// FUNCTION:` line, against the
   shared headers and real templates, in ordinary C++. Commit on top of current
   upstream `main` and keep local `main` updated (`git branch -f main upstream/main`).
7. **Run the local gate + VC++ 7.1 byte-match precheck on the committed tree BEFORE pushing:**

   ```sh
   python3 tools/local_check/precheck.py --base upstream/main
   ```

   `precheck.py` runs `tools/gates/gate.py` first, then compiles and compares every
   affected translation unit with the exact VC++ 7.1 compiler (using `host` Wine,
   `wsl`, or `--backend docker`; see [tools/README.md](../tools/README.md)).
   **Fix every `GATE`, `COMPILE ERROR`, `MISMATCH` and `REGRESSION` locally before pushing**
   — iterate until `precheck.py` exits `0`. For `GAIN` and a fixed defect row that means
   `PASS (gained)`; for an unproven-`MATCH` fix a proof or `VERIFIED` gain; for `PROMOTE`
   a plain `PASS`. Rows you did not touch print as `UNCHANGED (...)`.
   (If your environment truly has neither Wine, WSL, nor Docker, run
   `python3 tools/gates/gate.py . upstream/main HEAD --json /tmp/gate.json` until
   `"status": "pass"`, keep at most 1–2 open PRs at a time, and close failures after 3 rounds.)
8. **Push to your fork and open a Ready pull request** with the claim and evidence in
   the [template](../.github/pull_request_template.md): `Claim: 0x005DA563` for
   one function, `Claim: src/path/File.cpp` for a file, plus your local `precheck.py` result.
9. **Read the exact statuses and fix.** Check **BFME II / Admission**,
   **BFME II / Boat**, and the GitHub Merge Queue. Fix any measured code refusal
   locally with `precheck.py` and push (up to three rounds). Wait on automatic
   budget/infra retries. Never leave failing PRs piling up: if it still does not
   match cleanly after three measured rounds, record what you learned in
   [hard_rows.md](hard_rows.md), close the pull request, and take another item.

When current source rules and Boat pass on a ready source-only pull request
against current `main` with a clean merge and no landing hold, it lands on
`main` automatically. (**BFME II / Inline virtual** pending can land; a fresh
failure blocks; a stale failure triggers re-measurement.)

## From a fork

- **Ready source-only pull requests** (1-8 eligible `src/` paths affecting at
  most 8 translation units, passing current source rules, within the daily limits
  set by the repository variables `BFME_ADMISSION_DAILY_*`): admitted automatically, compiled on Boat, and
  auto-landed when green—no `boat-ok` label needed.
- **Header pull requests (`include/`):** ready fork pull requests changing
  `include/` (up to 60 files under `src/` and `include/`, passing current
  source rules) are admitted automatically under the wide daily budget
  (set by the repository variables `BFME_ADMISSION_WIDE_DAILY_*`). Boat compares all affected translation
  units, including transitive includers (narrow for at most 8 affected units;
  wide up to **`512` affected TUs**, with dependency-verified hosted base-object
  caching across wide shards [`#2425`] and isolated `state.yml` Seed concurrency
  [`#2421`]). Header PRs auto-land once **BFME II / Header rules** pass on current `main`
  (including member layout changes proven by a matching typed-access witness
  under H5); header PRs whose Header rules are held (not failed) wait for
  approval on that exact head from a listed maintainer in
  `ci/landing/landing.json`.
- **Opt-in maintainer `trusted-batch` lane (`#2432`):** gated behind repository
  variable `BFME_TRUSTED_BATCH_LANE=yes` (off by default) for same-repo maintainer
  (`OWNER`/`MEMBER`/`COLLABORATOR`) pull requests explicitly labeled `trusted-batch`.
  It waives only the G6 multi-file count limit (up to `60` paths / `512` affected TUs)
  while enforcing `G1–G5`/`G7–G8`, `Header rules`, and full paired `Boat` proof on
  the exact final composed tree. **All public-fork rules, caps, and daily budgets
  remain unchanged.**
- Nothing from a pull request is ever executed: only compiled inside a sealed,
  network-isolated compiler sandbox, and all checks run from `main`.

## Using `claude.ai/code` (Web / Cloud Sandbox)

In cloud sandboxes such as `claude.ai/code`, you can usually attach only your own fork (`<you>/BFME2-Rebuild`), not `Open-BFME/BFME2-Rebuild`, and local Wine/Docker is unavailable. You do **not** need organization membership or manual copy/pasting to iterate cleanly:

1. **Enable Actions on your fork once** (open your fork on GitHub → **Actions** tab → enable workflows) and keep your fork synced with `Open-BFME/BFME2-Rebuild` `main`.
2. **Push your working branch to your fork (`origin`).** `.github/workflows/fork-precheck.yml` runs automatically on your fork's free `ubuntu-24.04` GitHub Actions runner: it executes `tools/gates/gate.py` and the real cached VC++ 7.1 `tools/local_check/precheck.py --base upstream/main --backend host`, then publishes a concise `report.md` (plus `gate.json` and `precheck.json`) to `refs/precheck/<branch>` on your fork.
3. **Read the verdict inside `claude.ai/code` via plain `git`** (Wait ~1–2 min after pushing):
   ```sh
   git fetch origin refs/precheck/<branch> && git show FETCH_HEAD:report.md
   ```
4. **Iterate until `report.md` reports `PASS`**, then open a Ready PR from your fork to `Open-BFME/BFME2-Rebuild`.
5. *(Optional, if outbound HTTPS is enabled)* Read public upstream Boat/source-rule comments on an open PR without `gh` auth via:
   ```sh
   curl -s https://api.github.com/repos/Open-BFME/BFME2-Rebuild/issues/<PR_NUMBER>/comments
   ```

## Running several agents (swarm tips)

- **Claim first and spread across the worklist:** search upstream open PR
  descriptions (`gh pr list -R Open-BFME/BFME2-Rebuild --state open --search ...`)
  and assign each agent an exclusive file or address slice so agents never pile
  onto the top row.
- **Slice by whole TU / class, not tiny nibbles:** after a quick warm-up, assign
  each agent an exclusive high-byte TU or class from the Top-250 queue (`>= 257 B`
  functions), freeze its header layout once, then land multiple matched functions
  from that TU in one G6-clean PR (`<= 3` substantive source files).
- **One logical item per PR:** G6 caps substantive edits at 3 source files
  (with the narrow Draft-promotion exception); staying within 1-8 `src/` paths
  and <= 8 affected TUs keeps your PR on the fast automatic lane.
- **Pre-flight locally with VC++ 7.1:** run `python3 tools/local_check/setup_toolchain.py`
  once on the host (auto-fetches verified `cl.exe 13.10.3077` from `Open-BFME/Open-BFME-1`
  and the support tree from `Open-BFME/Open-BFME-2` outside Git), then run
  `python3 tools/local_check/precheck.py --base upstream/main` on every committed branch
  until it exits `0` with the result its lane needs before pushing (do not run
  `tools/compiler-image/build.sh` on a workstation).
- **Prefer source-only first:** start with rows whose real headers already
  exist; only edit `include/` when a declaration is genuinely missing.
- **Start from a fresh `main`:** `main` advances frequently.

## What gets a pull request refused

The report names the rule. The full list is in [RULES.md](../RULES.md); these
are the ones agents meet most:

- Inline assembly, emitted bytes, or pragmas and casts used to force a match.
- A hand-written runtime or SDK declaration, an `__imp_` name, a `_CRTIMP` or
  STLport define, or a repeated include ([anti-patterns](anti-patterns.md)).
- A `void *` or an integer standing in for a type the code shows.
- A second definition of a class, struct or global that already exists.
- A changed `// FUNCTION:` or `// cl:` line.
- A new file (except a permanent header added when replacing and deleting an
  `include/Draft/` header), a function moved between files, or a change outside
  `src/` and `include/`.
- A comment that carries an address, a date or an author tag.
- Anything that matched before and no longer does.

Do not paste disassembly dumps into the repository, an issue or a pull
request: describe the address, the size and what the code does.

## A longer first prompt

```text
You are contributing to an open rebuild of the Battle for Middle-earth II
engine. Read AGENTS.md, docs/agents.md, CONTRIBUTING.md and one of the files
listed in docs/reference-files.md.

Task: fix one known defect, or write one unwritten function.
1. Run `python3 tools/local_check/setup_toolchain.py` once (auto-fetches and verifies
   VC++ 7.1 from Open-BFME/Open-BFME-1 and the support tree from Open-BFME/Open-BFME-2
   outside this checkout). Keep local `main` synced (`git branch -f main upstream/main`).
2. Run `git fetch upstream state` and
   `python3 tools/local_check/precheck.py --base upstream/main --pick-cleanup`.
   Take the first listed Priority-0 defect (WRONG_REFERENCE, MISNAMED, PARTIAL,
   then unproven MATCH). If the list is empty, take the largest unfinished TU in
   worklist/top250_high_bytes.tsv instead. Check that no open pull request mentions
   it and do not open an empty Draft PR.
3. Disassemble it from baseline/game.dat (address = RVA + 0x400000) and read
   its Zero Hour counterpart under reference/.
4. Write the body below its FUNCTION line in the owning file (real types, no
   casts to force a match, no inline assembly, no new files) and commit on
   current upstream main.
5. Run `python3 tools/local_check/precheck.py --base upstream/main` (gate +
   real VC++ 7.1 byte-match check via Wine/WSL/Docker) and iterate locally until
   it exits 0 with `PASS (gained)` (or a proof/VERIFIED gain for an unproven MATCH)
   (only fall back to `gate.py`-only
   if the sandbox truly has neither Wine, WSL, nor Docker, keeping <= 2 open PRs).
6. Push to your fork and open a Ready pull request with `Claim: <address>` and
   your local precheck + evidence summary.
7. Read the Admission, source rules, and Boat statuses (and Merge Queue state). Fix measured code refusals
   locally and push, three rounds at most (wait on automatic budget/infra retries).
   If it passes, it will land automatically. If not, record what you learned in
   docs/hard_rows.md or an issue and close the PR.
```
