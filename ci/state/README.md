# Main state on the `state` branch

`ci/managed-state/` (workflow `.github/workflows/state.yml`, "Measure protected main state")
measures every source file of each main commit, re-measuring only the files a commit can
affect and carrying the rest from the previous commit. This directory publishes those
measurements and checks them.

| File | Used by | Does |
| --- | --- | --- |
| `resolve.py` | `state-publish.yml` | chooses the measurement run to publish, or says why there is none |
| `publish.py` | `state-publish.yml` | checks the measurement against the commit's list of source files and writes one commit to `state` |
| `layout.py` | both | the per-file format (see `STATE-BRANCH.md`), split and join |
| `store.py` | both | plain Git access to the `state` branch |
| `parity.py` | `state-parity.yml` | every night, no compiler job: the nightly build's fresh verdicts of every source file must equal the state records (`compare-nightly`); by hand: a measured sample, or a full recompute that must equal the published state byte for byte |
| `tests/` | anyone | offline tests: `python3 -B -m unittest discover -s ci/state/tests -v` |

Switch: repository variable `BFME_STATE_BRANCH_ENABLED=yes` (publication); the parity check also
needs `BFME_STATE_WORKFLOW_ENABLED=yes` and `BFME_STATE_BUDGET_JOBS` (the measurement's own switches).

The nightly parity check spends no compiler job. The nightly build (`nightly.yml`) compiles and judges
every source file of one main commit from nothing; `parity.py compare-nightly` reads those verdicts from
the run's compile shards. A state of exactly that commit is compared in every file. Otherwise the nearest
state before and after the commit are used, and a file is compared with one of them only when nothing
that can change its verdict differs between the two commits: its source, its `expected/` record, a file
its compile receipt says it includes, a same-named file added or removed under `src/` or `include/`, or
anything under `config/`, `tools/judge/`, `ci/managed-check/`, `ci/managed-nt2/` or `baseline/`. The run
log gives the number compared and the number left out. `workflow_dispatch` with `sample` or `full` still
measures on the compiler image.

The comparison is never weakened by what the shards say about themselves. Every shard must record the
commit of the selected nightly run (`--sha`), one checker hash and one explicit boolean `row_detail`;
shards that disagree, name another commit or carry malformed metadata stop the check with an error (the
parity alarm is raised), and shards from before `row_detail` existed compare nothing. A compile receipt
that is not in its expected form, or that lists no header unless the source is read and holds no
preprocessor directive at all, is not trusted: that file counts as changed by any change under `src/` or
`include/` and is left out of a comparison with a neighbouring state.

After a landing pushed with the Actions token (which starts no workflow), start the measurement
with `workflow_dispatch` of `state.yml`; publication follows by itself (`workflow_run`, with a
30-minute schedule as a fallback).

Failures open one issue each through `ci/alarms/alarm.py`: `state-measure`, `state-publish`,
`state-stale`, `state-parity`. Each closes by itself when the same job next succeeds.
To test the alarm, run "Publish main state" by hand with `drill` ticked: the run must fail and the
issue "Alarm: Main state could not be published" must open; the next ordinary run closes it.

## Merge queue refreshes

The first attempt of a merge queue push verifies the repository, main ref,
workflow revision, queue actor and event sender. The planning job asks the
Actions bot for one incremental refresh on main. The request includes the
originating run ID. Leave the internal `queue_run` field empty on manual runs.

The receiving job checks that the source run was a merge queue push on the
same revision. A superseded request exits before scheduling the compiler.
Once admitted, the batch may finish if the same commit is still on main
within the carry window. Newer landings can replace pending work. They
cannot cancel the running batch. The publisher keeps the newer revision.

If the previous evidence is unavailable or the routine cap would be
exceeded, inspect the planning error. The queue path cannot bootstrap,
retry itself or start a full seed. A failed run uses the existing measurement
alarm. A maintainer can request a bounded refresh after resolving the cause.

## Run a bounded refresh

When only incremental work is approved, use the explicit guard on the current main branch.

```sh
gh workflow run state.yml --ref main -f seed=false -f incremental_only=true
```

This request defers to an active seed. It requires reusable evidence from an
exact ancestor and a plan within the routine job cap. If either requirement
fails, planning stops before measurement and cannot start an automatic seed.
Check the plan log for the measured and reused unit counts, then confirm that
the published index names the requested main commit.

## Recovery & alarms

- Alarm issues are filed with the **`alarm`** label (not `ci-alarm`) and close automatically on the
  next successful run of the corresponding workflow.
- If a maintainer push changes global configuration or headers without a pinned incremental transition
  in `ci/managed-state/state_delta.py` and hits `BFME_STATE_BUDGET_JOBS`, either add the pinned
  transition (preferred, keeps the refresh incremental) or run `state.yml` via `workflow_dispatch`
  with `seed=true` (temporarily raising `BFME_STATE_BUDGET_JOBS` if a full refresh is intentional).
