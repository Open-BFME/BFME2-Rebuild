# Battle for Middle-earth II rebuild: progress

How much of the original game (version 1.06) has been rebuilt as source code that compiles back to the same machine code. Measured automatically after every change; nobody edits this page.

Measured **11 December 2026**. The code figures describe commit [`957627be47c2`](https://github.com/Open-BFME/BFME2-Rebuild/commit/957627be47c22ae69ed410611c7e430071b692f6) (11 December 2026, 22:32 UTC); the build checks run every day.

![Progress](progress.svg)

## The figures

![The four figures](detail.svg)

**Byte match**: `████████░░░░░░░░░░░░` 41.9% (2,654,509 of 6,333,397 bytes)  
How much of the original game's code, by size, our source code compiles back to byte for byte.

**Linking**: `█████████████░░░░░░░` 65.2% (8,173 of 12,536 names)  
How many of the names the game needs to be assembled into one program our source already provides.
Measured by the daily build of commit [`b7ad5f397fd9`](https://github.com/Open-BFME/BFME2-Rebuild/commit/b7ad5f397fd9ec4d8de3401acadf302a307bce19) (11 December 2026), which can be newer or older than the commit the other figures describe.

**Code proven**: `██████░░░░░░░░░░░░░░` 30.9% (1,959,343 of 6,333,397 bytes)  
How much of the code, by size, is byte-matched and also confirmed at every place it refers to other code or data, so the match cannot be a coincidence.

**Finished functions**: `███████░░░░░░░░░░░░░` 33.1% (13,755 of 41,563 functions)  
Functions that are proven, sit in a properly named source file, and belong to a class declared in a final header. Counted in functions, not bytes: small functions are often finished first, so this figure can be ahead of the byte figures.

## Does the rebuilt game run?

Nightly build of commit [`b7ad5f397fd9`](https://github.com/Open-BFME/BFME2-Rebuild/commit/b7ad5f397fd9ec4d8de3401acadf302a307bce19) (11 December 2026): Compiles; the game run is not live yet (3,242 of 3,242 source files compile, 880 of them match the original completely).

- Starts: not run yet
- Reaches the main menu: not run yet
- Plays a skirmish: not run yet
- Equals the original game: not run yet
- Saves and loads: not run yet

## By part of the game

Byte match, by size, in each part of the source tree, largest part first.

| Part | Byte match | Bar |
| --- | ---: | --- |
| Game engine: GameLogic | 38.4% (583,860 of 1,520,457 bytes) | `████████░░░░░░░░░░░░` |
| Game libraries | 63.3% (692,523 of 1,094,874 bytes) | `█████████████░░░░░░░` |
| Game engine: GameClient | 34.7% (295,142 of 851,114 bytes) | `███████░░░░░░░░░░░░░` |
| Platform layer: W3DDevice | 29.1% (154,455 of 531,547 bytes) | `██████░░░░░░░░░░░░░░` |
| Game engine: Common | 50.8% (156,829 of 308,657 bytes) | `██████████░░░░░░░░░░` |
| Game engine: GameNetwork | 59.1% (128,491 of 217,464 bytes) | `████████████░░░░░░░░` |
| GameSpy SDK (online library) | 100.0% (105,336 of 105,372 bytes) | `████████████████████` |
| Platform layer: MilesAudioDevice | 6.2% (3,990 of 64,798 bytes) | `█░░░░░░░░░░░░░░░░░░░` |
| Lua 4.0.1 (scripting library) | 96.9% (61,576 of 63,532 bytes) | `███████████████████░` |
| FESL (EA online library) | 1.2% (506 of 42,125 bytes) | `░░░░░░░░░░░░░░░░░░░░` |
| STLport 4.6 (C++ library) | 86.4% (28,029 of 32,452 bytes) | `█████████████████░░░` |
| nbench (benchmark library) | 78.1% (20,529 of 26,290 bytes) | `████████████████░░░░` |
| zlib 1.1.4 (compression library) | 100.0% (23,719 of 23,719 bytes) | `████████████████████` |
| ppmalloc 1.26.11 (memory allocator) | 1.0% (147 of 14,445 bytes) | `░░░░░░░░░░░░░░░░░░░░` |
| LZHL 1.0 (compression library) | 99.7% (7,125 of 7,150 bytes) | `████████████████████` |
| Platform layer: Win32Device | 65.1% (1,784 of 2,742 bytes) | `█████████████░░░░░░░` |
| Not yet placed in a named file | 29.5% (390,468 of 1,322,102 bytes) | `██████░░░░░░░░░░░░░░` |
| Not yet assigned to any file | 0.0% (0 of 104,557 bytes) | `░░░░░░░░░░░░░░░░░░░░` |

Provisional class declarations still in use (files under `include/Draft/` that some source file includes): 48. Each should become a final header.

## Over time

![Progress over time](history.svg)

| Commit | Date | Byte match | Linking | Proven | Finished |
| --- | --- | ---: | ---: | ---: | ---: |
| [`957627be47c2`](https://github.com/Open-BFME/BFME2-Rebuild/commit/957627be47c22ae69ed410611c7e430071b692f6) | 11 December 2026, 22:32 UTC | 41.91% | 65.20% (build `b7ad5f3`) | 30.94% | 33.09% |
| [`e842a98b2e68`](https://github.com/Open-BFME/BFME2-Rebuild/commit/e842a98b2e68744522948f22328e619eff369d2d) | 11 December 2026, 21:58 UTC | 41.77% | 65.20% (build `b7ad5f3`) | 30.83% | 33.03% |
| [`32a6a1f5e788`](https://github.com/Open-BFME/BFME2-Rebuild/commit/32a6a1f5e78871c7849625c869eb053990f92229) | 11 December 2026, 21:00 UTC | 41.70% | 65.20% (build `b7ad5f3`) | 30.81% | 33.00% |
| [`fa7cfdac74da`](https://github.com/Open-BFME/BFME2-Rebuild/commit/fa7cfdac74da2a9c04df98fa981f1afaf888167a) | 11 December 2026, 17:28 UTC | 41.29% | 65.20% (build `b7ad5f3`) | 30.66% | 32.92% |
| [`867015df46f8`](https://github.com/Open-BFME/BFME2-Rebuild/commit/867015df46f8ae7e53061135468ee4574bfdd6fc) | 11 December 2026, 16:49 UTC | 41.14% | 65.20% (build `b7ad5f3`) | 30.55% | 32.88% |
| [`2e752ef4fdac`](https://github.com/Open-BFME/BFME2-Rebuild/commit/2e752ef4fdacee1c274fa940af614f10c8e2329e) | 11 December 2026, 15:12 UTC | 40.65% | 65.20% (build `b7ad5f3`) | 30.28% | 32.80% |
| [`2e33550c98ce`](https://github.com/Open-BFME/BFME2-Rebuild/commit/2e33550c98ce4a21f92a1776ca4d11514e4dfa0b) | 11 December 2026, 08:23 UTC | 40.03% | 65.20% (build `b7ad5f3`) | 29.84% | 32.65% |
| [`b7ad5f397fd9`](https://github.com/Open-BFME/BFME2-Rebuild/commit/b7ad5f397fd9ec4d8de3401acadf302a307bce19) | 11 December 2026, 07:53 UTC | 40.03% | 65.18% (build `f37e3db`) | 29.84% | 32.65% |
| [`0157190b2d48`](https://github.com/Open-BFME/BFME2-Rebuild/commit/0157190b2d484ff84943aeaf572e4064f00168a2) | 11 December 2026, 04:57 UTC | 39.62% | 65.18% (build `f37e3db`) | 28.62% | 31.94% |
| [`065e822d115a`](https://github.com/Open-BFME/BFME2-Rebuild/commit/065e822d115ace0511d618781a7186459b9b6d7c) | 10 December 2026, 08:12 UTC | 39.29% | 65.18% (build `f37e3db`) | 28.13% | 31.61% |
| [`4406c55dae94`](https://github.com/Open-BFME/BFME2-Rebuild/commit/4406c55dae94c0584ca4ff72e8b81c515be8f0c0) | 6 December 2026, 16:34 UTC | 36.63% | 65.06% | 20.04% | 27.17% |
| [`928640193aee`](https://github.com/Open-BFME/BFME2-Rebuild/commit/928640193aee906ef28221fc83c2cbc6f2407e8f) | 6 December 2026, 05:08 UTC | 36.47% | 65.01% | 20.03% | 27.17% |
| [`fe58da434975`](https://github.com/Open-BFME/BFME2-Rebuild/commit/fe58da434975b0fba93553bbf85baab2f237fb37) | 6 December 2026, 03:53 UTC | 36.17% | 65.02% | 20.03% | 27.17% |
| [`2111859faec4`](https://github.com/Open-BFME/BFME2-Rebuild/commit/2111859faec40dd7970120a4d8f7b8ac612a06eb) | 6 December 2026, 00:48 UTC | 35.80% | 64.83% | 19.96% | 27.14% |
| [`e388e076ea96`](https://github.com/Open-BFME/BFME2-Rebuild/commit/e388e076ea961d74b0d53357eb8f72806e5cd566) | 5 December 2026, 23:58 UTC | 35.71% | 64.93% | 19.96% | 27.14% |
| [`c66772bc31ea`](https://github.com/Open-BFME/BFME2-Rebuild/commit/c66772bc31ea39b87267b7dbcfd5b86554a785b0) | 4 December 2026, 21:12 UTC | 35.14% | 64.89% | 19.96% | 27.14% |
| [`28482ac19e23`](https://github.com/Open-BFME/BFME2-Rebuild/commit/28482ac19e2319a58329fb688fe1a423abd9f346) | 4 December 2026, 18:00 UTC | 34.47% | 64.19% | 19.94% | 27.11% |
| [`c1fbf2321e42`](https://github.com/Open-BFME/BFME2-Rebuild/commit/c1fbf2321e42ac6877c050f0ede7c97b62700fe9) | 3 December 2026, 17:29 UTC | 33.95% | 64.20% | 19.92% | 27.07% |
| [`47708685b12f`](https://github.com/Open-BFME/BFME2-Rebuild/commit/47708685b12fe1fd19524e570c3376e18d654f52) | 3 December 2026, 02:50 UTC | 32.53% | 63.79% | 19.85% | 27.01% |
| [`e897cba172dd`](https://github.com/Open-BFME/BFME2-Rebuild/commit/e897cba172ddbb97ef624a67d7a73887875c38a9) | 26 November 2026, 16:27 UTC | 27.78% | 34.41% (build `1f38d12`) | 19.59% | 26.73% |
| [`9dd2e2d4ee8a`](https://github.com/Open-BFME/BFME2-Rebuild/commit/9dd2e2d4ee8a152e0864cc9597323b70b1c3dd54) | 25 November 2026, 21:17 UTC | 27.71% | 60.71% (build `0fc7d30`) | 19.52% | 26.66% |
| [`cca4fc12cfe8`](https://github.com/Open-BFME/BFME2-Rebuild/commit/cca4fc12cfe83ace89e550c3b7e19ad83c0cace4) | 23 November 2026, 14:20 UTC | 27.65% | 60.71% (build `0fc7d30`) | 19.41% | 26.55% |
| [`b011d73f96dc`](https://github.com/Open-BFME/BFME2-Rebuild/commit/b011d73f96dcf5cf79290549d7dd8382eb4bbacb) | 23 November 2026, 14:04 UTC | 27.65% | 64.71% (build `4ae67ee`) | 19.41% | 26.55% |
| [`c87f290c27b5`](https://github.com/Open-BFME/BFME2-Rebuild/commit/c87f290c27b542b4e65b4caa0fdbe40bb442c602) | 23 November 2026, 13:50 UTC | 27.65% | 64.71% (build `4ae67ee`) | 19.41% | 26.55% |
| [`ba9713c5b2e5`](https://github.com/Open-BFME/BFME2-Rebuild/commit/ba9713c5b2e508f744c0e19b99d76c9dfba849bd) | 23 November 2026, 13:35 UTC | 27.65% | 64.71% (build `4ae67ee`) | 19.41% | 26.55% |
| [`cf033cf34be6`](https://github.com/Open-BFME/BFME2-Rebuild/commit/cf033cf34be6dc4d66d58eac9106aa4d35899e69) | 23 November 2026, 12:08 UTC | 27.65% | 64.71% (build `4ae67ee`) | 19.41% | 26.55% |
| [`d910812ef906`](https://github.com/Open-BFME/BFME2-Rebuild/commit/d910812ef906028a2c7111921b58cf1b9c8827b3) | 23 November 2026, 12:02 UTC | 27.64% | 64.71% (build `4ae67ee`) | 19.41% | 26.55% |
| [`aa022f492189`](https://github.com/Open-BFME/BFME2-Rebuild/commit/aa022f4921899e02fff3beb8cff702c4b501dbbc) | 23 November 2026, 11:12 UTC | 27.64% | 64.71% (build `4ae67ee`) | 19.41% | 26.55% |
| [`03d25dad113a`](https://github.com/Open-BFME/BFME2-Rebuild/commit/03d25dad113aae1fa8a88398291d12adbb877923) | 23 November 2026, 11:05 UTC | 27.64% | 64.71% (build `4ae67ee`) | 19.41% | 26.55% |
| [`d072bf9fb0b1`](https://github.com/Open-BFME/BFME2-Rebuild/commit/d072bf9fb0b1e0dd8c2be241bb62e48e3564b508) | 23 November 2026, 10:03 UTC | 27.63% | 64.71% (build `4ae67ee`) | 19.41% | 26.54% |

How each figure is computed, with its exact formula: [ci/progress/README.md](https://github.com/Open-BFME/BFME2-Rebuild/blob/main/ci/progress/README.md).
