# Source rules

Use Python 3.10 or newer and Git. Run this command from the trusted base
checkout or another trusted installation of the source checks.

    python3 tools/gates/gate.py /path/to/repo BASE HEAD --json rules-result.json

Add `--report rules-report.md` to write the report to a file. The Git input can
be a bare or working repository. BASE and HEAD can name commits or trees.
The check reads tracked Git objects, including the base ledger when needed.
Working-tree files and Git diff attributes have no effect. It runs without
a compiler, a network connection, or runtime evidence. Exit 0 means pass,
1 means fail, and 2 means the check could not complete. A dependent rule
reports a blocked failure if G1 cannot inspect an eligible source blob.

| Rule | Check and remedy |
| --- | --- |
| G1 Paths | Modify existing C/C++ units and eligible headers within the intake limits, add headers only outside Draft and delete headers only under Draft, and restore out-of-scope paths or exact function moves to their original locations. Use LF or CRLF line endings. |
| G2 Generated annotations | Keep generated row and upstream marker lines verbatim and in order, restore any marker moved away from its existing function body, and preserve compiler directives. |
| G3 Forbidden constructs | Use ordinary C/C++ and the declared symbols, with no inline assembly, naked functions, emitted bytes, symbol aliases, or pragmas outside the approved forms, including compiler controls formed by token pasting. Outside the vendored libraries (their `shims/` included) it also refuses runtime, SDK and STLport workarounds: import declarations and `__imp_` names, also inside macro bodies; declarations and bodies of the functions in `runtime_function_names` and `platform_function_names` that carry C linkage, a calling convention or an import; defines of library settings and, in source files, of `_STLP_*` and runtime names; a header included twice on one branch path (every copy is reported, so an added copy fails wherever it goes); `__declspec(nothrow)`; and C linkage (`extern "C"`) outside C code, except around `#include` lines, in the `#ifdef __cplusplus` form of a header, on the names above, and on a C name the base ledger places on a `.c` object, a prebuilt library or an import. |
| G4 Stand-in types | Keep each count of explicit stand-ins at or below the base total over the changed files (a Draft header counts alone, except in an injective promotion), and declare the evidenced types so callers and members can use them directly. |
| G5 Comments | Keep new comments focused on evidence and intent, and move attribution, dates, private paths, work branches, and attempt measurements to the pull request description. |
| G6 One item | Keep substantive source edits within the configured file cap apart from narrow Draft promotion include and type-use edits, and split unrelated work or update every literal includer of the removed Draft. |
| G7 One definition | Define new classes, structs and unions in shared headers and keep one explicit definition of each named type or externally linked object. |
| G8 Address names | Introduce an address-shaped identifier only if the base ledger recognizes that exact spelling, and use an evidenced name or request the accepted spelling through the ledger process. Rename an offset-shaped member or a placeholder enumerator only to a name the base-tree name tables record. |

## How to read a refusal

The report lists G1 through G8 in order. A finding gives the path, a
one-based physical line number, the rule and a one-line action. An annotation
removal points to its line in the base. A path-level failure uses line 1.
`config.json` holds the limits and allow-lists. Changes to this directory,
including the policy, code and informational baseline, are maintainer changes.

- **G1** follows the compiler CI path limits, modes and suffixes. A move
  expressed as delete plus add is two path changes. Recognizable exact
  cross-unit body moves are detected by the external function's lexical
  definition. The changed-source byte limits count head blobs, including
  their actual line terminators. Lexical checks accept LF, CRLF and mixtures
  of the two, and use normalized terminators for comparison.
- **G2** covers `FUNCTION` and reserved row markers `DATA`, `GLOBAL` and
  `VTABLE`, plus `UPSTREAM` provenance. Draft status and snapshot banners
  describe the lifecycle of a Draft, so the generated-row check allows
  their retirement. The sequence preserves spelling, indentation, multiplicity, and order.
  Compiler option and profile comments, STL and SDK selections, and the allocator marker
  are read as the compiler drivers read them, including directives on raw physical lines.
  The check measures movement past an existing recognizable function declaration.
- **G3** lexes complete C/C++ blobs, including block comments, escaped
  literals, raw strings, and line continuations. In macro definitions the check examines
  pastes that could produce reserved compiler controls, including argument-driven pastes.
  A maintainer-approved
  exception is a token fingerprint and a cap specific to a tracked file.
  The general pragma allow-list permits `once` and `warning` everywhere and
  `pack` in headers.
  It can preserve an identical occurrence already in the base.
