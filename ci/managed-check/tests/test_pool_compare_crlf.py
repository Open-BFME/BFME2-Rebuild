"""Regression test: TrustedPaths.plan must normalize CRLF/CR before parsing comment markers."""
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ci/managed-nt2"))
sys.path.insert(1, str(REPO / "ci/managed-nt2/engine/gen"))

import compiler_support  # noqa: E402
from pool_compare import TrustedPaths  # noqa: E402


class _FakeJudge:
    """Minimal stand-in exercising real compiler_support.has_marker regexes."""

    def effective_source(self, _tu, text):
        return text

    def compile_settings(self, text):
        flags = ["-O1"]
        for marker in ("dxsdk", "psdk", "platformsdk", "bfmealloc_alloconly"):
            if compiler_support.marker(text, marker):
                flags.append(f"-D_HAS_{marker.upper()}")
        return flags, {}, ()

    def compiler_base(self, text):
        import re
        if re.search(r"^// cl-arch: x87[ \t]*$", text, re.M):
            return ["-nologo", "-c", "-arch:IA32"]
        return ["-nologo", "-c", "-arch:SSE"]

    def compilation_contract(self, flags, env, base):
        return f"{','.join(base)}|{','.join(flags)}|{sorted(env.items())}"


class TrustedPathsCrlfTests(unittest.TestCase):
    def test_plan_normalizes_crlf_and_cr_markers(self):
        tp = TrustedPaths({}, {})
        judge = _FakeJudge()
        lf_src = (
            "// cl: /O1\n"
            "// dxsdk\n"
            "// psdk\n"
            "// platformsdk\n"
            "// bfmealloc_alloconly\n"
            "// cl-arch: x87\n"
            "int f() { return 0; }\n"
        )
        crlf_src = lf_src.replace("\n", "\r\n")
        cr_src = lf_src.replace("\n", "\r")

        lf_plan = tp.plan(judge, "src/example.cpp", lf_src.encode("utf-8"), "deadbeef")
        crlf_plan = tp.plan(judge, "src/example.cpp", crlf_src.encode("utf-8"), "deadbeef")
        cr_plan = tp.plan(judge, "src/example.cpp", cr_src.encode("utf-8"), "deadbeef")

        self.assertIn("-D_HAS_DXSDK", crlf_plan["flags"])
        self.assertIn("-D_HAS_PSDK", crlf_plan["flags"])
        self.assertIn("-D_HAS_PLATFORMSDK", crlf_plan["flags"])
        self.assertIn("-D_HAS_BFMEALLOC_ALLOCONLY", crlf_plan["flags"])
        self.assertIn("-arch:IA32", crlf_plan["flags"])
        self.assertEqual(crlf_plan, lf_plan)
        self.assertEqual(cr_plan, lf_plan)


if __name__ == "__main__":
    unittest.main()
