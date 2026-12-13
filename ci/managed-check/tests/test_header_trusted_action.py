import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ci/managed-check"))
sys.path.insert(1, str(ROOT / "ci/managed-nt2"))
import header_trusted_action as hta


class HeaderTrustedActionTests(unittest.TestCase):
    def test_source_policy_after_compiler_lexer_is_loaded(self):
        # Exercise the receipt reader in a fresh interpreter so test order
        # cannot mask the hosted worker's import order.
        prelude = """import sys
sys.path[:0] = ['ci/managed-check', 'ci/managed-nt2', 'ci/managed-nt2/engine/gen']
"""
        query = """import header_h2_action
print(header_h2_action.source_policy())
"""
        def read_policy(first):
            return subprocess.check_output(
                [sys.executable, "-I", "-B", "-c", prelude + first + query],
                cwd=ROOT, text=True).strip()

        expected = read_policy("")
        self.assertRegex(expected, r"^[0-9a-f]{64}$")
        self.assertEqual(read_policy("import cpp\n"), expected)

    def test_verified_receipt_accepts_exact_binding_and_rejects_tampering(self):
        decision = {
            "number": 43,
            "base": "a" * 40,
            "head": "b" * 40,
            "tree": "c" * 40,
            "plan": "d" * 64,
        }
        run = {"id": "999", "attempt": "1"}
        doc = hta.receipt_binding(decision, run) | {
            "base_tree": "e" * 40,
            "observations": {"version": 1, "declarations": {}, "bodies": {}},
        }
        self.assertEqual(hta.verified_receipt(doc, decision, run), doc)
        for key, bad_val in (
            ("component", "H2"),
            ("base", "0" * 40),
            ("base_tree", "not-a-sha"),
            ("source_policy", "0" * 64),
        ):
            tampered = dict(doc, **{key: bad_val})
            with self.assertRaises(ValueError):
                hta.verified_receipt(tampered, decision, run)
        with self.assertRaises(ValueError):
            hta.verified_receipt(doc | {"extra": 1}, decision, run)


if __name__ == "__main__":
    unittest.main()