- **G4** counts `void *` declaration and signature forms,
  `reinterpret_cast`, C-style pointer casts, arithmetic on explicit
  `this` or simple byte-pointer aliases, and casts of direct call results other than explicit primitive floating conversions.
  An explicit void-pointer slot in an annotated function head must agree with the complete
  protected compiler name and address. For a direct header member prototype, its full
  name, access, calling convention and signature must resolve to one protected owned
  address. The header allowance covers supported built-in encodings in ordinary headers
  with no branching beyond a conventional include guard. Data members, function bodies,
  and other unproved slots remain in the count. Two more counts cover first-party code
  only (vendored paths are left out). `com_slot_dispatch` counts COM methods called through
  a hand-rolled vtable slot, such as `((*(SetRenderStateFn **)device)[57])(device, s, v)` or a
  `*(void ***)device` fetch; call the method through its declared interface instead.
  `explicit_specialization` counts `template <>` specializations of functions and of members
  of class templates, in sources and headers; write the general definition and let the
  compiler instantiate it. Class specializations, explicit instantiations and the member
  Zero Hour itself specializes (`HashTemplateKeyClass::Get_Hash_Value`) are not counted.
  `foreign_method` counts out-of-line method definitions in a named `src/` source file
  (not `src/unk/`, headers or vendored code) whose class lives elsewhere, such as
  `Coord3D::Normalize` in `UnicodeString.cpp`; define the method with its class instead.
  A class is at home when the file defines it, when its name or a file defining it has a
  stem related to the file's (equal, one a prefix of the other, or eight common leading
  characters, ignoring case and `_`), when the Zero Hour source of the same name defines its
  methods, or when Zero Hour itself splits it across unrelated files
  (`REFERENCE_SPLIT_CLASSES`, such as `INI` and the AI states). A BFME II class without a
  file of its own is at home where the trusted `config/map.json` places it: the file owns at
  least two of the class's `owned` rows and a strict majority, and no other file with a stem
  related to the class owns any (`AptPlayerStatus` in `AptObjectivesMenu.cpp`). A header
  method compiled out of line once, `Matrix3D::preMul` in `W3DScriptedModelDraw.cpp`, does
  not move its class. Typedef-qualified (`C3::f` after `typedef Coord3D C3;`),
  parenthesized (`void (Coord3D::f)()`) and macro-headed (`RET(void) Coord3D::f()`)
  definitions count, and classes or typedefs that the same change adds to a header are
  known. Templates, namespaces and classes no file defines are not counted. Only classes
  whose method count a change alters are looked up in the base tree, and the ledger is read
  only for those still foreign.
  The Tier-A counts close disguises of the same stand-ins: `member_address_arithmetic`
  (`(char *)&m_x + 4`; an element address `&m_items[i]` is fine), `reference_cast` (a C cast
  to a non-const reference), `template_cast_wrapper` (a function template that only returns a
  pointer it takes cast to a template parameter), `cast_wrapper_macro` (a function-like macro
  whose replacement casts to a pointer), `pointer_pun_union` (a pointer overlaid with an integer),
  `two_step_slot_dispatch` (a vtable read into a local, then indexed by a constant slot and
  called), `fieldparse_literal_offset` (a `FieldParse` table's offset field written as a bare
  non-zero number, a named constant, `sizeof` or other arithmetic; `0`, `offsetof(C, m)` and an
  `INT * sizeof(T)` stride are clean) and `enum_literal_cast` (a cast of a number that names
  exactly one non-placeholder enumerator of a fully evaluated, non-sentinel enum, counted when
  it takes that enumerator's place in the file). `this` arithmetic also sees functional integer
  casts (`DWORD(this) + 4`); a byte view at a constant or `this`-based offset and a
  `(T *)(void *)e` round trip count as `reinterpret_cast`.
  `named_pointer_cast` (a `static_cast` or `const_cast` to a pointer or reference) is a scoring
  kind only (`ratchets.SCORING_KINDS`): it is how a legitimate downcast is written, so G4 never
  refuses it.
  The counts are independent ratchets. Ordinary changed files share one count, so code may move
  between them (G1 refuses a `// FUNCTION:` body that moves to another file). A Draft header is
  its own unit: removing stand-ins from a Draft, or deleting it, never pays for stand-ins added
  elsewhere, except in an injective promotion (one Draft deleted and one permanent header added,
  each in exactly one pair), whose two files share one count. Whole-tree totals in
  `baseline.json` are informational. For a PR verdict the check measures
  both trees afresh over the changed paths.
- **G4b** screens direct, single-line declarations with the same name and
  lexical scope in a changed region. A pointer or recognized class type
  becoming a built-in integer can flag for review. G4b appears in the pull
  request summary as an advisory and leaves the source rules status unchanged.
- **Advisories** (`advisory_checks.py`, one bounded run of at most 15 seconds) add rows
  without a status: G3a (`__forceinline` added in `src/`), G4b, G4c (new enum casts the
  ratchet leaves alone, with the enumerator to use or why the value cannot be decided), G5a
  (new address comments and address-run identifiers by retail section, `rva_regions.py`) and
  G8a (`descriptive-unverified` member births and new real enumerators). A check that cannot
  run reads `Unavailable (advisory)`, never `No findings`. After them the summary gives the
  provisional source-debt delta that `gate.py` records under `debt` in its receipt
  (`debt_inventory.py` over the two blobs of each changed file; the joint cast and void cohorts;
  Class B credit, which is zero unless a retype is evidenced and always zero when the change adds
  a pointer typedef, cast helper or cast macro). The gate never reads `baseline/game.dat`.
- **G5** reads only added comment text. It permits hexadecimal addresses
  in evidence, and refuses standalone row-address labels that repeat the
  ledger. Vendored paths are listed in the configuration.
- **G6** compares lexical tokens and directive boundaries. Ordinary comment
  and formatting edits do not consume the source-file cap. For an eligible
  Draft removal and permanent header addition, an includer can repoint the
  relevant literal include and substitute the identified type spelling.
  The overall path limit still applies.
- **G7** extends the existing landing check's declaration-head, scope and
  before/after ownership logic. It prohibits new class, struct and union
  definitions at any source scope, including local or anonymous types.
  `typedef enum [Tag] { ... } Name;` at namespace, global or `extern "C"` scope defines the
  type `Name` (anonymous-namespace, class-scope and function-local typedefs and bare anonymous
  enums are not shared names; existing duplicates such as `MainMenuUtils.cpp:22,28` stay while
  their file changes). It distinguishes namespace identities,
  declarations and file-local objects, including the individual linkage of comma
  declarations. It checks the full eligible tree,
  including vendored paths. It reports explicit same-file duplicate
  globals and new same-name type or external object definitions with a
  surviving other owner.
- **G8** indexes `name` and `accepted_names` from the base ledger at most once
  per ledger blob. Exact symbol keys with candidates in the protected symbol ledger
  can supply an accepted spelling. Recognized compiler decoration is removed from a name
  before checking the exact source component. Reusing a spelling already
  present in the base source tree does not introduce a new spelling.
  It also refuses a new identifier that embeds a `00`-prefixed 8-hex address run outside those
  patterns (`g_Va00123456`, `method_005C815B`) unless the ledger spells it, a `#define` whose
  replacement spells an `OFFSET_SHAPED` name (`#define m_health m_unk28`), and the naming rules of
  `name_table.py`: a typed `OFFSET_SHAPED` member may leave its class (renamed, turned into a byte
  array, moved by a Draft promotion or overlaid by a new name in an anonymous union) only 1:1 with
  a distinct new name that the base tree's `config/member_names.tsv` records for that class (and
  0x offset), or as an equal-count `0x` respelling; `include/Draft/` gains only offset-shaped or
  table names; a placeholder enumerator (`<ENUM>_0x<HEX>`) is replaced only by a
  `config/enum_names.tsv` row. Retyping a member without renaming it is always allowed, and a new
  descriptive member in an existing non-Draft class is counted by G8a, not refused. The tables are
  read from the base tree only, bounded, and an invalid table authorizes nothing.

## Scope of the decision

These are lexical source rules. Whether a name is true, whether code
reads as source, and whether a type is the right one stay with a sampled
audit. The audit also judges evidence for fields and method owners,
same-layout copies under different names, template and macro reuse,
undocumented integer stand-ins, and original translation-unit ownership.
The check works on explicit syntax. It cannot resolve arbitrary
preprocessor expansions, indirect pointer data flow, template
instantiation, or semantic equivalence of two implementations. For example, in a function returning ObjectID, introducing
`unsigned int objectID = m_ownerID;` and returning
`static_cast<ObjectID>(objectID)` can erase a meaningful type or can carry
a raw value intentionally. In this example the original field declaration
is already `unsigned int m_ownerID;`. Returning ObjectID still makes the
correct role of the local an evidence question. Layout and callers
decide what the local should be. The build and inline-virtual checks have
their own verdicts.

Run the fixtures from this directory.

    python3 -B -m unittest -v test_gate.py
