# Nightly build of main 416d05a693: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 994 of 994 files compiled, 256 match completely |
| Linking | 1,520 of 5,363 names our written code refers to are provided (28.3%); 3,843 missing, 4 defined twice |
| Whole program | 6,063 of 41,564 functions of the original program are defined (14.6%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 8.0 to 29.5 min; median batch of 8 files 19.8 to 66.1 s across machines.
Wall time 840.5 min; runner minutes by stage {"compile": 221.1, "publish": 0.0}.
