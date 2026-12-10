# Nightly build of main 4a1e2e0397: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 2531 of 2531 files compiled, 702 match completely |
| Linking | 5,760 of 10,350 names our written code refers to are provided (55.7%); 4,590 missing, 26 defined twice |
| Whole program | 15,581 of 41,564 functions of the original program are defined (37.5%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 2.8 to 9.3 min; median batch of 8 files 12.1 to 38.5 s across machines.
Wall time 28.5 min; runner minutes by stage {"compile": 137.8}.
