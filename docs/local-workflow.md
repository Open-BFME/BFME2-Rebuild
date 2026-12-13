# Fast local checks on a pinned revision

Use a clean checkout on the build worker. Choose a commit before looking up a
function. Assign different source files to different workers and coordinate
changes to shared headers. Check current claims and open pull requests before
editing.

## Find a function

Build the index once per revision. Use a private scratch directory outside the
checkout. For example, these commands find a function and list its callers.

```sh
rev=$(git rev-parse HEAD)
scratch=$(mktemp -d)
nav=tools/local_check/navigate.py
db="$scratch/functions.db"
python3 "$nav" --db "$db" --rev "$rev" build
python3 "$nav" --db "$db" --rev "$rev" find --limit 6 \
    context:0x003A0776 name:GameTextTable::readSTR callers:0x003A0776
```

For repeated lookups, pipe one JSON request per line into a single process.
Each reply belongs to the requested commit. Close the stream before changing
revisions.

```sh
printf '{"revision":"%s","query":"%s","limit":6}\n' \
    "$rev" context:0x003A0776 "$rev" decl:GameTextTable::readSTR |
    python3 "$nav" --db "$db" --rev "$rev" serve
```

Use `va:` for absolute addresses and `context:` for an interior RVA.
Check ambiguous names, decoder coverage and declarations in the actual header.
Use `--refresh-from` only for navigation across supported edits. A refreshed
view has no measurement status. For measured results, load a compatible
snapshot at the exact revision with `build --state` or recheck on a worker.

## Inspect an edit

Run the toolchain setup once on a Linux worker with Wine. The resident session
uses private scratch storage and a private Wine prefix. It holds one host run
slot until you close stdin or the idle limit expires.

```sh
python3 tools/local_check/setup_toolchain.py
python3 tools/local_check/focus.py --serve --rev "$rev" --idle-seconds 300
```

Send a single `rva`, or group two to four owned RVAs from one source file in
`rvas`. For example, this request compiles one source file and reports both
targets in order.

```json
{"tu":"src/Code/GameEngine/Source/Common/System/UnicodeString.cpp","rvas":["0x000057D0","0x000057F1"],"compare_baseline":true}
```

For a worktree edit, add `"dirty":true` and a `dirty_paths` array containing
the edited source path and any intended header changes. Check the returned
source hash and ignored paths. Read each reply's `exit_code` and target
status. With `compare_baseline`, also check changes to unrequested functions,
emitted code and whole-file health. The first comparison can require a second
compile to establish the clean baseline. The session can reuse that baseline
while its inputs are unchanged.

## Verify the committed change

Close the session, commit the intended files, and check the final pair against
a current upstream base. Keep only one full check in flight for each pair.
Use a distinct report path for every run.

```sh
report=$(mktemp)
python3 tools/local_check/precheck.py --base upstream/main --json "$report"
```

Require the claimed gain and check credit, proof, object verification,
compile errors and source findings across the entire result. Repeat after
rebasing or combining edits. Interactive checks grant no credit. The hosted
checks decide whether a contribution can land.

## Worker settings

Small host checks can judge both revisions at once when the combined number
of units fits in `JUDGE_WORKERS` and every affected source changed or
`JUDGE_CACHE=0`. Host permits still apply. Set `BFME_PRECHECK_SERIAL=1` to
run the sides in sequence on a memory-constrained machine. If Wine setup was
interrupted, let other users of the same prefix finish before retrying.
