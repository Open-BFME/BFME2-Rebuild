# Nightly build of main d4b755ce67: **PARTIAL**

The nightly job compiles every source file, substitutes each file whose functions all match the original into the original program's link, links that image, plays it and compares the game state with the original program's recording, frame by frame.

| Stage | Result |
| --- | --- |
| Compile | success: 3242 of 3242 files compiled, 1018 match completely |
| Linking | 8,650 of 13,098 names our written code refers to are provided (66.0%); 4,448 missing, 45 defined twice |
| Static providers | 7,385 of 13,098 names have direct candidates with consistent metadata. 25 have conflicting definitions and 9 are ambiguous. 42 have multiple candidates. Actual linker selection remains untested here. |
| Whole program | 20,762 of 41,563 functions of the original program are defined (50.0%) |
| Hybrid link (public inputs) | image linked: 839 of 1018 matching files substituted (9348 functions), 0 unresolved, 0 duplicate names, 0 blocking size findings |
| Emission forcers | 0 redundant candidates, 184 held, 1 dead in source (rebuilt-objects-only) |
| One-definition census | 1 names defined differently in two files (7,187 files, 6,032 definitions) |
| Link and play | not live yet: the private game image for this stage is not configured |

Wall time 34.3 min; runner minutes by stage {"compile": 157.1, "publish": 0.0, "hybrid_link": 12.9}.
