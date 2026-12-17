# Matching anti-patterns

EA built the original from ordinary source with one compiler setting per
library and the stock Visual C++ 7.1, Platform SDK, DirectX and STLport
headers. Each construct below can make a function match for the wrong reason.
The match then says nothing about the source, and the workaround spreads to
every file that copies it.

If a function only matches with one of them, the cause is elsewhere: a ledger
name or owner, a shared header, a library setting or the checker. Record the
case in [hard_rows.md](hard_rows.md), or file a ledger request with the
evidence, and stop.

| # | Do not | Instead |
|---|---|---|
| 1 | Change compiler settings in a source file: a `// cl:` line, or `#define`/`#undef` of `_CRTIMP`, `_STLP_*`, the project's `_BFME_*`/`_STLP_BFME_*` switches, `_DLL`, `_MT` or a runtime header guard such as `_INC_STDLIB`. | Leave settings to the library profile, so every unit in a library sees the same flags and the same STLport. A library-wide STLport setting belongs in the shared header that sets it, as Zero Hour's `PreRTS.h` sets `_STLP_USE_NEWALLOC`. |
| 2 | Declare a runtime or Windows function yourself: `__declspec(dllimport)`, `_CRTIMP`, `WINBASEAPI`, an `__imp_` name, a `namespace XCRT { extern "C" ... }` wrapper, `#define _strdup ...`. | Include `<string.h>`, `<stdlib.h>`, `<math.h>` or `<windows.h>` and call the function by its own name. |
| 3 | Write a stand-in SDK header (`windows.h`, `winsock.h`, a D3DX declaration). | Use the Platform SDK or DirectX SDK header. |
| 4 | Use `extern "C"` on game code to reach a ledger spelling. | Use C++ linkage and ask for the ledger name to be corrected. `extern "C"` is for a definition in a `.c` file, for wrapping a C header, and for a runtime hook the game replaces, such as `_purecall`. |
| 5 | Give a local body the name of a runtime or SDK function. | Name it from its evidence. A local `free` linked next to msvcr71's `free` fails with LNK2005, so it cannot be that function. |
| 6 | Declare a game function or global inside a `.cpp` file. | Declare it once, in its header, and include that header. |
| 7 | Include the same header twice in one file. | Include it once. Zero Hour has some repeated includes; they change nothing, and adding one never helps a match. |
| 8 | Steer code generation: `volatile` on a local, a reference that aliases another variable, `__declspec(nothrow)` or `noinline`, `__forceinline`, `register`, `__assume`, a dummy statement. | Write what the original most plausibly said. If Zero Hour has the construct at that place, cite it. |
| 9 | Explicitly instantiate a template (`template void X<T>::f();`) only to place a copy in an object. | Prefer the use that instantiated it in the original. An instantiation can stand in while that use is unwritten; say so next to it and remove it when the use lands. A template the original exports is evidenced by the export table. Zero Hour's game code has none. |
| 10 | Rewrite a vendored library unit (STLport, zlib, Lua, GameSpy). | Compile upstream's file unchanged with the library's own flags. |

The source rules (G3) refuse rows 1, 2, 4, 5 and 7 and `__declspec(nothrow)` when
a pull request adds them. Row 4 allows `extern "C"` around `#include` lines, the
`#ifdef __cplusplus` form of a header that C code includes too, and a name the
ledger places on a C object, a prebuilt library or an import. G2 already refuses changes to `// cl:` lines. The
other rows are review rules; see [RULES.md](../RULES.md).

## What the compiler already does

Visual C++ 7.1 decides which calls go through the import table. Under `/MD`
its headers declare most runtime functions `dllimport`, so a call is
`call [import]`. They declare `memcpy`, `memset`, `memcmp`, `strcpy`,
`strcat`, `strcmp`, `strlen` and the math intrinsics (`fabs`, `sin`, `cos`,
`sqrt`, `atan2` and others) without it. When the compiler does not inline
one of those, the call goes through a `jmp [import]` thunk even under `/MD`.
A file never needs to choose the call shape by hand.

msvcr71 exports some functions under two names at one address, and the
original's import table uses one spelling for each:

| Source spelling | Import name in the original |
|---|---|
| `strcpy` | `_mbscpy` |
| `strcat` | `_mbscat` |
| `_strdup` | `_mbsdup` |
| `_stricmp` | `_strcmpi` |
| `labs` | `abs` |
| `getc` | `fgetc` |
| `putc` | `fputc` |

A thunk call labelled `_mbscpy` is a plain `strcpy` in the source. The checker
treats the two spellings as one function (`import_aliases.py`).

