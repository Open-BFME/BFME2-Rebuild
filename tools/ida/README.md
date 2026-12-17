# IDA Pro / Ghidra kit

`export_ida.py` turns the ledger into a data-only reverse-engineering kit. It reads
`config/map.json`, `config/symbols.json`, an optional progress `verdicts.json`, the
`// FUNCTION:` and `// cl:` lines under `src/` and the lexical debt inventory
(`tools/gates/debt_inventory.py`), all at the verdict commit, plus the Zero Hour tree under
`reference/` when the checkout has it. It never opens `baseline/game.dat`, and two runs on
the same inputs are byte-identical.

```sh
git show origin/progress:worklist/inputs/verdicts.json > /tmp/verdicts.json
python3 -B tools/ida/export_ida.py --repo . --verdicts /tmp/verdicts.json --out /tmp/kit [--zip /tmp/kit.zip]
python3 -B -m unittest discover -s tools/ida
```

`.github/workflows/ida-export.yml` builds the kit twice, requires identical output, runs
the tests and uploads the files to the rolling `ida-kit` release. Researchers download
the zip and run `bfme2_import_ida.py` in IDA. Launching it is read-only: it checks the
input hash, loads the TSVs and opens the BFME2 Objects chooser and Edit -> BFME2. Writes
happen only through explicit user actions: Edit -> BFME2 -> Apply Annotations to IDB...
(one checkbox per kind), `Assign to .obj...` (`Ctrl-Shift-O`), `Assign to source file (.cpp / .h)...`
(`Ctrl-Shift-S`), `Mark object start / end`, `run_apply()`, or `--apply=...` in batch.
Assignments persist in `$ bfme2.kit` (works with or without Apply Folders, and syncs
`/BFME2/text/...` folder placement when Folders were applied), appear in `Where am I`
(`Ctrl-Shift-B`), and export under `"assignments"` in `bfme2_findings_*.json` through the
"IDA/Ghidra findings" issue form.

| File | Role |
|---|---|
| `export_ida.py` | generator; `placeholder_class()` decides which ledger names are applied |
| `kit/bfme2_import_ida.py` | IDA explorer + opt-in annotator template (the generator fills in `KIT_META`) |
| `kit/bfme2_export_findings_ida.py` | IDB-to-findings exporter template |
| `kit/bfme2_import_ghidra.py` | Ghidra Program Tree builder template |
| `test_export_ida.py` | live-data regressions and an in-memory fake IDA |

`bfme2_symbols.tsv` has one row per distinct `(RVA, ledger name)`: map names and every
accepted alias, every `symbols.json` candidate (proven or not) and every vtable name, plus
the generated FieldParse labels. The generator fails if any pair of that union is missing.
`primary=1` marks one row per address and `apply=1` the one name the importer may set.
`assignment` is `assigned_in_repo`, `provisional` or `unassigned`; code references to data
sit in `via_code_rva` / `via_code_object` and never fill `object`. IDA comments are composed
from the columns by `compose_comment()`, which the importer carries verbatim.

Naming rules: only proven `symbols.json` candidates become names; per address the
priority is code, vtable, proven data, FieldParse table, then unproven hints (comment
only); each name is applied at one address. Placeholder names (`?:placeholder`
evidence or address-derived identifiers such as `Rva0030B395`, `g_00BC68F0`,
`_vtbl_00BC7F74`) are comments only; names with a real identifier next to a
placeholder one are applied unless `APPLY_PARTIAL_NAMES = False`.

`bfme2_suspects.tsv` lists placement witnesses: `ZH!=` (Zero Hour defines the method in
another file than our non-F name), `ZHVOTE` (3+ functions of an unnamed object point to one
Zero Hour file), `HELD` (a retained object's newer proposal names another file or .text span), `ALT`,
`OWN!=` (data in one object's range referenced only by another object's code), `CL!=`
(`// cl:` optimisation against the retail flag shape) and `XCU?` (static initializer with a
`.CRT$XC` slot and no object). Proposal twins of retained objects that own no rows are folded
into the retained object. `zh=`/`zh!=` pointers are name lookups, never proof that the code
matches; `look=` appears only on MATCH functions whose source still carries lexical debt.
