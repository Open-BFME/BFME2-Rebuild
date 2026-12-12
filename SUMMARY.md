# Nightly build of main 42ca7498fc: **PARTIAL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | success: 3242 of 3242 files compiled, 910 match completely |
| Linking | 8,396 of 12,915 names our written code refers to are provided (65.0%); 4,519 missing, 52 defined twice |
| Whole program | 20,388 of 41,563 functions of the original program are defined (49.1%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 4.5 to 7.8 min; median batch of 8 files 19.4 to 31.9 s across machines.
Wall time 27.3 min; runner minutes by stage {"compile": 203.3}.
