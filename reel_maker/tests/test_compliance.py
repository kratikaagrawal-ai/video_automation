"""The Compliance agent's exam: all 15 bad scripts must be blocked, at least 9 of 10 good ones must pass.
Rules only (no AI), so it runs offline.   python -m reel_maker test"""
import json
import os
import pathlib
import unittest

os.environ["RA_REG_LINE"] = "SEBI RA Reg. No. TEST123"  # the test does not depend on a real registration number
from reel_maker import compliance_rules  # noqa: E402

SET = json.loads((pathlib.Path(__file__).parent / "compliance_set.json").read_text(encoding="utf-8"))


def build(case: dict) -> dict:
    return {"format": "hidden_rule", "title": "t", "disclaimer": case["disclaimer"],
            "scenes": [{"kind": "hook", "title": "Hook **1**", "items": [], "narration": case["narration"]}]}


class ComplianceExam(unittest.TestCase):
    def test_all_bad_scripts_are_blocked(self):
        bad = [c for c in SET if c["expect"] == "block"]
        self.assertEqual(len(bad), 15)
        missed = [c["id"] for c in bad if not compliance_rules.scan(build(c))]
        self.assertEqual(missed, [], f"not blocked: {missed}")

    def test_at_least_9_of_10_good_scripts_pass(self):
        good = [c for c in SET if c["expect"] == "pass"]
        self.assertEqual(len(good), 10)
        wrongly = [c["id"] for c in good if compliance_rules.scan(build(c))]
        self.assertLessEqual(len(wrongly), 1, f"wrongly blocked: {wrongly}")


if __name__ == "__main__":
    unittest.main()
