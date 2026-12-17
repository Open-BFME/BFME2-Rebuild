"""Render the deterministic, contributor-facing check report."""
import re

from progress_delta import public_table

RULES = {
    "empty": ("Measurable source", "Make a C or C++ source change before requesting comparison."),
    "source-intake": ("Source intake", "Use up to 60 regular UTF-8 C or C++ files under src/ and include/. Split large changes into smaller pull requests."),
    "no-includers": ("Header coverage", "Connect the header to an existing ledger-owned translation unit."),
    "wide-cap": ("Comparison size", "Split the header changes into smaller pull requests or ask a maintainer about this dependency scope."),
    "native-source": ("Native source checks", "Review the source check above and restore the expected source or compiler contract."),
    "protected-path": ("Protected path", "Remove workflow, checker, ledger, configuration or baseline edits from this source PR."),
    "source-file-count": ("Changed file count", "Split the change into pull requests with at most 60 changed files."),
    "source-byte-count": ("Source size", "Keep each source file under 1 MiB and all changed source under 8 MiB."),
    "source-name": ("Portable source path", "Use supported project path characters and names."),
    "source-file-type": ("Regular source files", "Edit only regular C or C++ sources and headers under src/ and include/."),
    "source-encoding": ("Source encoding", "Save changed source as UTF-8."),
    "source-case": ("Source path case", "Give each file a unique case-insensitive path."),
    "source-attribution": ("Source attribution", "Use a valid contributor identity."),
    "source-control-character": ("Source control characters", "Remove unsupported control characters."),
    "source-alternate-directive": ("Preprocessor spelling", "Use ordinary C or C++ directive spellings."),
    "source-include": ("Literal include path", "Use a project-relative literal include."),
    "source-resource": ("Resource includes", "Ask a maintainer to handle resource includes."),
    "source-pragma": ("Pragma policy", "Use an approved project pragma or ask a maintainer."),
    "source-directive": ("Preprocessor directive policy", "Use approved directives or ask a maintainer."),
    "source-inline-pragma": ("Inline pragma policy", "Remove the inline pragma or ask a maintainer."),
    "source-construct": ("Source construct policy", "Use source code in place of disallowed compiler-specific constructs."),
    "source-policy": ("Compiler input policy", "Use a project-relative literal include and an approved source directive."),
    "compile": ("Compile success", "Fix the compiler errors at the source locations above and push the corrected patch."),
    "regression": ("Credit and proof retention", "Restore the earlier matched behavior or correct the changed definition."),
    "verified": ("Object VERIFIED retention", "Restore the object's previous verified contents and dependencies."),
    "duplicate": ("One definition", "Keep one canonical definition and update its includers."),
    "declaration": ("Protected declaration", "Restore the declaration or include its qualified Removed-Declaration trailer and explain the removal."),
    "annotation": ("FUNCTION annotation integrity", "Restore the existing FUNCTION annotation."),
    "assembly": ("Inline assembly policy", "Replace the disallowed inline assembly with source."),
    "attribution": ("Source attribution", "Keep the existing attribution and source ownership metadata."),
    "deletion": ("Ledger-owned translation unit", "Retain the mapped translation unit and submit any ownership move separately."),
    "new_tu": ("Ledger admission", "Use the existing owner translation unit or submit a separate trusted ledger update."),
    "conflict": ("Main compatibility", "Rebase this branch on main and push the corrected patch."),
    "data": ("Data identity", "Preserve the credited data definition or the referenced symbol's existing identity."),
    "wrong-reference": ("Reference identity", "Use the correct referenced object or function identity."),
    "reference-proof": ("Reference proof", "Restore the previously proven reference and its typed provider."),
    "placeholder-type": ("Type names", "Use the evidenced name of the represented type."),
    "type-placement": ("Class definition placement", "Put the canonical class definition in an existing project header."),
    "native-identity": ("Function identity", "Restore the expected function declaration and compiled name."),
    "emitted-row": ("Expected emitted functions", "Restore the expected compiler-emitted function or ask for a ledger review."),
    "unexpected-code": ("Unexpected compiler-emitted code", "Check for a new body or template instantiation outside the mapped unit."),
    "owned-order": ("Compiled function order", "Keep owned functions in their expected relative order."),
    "placeholder-virtual": ("Virtual declarations", "Use a canonical virtual declaration in the affected header."),
    "native-object": ("Native object evidence", "Review the compiler input and object verification diagnostics."),
    "partial-body": ("New function body match", "Match the reference body before landing the new function."),
    "partial-regression": ("PARTIAL retention", "Keep every PARTIAL row's score within one tenth of a percent and its ledger status, in edited and collateral functions alike."),
    "object-drift": ("Object drift", "Explain or remove each compiled object change outside the edited functions."),
}
# The published report, including the final newline github_io.py writes, in UTF-8 bytes.
SUMMARY_LIMIT = 7900


def quoted(value):
    payload = str(value)
    marker = chr(96) * (1 + max((len(s) for s in re.findall(chr(96) + "+", payload)), default=0))
    return marker + " " + payload + " " + marker


def instruction_cell(record):
    return quoted(f"+0x{record['offset']:X} {record['text']}") if record else "—"


def append_function(out, row, label, location):
    main = "- " + quoted(label) + " · " + quoted(location)
    if row.get("rva"):
        main += " · " + quoted(row["rva"])
    main += f" · {row['old']} → {row['new']}"
    if row.get("pct") is not None:
        main += f" · {row['pct']:.1f}%"
    if row.get("compiled_size") is not None and row.get("retail_size") is not None:
        main += f" · compiled {row['compiled_size']} B, reference {row['retail_size']} B"
    if row.get("first") is not None:
        main += f" · first difference at function offset +0x{row['first']:X}"
    if row.get("explanation"):
        main += " · " + row["explanation"]
    out.append(main)
    actual = row.get("compiled_listing", [])
    if actual:
        out.extend(["", "| Compiled instructions |", "| --- |"])
        out.extend(f"| {instruction_cell(item)} |" for item in actual)
        out.append("")


