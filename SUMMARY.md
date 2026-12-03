# Nightly build of main 9612414ada: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 1200 of 1200 files compiled, 234 match completely |
| Linking | 1,600 of 4,668 names our written code refers to are provided (34.3%); 3,068 missing, 1 defined twice |
| Whole program | 6,363 of 41,568 functions of the original program are defined (15.3%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 6.7 to 19.6 min; median batch of 8 files 18.5 to 59.6 s across machines.
Wall time 399.6 min; runner minutes by stage {"compile": 189.9}.
