# Nightly build of main d4b755ce67: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 0 of 0 files compiled, 0 match completely |
| Linking | not measured this run |
| Linking shown | 8,650 of 13,098 from the earlier run of 2026-12-30 (commit d4b755ce67); the newest run did not measure it |
| Hybrid link (public inputs) | not measured this run: expected 32 compile shards to link; found 0 |
| One-definition census | 1 names defined differently in two files (7,187 files, 6,032 definitions) |
| Link and play | not live yet: the private game image for this stage is not configured |

Wall time 7.6 min; runner minutes by stage {"compile": 3.3, "publish": 0.0, "hybrid_link": 0.3}.
