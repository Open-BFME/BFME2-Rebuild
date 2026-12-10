# Nightly build of main f37e3db6f2: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 3139 of 3139 files compiled, 846 match completely |
| Linking | 7,704 of 12,121 names our written code refers to are provided (63.6%); 4,417 missing, 43 defined twice |
| Whole program | 19,151 of 41,564 functions of the original program are defined (46.1%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 4.7 to 9.6 min; median batch of 8 files 20.7 to 44.6 s across machines.
