# Battle for Middle-earth II rebuild: progress

How much of the original game (version 1.06) has been rebuilt as source code that compiles back to the same machine code. Measured automatically after every change; nobody edits this page.

Measured **23 December 2026**. The code figures describe commit [`3592ede1b667`](https://github.com/Open-BFME/BFME2-Rebuild/commit/3592ede1b66776112dda7eaf330278abee943c35) (23 December 2026, 18:30 UTC); the build checks run every day.

![Progress](progress.svg)

## The figures

![The four figures](detail.svg)

**Byte match**: `█████████░░░░░░░░░░░` 44.0% (2,788,002 of 6,333,397 bytes)  
How much of the original game's code, by size, our source code compiles back to byte for byte.

**Linking**: `█████████████░░░░░░░` 66.0% (8,645 of 13,095 names)  
How many of the names the game needs to be assembled into one program our source already provides.
Measured by the daily build of commit [`5b8bf079f3fe`](https://github.com/Open-BFME/BFME2-Rebuild/commit/5b8bf079f3fee0f941ad82386da1ee60b41b0f5e) (22 December 2026), which can be newer or older than the commit the other figures describe.

**Code proven**: `██████░░░░░░░░░░░░░░` 32.0% (2,029,422 of 6,333,397 bytes)  
How much of the code, by size, is byte-matched and also confirmed at every place it refers to other code or data, so the match cannot be a coincidence.

**Finished functions**: `███████░░░░░░░░░░░░░` 33.8% (14,062 of 41,563 functions)  
Functions that are proven, sit in a properly named source file, and belong to a class declared in a final header. Counted in functions, not bytes: small functions are often finished first, so this figure can be ahead of the byte figures.

## Does the rebuilt game run?

Nightly build of commit [`5b8bf079f3fe`](https://github.com/Open-BFME/BFME2-Rebuild/commit/5b8bf079f3fee0f941ad82386da1ee60b41b0f5e) (22 December 2026): Compiles; the game run is not live yet (3,242 of 3,242 source files compile, 1,018 of them match the original completely).

- Starts: not run yet
- Reaches the main menu: not run yet
- Plays a skirmish: not run yet
- Equals the original game: not run yet
- Saves and loads: not run yet

## By part of the game

Byte match, by size, in each part of the source tree, largest part first.

| Part | Byte match | Bar |
| --- | ---: | --- |
| Game engine: GameLogic | 41.5% (630,791 of 1,520,457 bytes) | `████████░░░░░░░░░░░░` |
| Game libraries | 64.6% (707,177 of 1,094,874 bytes) | `█████████████░░░░░░░` |
| Game engine: GameClient | 36.9% (314,355 of 851,114 bytes) | `███████░░░░░░░░░░░░░` |
| Platform layer: W3DDevice | 34.3% (182,465 of 531,547 bytes) | `███████░░░░░░░░░░░░░` |
| Game engine: Common | 52.3% (161,578 of 308,657 bytes) | `██████████░░░░░░░░░░` |
| Game engine: GameNetwork | 59.6% (129,500 of 217,464 bytes) | `████████████░░░░░░░░` |
| GameSpy SDK (online library) | 100.0% (105,336 of 105,372 bytes) | `████████████████████` |
| Platform layer: MilesAudioDevice | 6.5% (4,187 of 64,798 bytes) | `█░░░░░░░░░░░░░░░░░░░` |
| Lua 4.0.1 (scripting library) | 96.9% (61,576 of 63,532 bytes) | `███████████████████░` |
| FESL (EA online library) | 7.2% (3,051 of 42,125 bytes) | `█░░░░░░░░░░░░░░░░░░░` |
| STLport 4.6 (C++ library) | 86.4% (28,029 of 32,452 bytes) | `█████████████████░░░` |
| nbench (benchmark library) | 78.1% (20,540 of 26,290 bytes) | `████████████████░░░░` |
| zlib 1.1.4 (compression library) | 100.0% (23,719 of 23,719 bytes) | `████████████████████` |
| ppmalloc 1.26.11 (memory allocator) | 1.0% (147 of 14,445 bytes) | `░░░░░░░░░░░░░░░░░░░░` |
| LZHL 1.0 (compression library) | 99.7% (7,125 of 7,150 bytes) | `████████████████████` |
| Platform layer: Win32Device | 65.3% (1,790 of 2,742 bytes) | `█████████████░░░░░░░` |
| Not yet placed in a named file | 30.8% (406,636 of 1,322,102 bytes) | `██████░░░░░░░░░░░░░░` |
| Not yet assigned to any file | 0.0% (0 of 104,557 bytes) | `░░░░░░░░░░░░░░░░░░░░` |

Provisional class declarations still in use (files under `include/Draft/` that some source file includes): 48. Each should become a final header.

## Clean scoreboard

Byte-matched functions whose name comes from an allowlisted evidence family (`N:ledger`, `X:retail PE exports`, `X:proven`, `S:strong`, `L:vendored=`) and has no placeholder shape, split by proof and by placement. The four cells are disjoint and add up to the total. Descriptive (`D:`) names are left out. Policy version 1, checker `8adf605152d6`.

**Clean matched**: `███████░░░░░░░░░░░░░` 33.4% (2,115,386 of 6,333,397 bytes), 14,906 functions

| Cell | Clean matched |
| --- | ---: |
| Proven, in a named file | 20.3% (1,282,627 of 6,333,397 bytes), 9,620 functions |
| Proven, in `src/unk/` | 4.3% (269,691 of 6,333,397 bytes), 2,454 functions |
| Not yet proven, in a named file | 8.0% (506,863 of 6,333,397 bytes), 2,378 functions |
| Not yet proven, in `src/unk/` | 0.9% (56,205 of 6,333,397 bytes), 454 functions |
| Subtotal proven | 24.5% (1,552,318 of 6,333,397 bytes), 12,074 functions |
| Subtotal not yet proven | 8.9% (563,068 of 6,333,397 bytes), 2,832 functions |

Adjusted for emission forcers: historical (nightly 5b8bf079f3fe): not applied to this commit (the retained reference-base projection is not complete and bound). Historical is the normal case; the figure above is unadjusted.

Ceiling of the allowlisted, placeholder-free functions: 63.8% (4,043,503 of 6,333,397 bytes), 19,765 functions (62.2% (3,936,397 of 6,333,397 bytes), 19,673 functions in the 3,241 files the state measures).

Since commit `e95e88ed68aa`: 0 functions entered, 0 left, 0 changed proof, 0 changed placement, 0 changed both.

Partial-match drift, in tenths of a percent: 0 lost against the activation snapshot, 0 against each function's best since the last reset. Pull-request holds and refusals: unavailable (only landed commits are measured here).

Functions the original program exports by name: 425 owned by address (35,436 bytes; 266 matched), 419 by their exact name, of 1,964 exports at 1,396 addresses.

Class data members: 0 named from the reviewed table of 22,969 (0.00%; table present), 3,021 still named by their offset, 19,948 with a descriptive name not yet verified.

`include/Draft/` headers: 48 in use as the pull-request check counts them; 46 included directly from outside `include/Draft/`, 2 reached only through other Drafts, 1,858 unused (deferred retirements).

## Over time

![Progress over time](history.svg)

| Commit | Date | Byte match | Linking | Proven | Finished |
| --- | --- | ---: | ---: | ---: | ---: |
| [`3592ede1b667`](https://github.com/Open-BFME/BFME2-Rebuild/commit/3592ede1b66776112dda7eaf330278abee943c35) | 23 December 2026, 18:30 UTC | 44.02% | 66.02% (build `5b8bf07`) | 32.04% | 33.83% |
| [`e95e88ed68aa`](https://github.com/Open-BFME/BFME2-Rebuild/commit/e95e88ed68aaf7d57b494eea64cae1d4ac872ebf) | 23 December 2026, 18:27 UTC | 44.02% | 66.02% (build `5b8bf07`) | 32.04% | 33.83% |
| [`469c2f3cd65d`](https://github.com/Open-BFME/BFME2-Rebuild/commit/469c2f3cd65d734ae50bd1f2973e5404e6e10517) | 23 December 2026, 06:06 UTC | 44.02% | 66.02% (build `5b8bf07`) | 32.04% | 33.83% |
| [`9f6aace27e87`](https://github.com/Open-BFME/BFME2-Rebuild/commit/9f6aace27e873d2b3433f417f55344fd3088037d) | 23 December 2026, 05:42 UTC | 44.01% | 66.02% (build `5b8bf07`) | 32.04% | 33.83% |
| [`23f8e6045ce6`](https://github.com/Open-BFME/BFME2-Rebuild/commit/23f8e6045ce6955852893af353075a8fd7f2453b) | 22 December 2026, 23:29 UTC | 44.01% | 66.02% (build `5b8bf07`) | 32.04% | 33.83% |
| [`5b8bf079f3fe`](https://github.com/Open-BFME/BFME2-Rebuild/commit/5b8bf079f3fee0f941ad82386da1ee60b41b0f5e) | 22 December 2026, 08:33 UTC | 44.01% | 66.02% | 32.03% | 33.83% |
| [`5edee5a6b917`](https://github.com/Open-BFME/BFME2-Rebuild/commit/5edee5a6b917e5a56063bd8e18403e75bfa2214c) | 22 December 2026, 08:00 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`ed209941fff1`](https://github.com/Open-BFME/BFME2-Rebuild/commit/ed209941fff1f49eef2ee2f634f960a0c1d9bd52) | 22 December 2026, 07:53 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`6bd3b353c1f6`](https://github.com/Open-BFME/BFME2-Rebuild/commit/6bd3b353c1f6d0562767bb0f9b58c000196e40ae) | 22 December 2026, 07:50 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`51264673d1ba`](https://github.com/Open-BFME/BFME2-Rebuild/commit/51264673d1baaa2edac07658f86a055a60fbf29a) | 22 December 2026, 07:46 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`6ea8a57717f3`](https://github.com/Open-BFME/BFME2-Rebuild/commit/6ea8a57717f3a0930a4aa0ef2b2f172872358891) | 22 December 2026, 07:38 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`e1fcdcff0b66`](https://github.com/Open-BFME/BFME2-Rebuild/commit/e1fcdcff0b667cf918359e0b7d839b80883d4890) | 22 December 2026, 07:33 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`90388189b365`](https://github.com/Open-BFME/BFME2-Rebuild/commit/90388189b365d8b41a81fccf9d2699f24f42e590) | 22 December 2026, 07:25 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`3c98b5755773`](https://github.com/Open-BFME/BFME2-Rebuild/commit/3c98b5755773092e0adab5c24dfb3c17bc73a8b7) | 22 December 2026, 07:17 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`ded57116b586`](https://github.com/Open-BFME/BFME2-Rebuild/commit/ded57116b58635c0fc21f1a8e3894dd00fea1014) | 22 December 2026, 07:13 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`791818727ff7`](https://github.com/Open-BFME/BFME2-Rebuild/commit/791818727ff7de0fb78edfe32f63f2b4d78a7425) | 22 December 2026, 06:34 UTC | 44.01% | 65.94% (build `229ce00`) | 32.03% | 33.83% |
| [`229ce0054e05`](https://github.com/Open-BFME/BFME2-Rebuild/commit/229ce0054e055a8a4a3e2f55e886466a174c773c) | 21 December 2026, 22:32 UTC | 44.01% | 65.94% | 32.03% | 33.83% |
| [`89de97c47204`](https://github.com/Open-BFME/BFME2-Rebuild/commit/89de97c47204b528a9e7ff12f8b458999c2085b6) | 20 December 2026, 14:28 UTC | 44.01% | 65.94% | 32.03% | 33.83% |
| [`2cd9418792bb`](https://github.com/Open-BFME/BFME2-Rebuild/commit/2cd9418792bbdd380b80494d670a6e1727896f92) | 20 December 2026, 07:22 UTC | 44.01% | 65.97% (build `bba8826`) | 32.03% | 33.82% |
| [`685c2da60cfb`](https://github.com/Open-BFME/BFME2-Rebuild/commit/685c2da60cfbe4c1b13a5466e7406ffe98a22366) | 20 December 2026, 07:21 UTC | 44.01% | 65.97% (build `bba8826`) | 32.03% | 33.82% |
| [`19e7ea852ad3`](https://github.com/Open-BFME/BFME2-Rebuild/commit/19e7ea852ad3cb269a7be9ecae77d99c6b5c58df) | 20 December 2026, 01:37 UTC | 44.00% | 65.97% (build `bba8826`) | 32.03% | 33.82% |
| [`e38f97b5a5ac`](https://github.com/Open-BFME/BFME2-Rebuild/commit/e38f97b5a5ace688962ab4a891b0aae216268065) | 20 December 2026, 01:34 UTC | 44.00% | 65.97% (build `bba8826`) | 32.03% | 33.82% |
| [`9fcb4ec7a053`](https://github.com/Open-BFME/BFME2-Rebuild/commit/9fcb4ec7a053dd764563661cca8119d4a5bec9d8) | 20 December 2026, 01:31 UTC | 44.00% | 65.97% (build `bba8826`) | 32.03% | 33.82% |
| [`bba88260cbfd`](https://github.com/Open-BFME/BFME2-Rebuild/commit/bba88260cbfd8a0c3351ea3ed5a510ab91a2d601) | 19 December 2026, 10:19 UTC | 44.00% | 65.97% | 32.03% | 33.82% |
| [`a3ece2baa176`](https://github.com/Open-BFME/BFME2-Rebuild/commit/a3ece2baa1760724e541c24f15f6138c7831436c) | 19 December 2026, 10:19 UTC | 44.00% | 65.99% (build `90b010b`) | 32.03% | 33.82% |
| [`2a9513b9729f`](https://github.com/Open-BFME/BFME2-Rebuild/commit/2a9513b9729f5d01348396b777b7aeb5cef94187) | 19 December 2026, 07:41 UTC | 44.00% | 65.99% (build `90b010b`) | 32.03% | 33.82% |
| [`14f1e92bbca1`](https://github.com/Open-BFME/BFME2-Rebuild/commit/14f1e92bbca1c0deab436e1136d4f72e471bdfa1) | 19 December 2026, 07:39 UTC | 44.00% | 65.99% (build `90b010b`) | 32.03% | 33.82% |
| [`f2df6f392e8f`](https://github.com/Open-BFME/BFME2-Rebuild/commit/f2df6f392e8f6813d03e2a559fcbb92881a19ce8) | 19 December 2026, 07:19 UTC | 44.00% | 65.99% (build `90b010b`) | 32.03% | 33.82% |
| [`4b51b2d18744`](https://github.com/Open-BFME/BFME2-Rebuild/commit/4b51b2d1874439c60c6032cc47d758a9fddf70a6) | 19 December 2026, 07:16 UTC | 44.00% | 65.99% (build `90b010b`) | 32.03% | 33.82% |
| [`9336924f3cef`](https://github.com/Open-BFME/BFME2-Rebuild/commit/9336924f3cef95f569d4e1bb0e8dcb785b0d3c21) | 18 December 2026, 22:44 UTC | 44.00% | 65.99% (build `90b010b`) | 32.03% | 33.82% |

How each figure is computed, with its exact formula: [ci/progress/README.md](https://github.com/Open-BFME/BFME2-Rebuild/blob/main/ci/progress/README.md).
