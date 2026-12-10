# Nightly build of main f37e3db6f2: **PARTIAL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | success: 3241 of 3241 files compiled, 872 match completely |
| Linking | 8,098 of 12,425 names our written code refers to are provided (65.2%); 4,327 missing, 49 defined twice |
| Whole program | 19,817 of 41,564 functions of the original program are defined (47.7%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 4.7 to 9.6 min; median batch of 8 files 20.7 to 44.6 s across machines.
