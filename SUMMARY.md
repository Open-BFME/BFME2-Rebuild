# Nightly build of main bf20e239db: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 2534 of 2534 files compiled, 674 match completely |
| Linking | 5,748 of 10,530 names our written code refers to are provided (54.6%); 4,782 missing, 19 defined twice |
| Whole program | 15,096 of 41,564 functions of the original program are defined (36.3%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 4.5 to 9.7 min; median batch of 8 files 19.3 to 43.7 s across machines.
Wall time 26.5 min; runner minutes by stage {"compile": 171.7, "publish": 0.0}.
