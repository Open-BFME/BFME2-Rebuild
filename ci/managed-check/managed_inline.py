"""Shared constants and report formatting for the report-only inline-virtual check."""

import os
from pathlib import Path
import sys

INLINE = Path(__file__).resolve().parent / "inline_virtual"
sys.path.insert(0, str(INLINE))
from inline_virtual_report import render

CATALOGUE = "984b900a17483866061d6fdb3f5e24280c51a91d7fcc30ec01a1aa1e03a05b7b"
BASELINE = "f008b587570bad693981dc7218588c81d192a1e064b0f7f861539c51156a7640"


def report_text(receipt, evidence):
    report = render(evidence).splitlines(keepends=True)
    report[0] = {"pass": "Inline virtual report found no new comparable mismatch.\n",
                 "fail": "Inline virtual report found a new comparable mismatch.\n",
                 "pending": "Inline virtual report needs more compiler evidence.\n"}[receipt["state"]]
    return "".join(report)


def write_step_summary(report, summary=None):
    path = summary or os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        detail = "\n".join("    " + line for line in report.splitlines())
        with Path(path).open("a", encoding="utf-8") as stream:
            stream.write("\n## Inline virtual behaviour · report only\n\n" + detail + "\n")
