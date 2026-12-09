# Nightly build of main 62b2a3f643: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 1010 of 1010 files compiled, 271 match completely |
| Linking | 1,826 of 5,485 names our written code refers to are provided (33.3%); 3,659 missing, 2 defined twice |
| Whole program | 6,543 of 41,564 functions of the original program are defined (15.7%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 8.4 to 18.6 min; median batch of 8 files 24.3 to 71.8 s across machines.
Wall time 363.6 min; runner minutes by stage {"compile": 192.2}.
