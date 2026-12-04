# Nightly build of main e1c2e24774: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 1100 of 1102 files compiled, 260 match completely |
| Linking | not measured this run: expected one object for each of 1102 source files; found 1100 |
| Linking shown | 1,600 of 4,668 from the earlier run of 2026-12-03 (commit 9612414ada); the newest run did not measure it |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 5.2 to 22.6 min; median batch of 8 files 17.4 to 51.7 s across machines.
Wall time 522.6 min; runner minutes by stage {"compile": 162.3}.
