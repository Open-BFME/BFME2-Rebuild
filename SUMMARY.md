# Nightly build of main b7ad5f397f: **PARTIAL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | success: 3242 of 3242 files compiled, 880 match completely |
| Linking | 8,173 of 12,536 names our written code refers to are provided (65.2%); 4,363 missing, 50 defined twice |
| Whole program | 20,009 of 41,563 functions of the original program are defined (48.1%) |
| Link and play | not live yet: the private game image for this stage is not configured |

Compile shards took 4.5 to 7.2 min; median batch of 8 files 20.0 to 31.5 s across machines.
Wall time 27.4 min; runner minutes by stage {"compile": 187.2}.
