# Nightly build of main 983f8b015a: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 1195 of 1195 files compiled, 329 match completely |
| Linking | 2,015 of 5,952 names our written code refers to are provided (33.9%); 3,937 missing, 1 defined twice |
| Whole program | 7,144 of 41,564 functions of the original program are defined (17.2%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 4.7 to 14.4 min; median batch of 8 files 18.2 to 25.7 s across machines.
Wall time 500.7 min; runner minutes by stage {"compile": 118.2, "publish": 0.0}.