def quality_report(base, head, result):
    labels = {"ok": "Pass", "regression": "Fail", "gate": "Fail", "conflict": "Conflict",
              "nothing": "No source change", "pending": "Pending", "infrastructure": "Infrastructure failure"}
    out = [f"**BFME II / Boat — {labels[result['kind']]}**", "",
           f"Head {quoted(head[:12])} on main {quoted(base[:12])}."]
    edited = result.get("edited", [])
    identities = {(row.get("owner"), row.get("rva")) for row in edited if row.get("rva")}
    if edited:
        out += ["", "**Changed or added functions**"]
        for row in edited:
            append_function(out, row, row["function"], f"{row['path']}:{row['line']}")
    collateral = [row for row in result.get("lost", []) if (row["path"], row["rva"]) not in identities]
    if collateral or result.get("objects"):
        out += ["", "**Regressions outside edited functions**"]
        for row in collateral:
            item = dict(row, explanation="Compiler errors prevent checking this translation unit."
                        if row["new"] == "COMPILE_ERROR" else "The checked credit or proof was lost.")
            append_function(out, item, row.get("name") or row["rva"], row["path"])
        for path in result.get("objects", []):
            out.append("- " + quoted(path) + " · Object VERIFIED was lost.")
    if data := result.get("emitted_data"):
        definitions = "definition is" if data["count"] == 1 else "definitions are"
        out += ["", "**New public data definitions**",
                f"{data['count']} compiled {definitions} absent from the compiled parent "
                "and the known reference names. This is an advisory finding."]
        for item in data["rows"]:
            names = ", ".join(quoted(name) for name in item["names"])
            extra = f" ({item['count'] - len(item['names'])} more)" if item["count"] > len(item["names"]) else ""
            out.append("- " + quoted(item["path"]) + " · " + names + extra)
    errors = result.get("diagnostics", [])
    diagnostic_lines = ["", "**Compiler diagnostics**", *("- " + quoted(line) for line in errors)] if errors else []
    rules = []
    notices = list(dict.fromkeys(result.get("rules", [])))
    if notices:
        rules += ["", "**Refusing rules**"]
        rules += [f"- **{RULES[tag][0]}** · {RULES[tag][1]}" for tag in notices if tag in RULES]
    if result.get("location"):
        rules.append("- Location " + quoted(result["location"]))
    messages = result.get("messages", [])
    message_lines = ["", *("- " + line for line in messages)] if messages else []
    measure = ["", *public_table(result.get("progress"))]
    if "judged" in result:
        measure += ["", f"{result['judged']} translation units checked."]
    return "\n".join(allocate(out, diagnostic_lines, rules, message_lines, measure, craft_lines(result.get("craft"))))


CRAFT = ("gained_proven", "gained_unproven", "proof_upgrades")


def craft_lines(craft):
    """The optional, display-only Craft footer (counted before any display cap)."""
    if (not isinstance(craft, dict) or any(type(craft.get(name)) is not int or craft[name] < 0 for name in CRAFT)
            or not any(craft[name] for name in CRAFT)):
        return []
    gained = craft["gained_proven"] + craft["gained_unproven"]
    return ["", f"Craft: {gained} newly matched ({craft['gained_proven']} proven, {craft['gained_unproven']} "
                f"unproven) · {craft['proof_upgrades']} proof upgrades."]


def allocate(out, diagnostic_lines, rules, message_lines, measure, craft, limit=SUMMARY_LIMIT):
    """Fit the report in LIMIT UTF-8 bytes, counting one newline per line (github_io.py writes the last one).
    The budget goes to the refusal rules first, then bounded message text, the progress table and the optional
    Craft footer (the first of these to go when they do not all fit); diagnostics and function sections share what
    remains."""
    title, body = out[:3], out[3:]
    if encoded_size(title + rules) > limit:
        rules = bounded_prefix(rules, limit - encoded_size(title))
    messages = bounded_prefix(message_lines, limit - encoded_size(title + rules))
    foot = rules + messages
    complete = messages is message_lines
    if encoded_size(title + foot + measure) <= limit:
        foot = foot + measure
    else:
        complete = False
    # The footer is dropped before any message text or the progress table is cut.
    footer = craft if craft and complete and encoded_size(title + foot + craft) <= limit else []
    reserved = foot + footer
    # Keep diagnostics and remedies visible when a wide change has dozens of rows.
    diagnostic_lines = bounded_prefix(diagnostic_lines, max(0, min(2600, limit - encoded_size(title + reserved) - 512)))
    visible = bounded_prefix(body, max(0, limit - encoded_size(title + diagnostic_lines + reserved)))
    lines = title + visible + diagnostic_lines + reserved
    if encoded_size(lines) > limit:
        raise ValueError("The Boat report exceeded its summary allowance.")
    return lines


def encoded_size(lines):
    return sum(len(line.encode("utf-8")) + 1 for line in lines)


def bounded_prefix(lines, budget):
    """A prefix of LINES within BUDGET UTF-8 bytes, with a note when entries are omitted; never over BUDGET."""
    if encoded_size(lines) <= budget:
        return lines
    more = ["", "Additional entries omitted from this section."]
    if encoded_size(more) > budget:
        return []
    budget -= encoded_size(more)
    result = []
    for line in lines:
        cost = len(line.encode("utf-8")) + 1
        if cost > budget:
            break
        result.append(line)
        budget -= cost
    return result + more

