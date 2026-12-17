# Local checks on a pinned revision

Use a clean checkout on the build worker. Assign different source files to different workers and coordinate changes to shared headers. Check current claims and open pull requests before editing.

## Setup and verify the committed change

Run toolchain setup once (`setup_toolchain.py`), commit the intended files, and check the final pair against a current upstream base with `precheck.py`:

```sh
python3 tools/local_check/setup_toolchain.py
report=$(mktemp)
python3 tools/local_check/precheck.py --base upstream/main --json "$report"
```

Require the claimed gain and check credit, proof, object verification, compile errors and source findings across the entire result. Repeat after rebasing or combining edits. The hosted checks decide whether a contribution can land.

## Worker settings

Small host checks can judge both revisions at once when the combined number of units fits in `JUDGE_WORKERS` and every affected source changed or `JUDGE_CACHE=0`. Host permits still apply. Set `BFME_PRECHECK_SERIAL=1` to run the sides in sequence on a memory-constrained machine. If Wine setup was interrupted, let other users of the same prefix finish before retrying.
