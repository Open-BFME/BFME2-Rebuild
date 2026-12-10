# Nightly build of main 4a1e2e0397: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 2428 of 2428 files compiled, 666 match completely |
| Linking | not measured this run: expected one object for each of 2428 source files; found 2325 |
| Linking shown | 1,826 of 5,485 from the earlier run of 2026-12-09 (commit 62b2a3f643); the newest run did not measure it |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 2.8 to 9.3 min; median batch of 8 files 12.2 to 38.5 s across machines.
Wall time 12.1 min; runner minutes by stage {"compile": 151.5, "publish": 0.0}.
