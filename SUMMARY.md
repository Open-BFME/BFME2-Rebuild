# Nightly build of main 1f38d12c78: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 1202 of 1202 files compiled, 296 match completely |
| Linking | 2,011 of 5,844 names our written code refers to are provided (34.4%); 3,833 missing, 2 defined twice |
| Whole program | 7,303 of 41,568 functions of the original program are defined (17.6%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 4.9 to 7.7 min; median batch of 8 files 17.2 to 24.2 s across machines.
Wall time 373.1 min; runner minutes by stage {"compile": 94.7}.
