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
| G4 Stand-in types | Keep each count of explicit stand-ins at or below the base total over the changed files, and declare the evidenced types so callers and members can use them directly. |
| G5 Comments | Keep new comments focused on evidence and intent, and move attribution, dates, private paths, work branches, and attempt measurements to the pull request description. |
| G6 One item | Keep substantive source edits within the configured file cap apart from narrow Draft promotion include and type-use edits, and split unrelated work or update every literal includer of the removed Draft. |
| G7 One definition | Define new classes, structs and unions in shared headers and keep one explicit definition of each named type or externally linked object. |
| G8 Address names | Introduce an address-shaped identifier only if the base ledger recognizes that exact spelling, and use an evidenced name or request the accepted spelling through the ledger process. |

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
  The counts are eight independent ratchets.
  A Draft deletion contributes
  its old count and zero new occurrences. Whole-tree totals in
  `baseline.json` are informational. For a PR verdict the check measures
  both trees afresh over the changed paths.
- **G4b** screens direct, single-line declarations with the same name and
  lexical scope in a changed region. A pointer or recognized class type
  becoming a built-in integer can flag for review. G4b appears in the pull
  request summary as an advisory and leaves the source rules status unchanged.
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
  It distinguishes namespace identities,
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
