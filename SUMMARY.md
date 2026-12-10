# Nightly build of main 1eaf3011b9: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 1516 of 1516 files compiled, 384 match completely |
| Linking | 2,457 of 6,975 names our written code refers to are provided (35.2%); 4,518 missing, 16 defined twice |
| Whole program | 9,246 of 41,564 functions of the original program are defined (22.2%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 2.9 to 5.0 min; median batch of 8 files 11.5 to 16.3 s across machines.
Wall time 12.0 min; runner minutes by stage {"compile": 132.9}.
