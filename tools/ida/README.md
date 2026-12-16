# IDA Pro / Ghidra kit

`export_ida.py` turns the ledger into a data-only reverse-engineering kit. It reads
`config/map.json`, `config/symbols.json`, an optional progress `verdicts.json` and the
`// FUNCTION:` annotations under `src/` (at the verdict commit). It never opens
`baseline/game.dat`, and two runs on the same inputs are byte-identical.

```sh
git show origin/progress:worklist/inputs/verdicts.json > /tmp/verdicts.json
python3 -B tools/ida/export_ida.py --repo . --verdicts /tmp/verdicts.json --out /tmp/kit [--zip /tmp/kit.zip]
python3 -B -m unittest discover -s tools/ida
```

`.github/workflows/ida-export.yml` builds the kit twice, requires identical output, runs
the tests and uploads the files to the rolling `ida-kit` release. Researchers download
the zip, run `bfme2_import_ida.py` in IDA, and send back `bfme2_findings_*.json`
through the "IDA/Ghidra findings" issue form.

| File | Role |
|---|---|
| `export_ida.py` | generator; `placeholder_class()` decides which ledger names are applied |
| `kit/bfme2_import_ida.py` | IDA importer template (the generator fills in `KIT_META`) |
| `kit/bfme2_export_findings_ida.py` | IDB-to-findings exporter template |
| `kit/bfme2_import_ghidra.py` | Ghidra Program Tree builder template |
| `test_export_ida.py` | live-data regressions and an in-memory fake IDA |

Naming rules: only proven `symbols.json` candidates become names; per address the
priority is code, vtable, proven data, FieldParse table, then unproven hints (comment
only); each name is applied at one address. Placeholder names (`?:placeholder`
evidence or address-derived identifiers such as `Rva0030B395`, `g_00BC68F0`,
`_vtbl_00BC7F74`) are comments only; names with a real identifier next to a
placeholder one are applied unless `APPLY_PARTIAL_NAMES = False`.
