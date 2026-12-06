# Nightly build of main 4326effa05: **FAIL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | failure: 1317 of 1317 files compiled, 303 match completely |
| Linking | 2,538 of 6,729 names our written code refers to are provided (37.7%); 4,191 missing, 5 defined twice |
| Whole program | 8,283 of 41,567 functions of the original program are defined (19.9%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 4.8 to 7.5 min; median batch of 8 files 15.3 to 23.0 s across machines.
Wall time 310.6 min; runner minutes by stage {"compile": 103.3, "publish": 0.0}.