A library whose `_CRTIMP` functions (`sprintf`, `atoi` and the like) are only
ever reached through thunks was built without `/MD`. In the original that is
true of Apt, FESL and DirtySock. Whether they used `/MT` or `/ML` is not yet
shown. Everything else uses `/MD`. The checker builds every unit under
`src/Code/Libraries/Source/Apt/`, `src/fesl/` and `src/Code/Libraries/Source/core/`
with `/MT` in place of `/MD` (`STATIC_CRT_LIBRARIES` in `tools/judge/bin/judge.py`),
so those units need no `_CRTIMP` setting of their own.

## Per-file settings

EA set compiler flags per project. Zero Hour's `.dsp` files carry almost no
per-file code-generation settings: one `/GX` on `w3d_dep.cpp` in WW3D2, the
rest being warning and precompiled-header settings. Of GameEngine's 666 units
on 2026-11-24, 49 ask for `/EHs`, 5 turn exceptions off, 3 ask for `/O2`, 3 for
`/Ob2`, 3 for `/Oy-`, 2 for `/Oi` and 2 for `/G6`. Treat each as a hypothesis
to test against the binary, not as a setting EA used.

## Workarounds already in the tree

Counted on 2026-11-24, outside the vendored libraries. The source rules stop
these from growing; removing them is tracked in issue #687.

| Construct | Occurrences | Files |
|---|---|---|
| `/D_CRTIMP=` in a `// cl:` line | 249 | 247 |
| STLport switches in a `// cl:` line | 257 | 255 |
| `#define`/`#undef` of a library setting | 77 | 22 |
| Hand import declaration (`dllimport`, `_CRTIMP`, `WINBASEAPI`) | 214 | 68 |
| Hand declaration of a runtime or Windows function | 286 | 95 |
| `__imp_` name in code | 17 | 5 |
| Macro rename of a runtime function | 13 | 6 |
| Local body with a runtime name (`free`, `strdup`) | 2 | 2 |
| Header included more than once (every copy counted) | 516 | 107 |
| Explicit template instantiation | 113 | 22 |
| `__declspec(nothrow)` | 7 | 6 |

Removing one of them can change what a function compiles to. Remove them with
the check, file by file, and only where every function in the file still
matches.

## Cleanup anti-patterns

Cleaning existing debt must leave the bytes alone, or prove a gain. Each of these makes the
debt count fall without the source getting more true, and none of them earns credit.

| # | Do not | Instead |
|---|---|---|
| 11 | Rename an offset member (`m_unk0x14`) to a name you inferred from how it is used, or promote a Draft class while renaming its members. | Retype it and keep the name (`Int m_unk0x14` → `const ThingTemplate *m_unk0x14`). Names for existing offset members come only from `config/member_names.tsv`. A layout fix that moves a `0x`-hex offset is one pull request; a table-backed rename is another. |
| 12 | Respell a cast instead of removing it: `(Foo *)p` → `static_cast<Foo *>(p)`, a pointer typedef (`typedef Foo *FooPtr; (FooPtr)p`, `(LPBYTE)p`), a cast helper function or macro, or `void *` → `LPVOID`. | Fix the declaration that forced the cast, with evidence for its type (a ledger signature, an H5 witness, or a compile error in a matched function). `debt_inventory.py` scores casts jointly (`c_pointer_cast` + `named_pointer_cast` + pointer-typedef casts), so a respelling counts the same. |
| 13 | Hide an address in an identifier the address patterns miss (`g_ObfSlot00DC22AC`, `method_005C815B`, `Gen00…`). | Name it from evidence, or leave the honest address name. |
| 14 | Wrap an offset member in an anonymous `union` with a guessed alias. | Leave one declaration per slot until a table row names it. |
| 15 | Report a cleanup as identical when it changed no compiled unit, or claim it from `--working-tree`. | Only `precheck.py --cleanup` on a committed tree with `N/N` (`N >= 1`) units identical certifies a cleanup. A header with no includers proves nothing (`0/0` is refused). |
| 16 | Move lines in a file that uses `__LINE__` or `#line` as part of a byte-neutral cleanup. | Leave its line numbers alone; `precheck.py` warns about these files. |
| 17 | Delete a `PARTIAL` body, a forcing construct or an STLport workaround from an agent pull request because it looks like junk. | These change bytes. They are the repository owner's `Cleanup: attested-drift` batches; an agent never emits that claim or applies `trusted-batch` or `boat-ok`. |

`python3 tools/gates/debt_inventory.py` prints the current size of each cohort; the
counts in the table of workarounds above are from 2026-11-24.
