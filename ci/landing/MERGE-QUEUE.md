# Landing with GitHub's Merge Queue

All pull requests land through GitHub's native Merge Queue (`ci/queue/enqueue.py`, `.github/workflows/enqueue.yml`, `.github/workflows/merge-queue-boat.yml`, and `.github/workflows/rules.yml`).

- Eligible PRs with passing `BFME II / Boat` and `BFME II / source rules` (plus header approval for `include/` edits) are enqueued with their exact `expectedHeadOid` via GraphQL `enqueuePullRequest`.
- GitHub builds a queue commit (`merge_group: types: [checks_requested]`) and runs `rules.yml` (`BFME II / source rules`) and `merge-queue-boat.yml` (`BFME II / Boat`), checking out tools from `github.event.merge_group.base_sha` and comparing base to the queue head.
- Hold rules exclude drafts, `.github/` changes, `landing-hold` labels, `CHANGES_REQUESTED` reviews, and protected canary PRs (`#3`, `#4`, `#21`, `#27`, `#29`).

## Rulesets on `main`

`main` carries two rulesets:
1. A no-force-push / no-deletion ruleset with no bypass.
2. The queue landing ruleset ([`ruleset-main-queue.json`](ruleset-main-queue.json)): pull-request squash merges via Merge Queue requiring GitHub Actions (integration `15368`) checks `BFME II / Boat` and `BFME II / source rules`.

Apply with:
```sh
gh api -X PUT repos/Open-BFME/BFME2-Rebuild/rulesets/<landing ruleset id> --input ci/landing/ruleset-main-queue.json
```

## Header approval in the queue

`ci/queue/enqueue.py` verifies `BFME II / Header rules` (or an approval from `ci/landing/landing.json`) before enqueueing any PR that touches `include/`, and queues wide PRs solo on an empty merge queue.
