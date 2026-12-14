import copy
import sys
import unittest

sys.path.insert(0, "..")
from gate import evaluate  # noqa: E402


def base():
    return {
        "answers": {"authorized": True, "sponsorship": False},
        "policy": {"sponsorship": False},
        "salary": {"min": 110000, "max": 124999},
        "posting": {"salary_min": 100000, "salary_max": 135000},
        "contact": {
            "email": {"submitted": "a@x.com", "profile": "a@x.com", "account": "a@x.com"},
            "phone": {"submitted": "555-0100", "profile": "555-0100", "account": "555-0100"},
            "location": {"submitted": "Jersey City, NJ", "profile": "Jersey City, NJ", "account": "Jersey City, NJ"},
        },
        "required": [{"field": "city", "submitted": "Jersey City", "profile": "Jersey City"}],
        "voluntary": [{"field": "veteran_status", "value": "No", "set_by": "user"}],
    }


def rules(result):
    return [f["rule"] for f in result["findings"]]


class GateRules(unittest.TestCase):
    def test_clean_allows(self):
        r = evaluate(base())
        self.assertEqual(r["verdict"], "ALLOW")
        self.assertEqual(r["findings"], [])

    def test_r1_contradiction_blocks(self):
        b = base(); b["answers"] = {"authorized": False, "sponsorship": False}
        r = evaluate(b)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("R1", rules(r))

    def test_r2_risk_holds_not_blocks(self):
        b = base(); b["answers"] = {"authorized": False, "sponsorship": True}
        b["policy"] = {"sponsorship": True}
        r = evaluate(b)
        self.assertEqual(r["verdict"], "HOLD")
        self.assertIn("R2", rules(r))

    def test_r3_policy_mismatch(self):
        b = base(); b["answers"]["sponsorship"] = True
        r = evaluate(b)
        self.assertEqual(r["verdict"], "HOLD")
        self.assertIn("R3", rules(r))

    def test_r4_below_floor(self):
        b = base(); b["salary"] = {"min": 80000, "max": 89999}
        r = evaluate(b)
        self.assertIn("R4", rules(r))

    def test_r5_above_band(self):
        b = base(); b["salary"] = {"min": 150000, "max": 174999}
        r = evaluate(b)
        self.assertIn("R5", rules(r))

    def test_salary_straddle_is_clean(self):
        b = base(); b["salary"] = {"min": 90000, "max": 109999}
        r = evaluate(b)
        self.assertEqual(r["verdict"], "ALLOW")

    def test_salary_skips_without_band(self):
        b = base(); b["posting"] = {"salary_min": None, "salary_max": None}
        b["salary"] = {"min": 200000, "max": 224999}
        r = evaluate(b)
        self.assertEqual(r["verdict"], "ALLOW")
        self.assertTrue(any("skipped" in n for n in r["notes"]))

    def test_r6_stale_field(self):
        b = base(); b["contact"]["email"] = {
            "submitted": "old@x.com", "profile": "a@x.com", "account": "old@x.com"}
        r = evaluate(b)
        self.assertIn("R6", rules(r))

    def test_r6_no_fire_when_account_matches_profile(self):
        b = copy.deepcopy(base())
        r = evaluate(b)
        self.assertNotIn("R6", rules(r))

    def test_r7_missing_fillable(self):
        b = base(); b["required"][0]["submitted"] = ""
        r = evaluate(b)
        self.assertIn("R7", rules(r))

    def test_r7_unanswered_eligibility(self):
        b = base(); b["answers"] = {"authorized": None, "sponsorship": None}
        r = evaluate(b)
        self.assertIn("R7", rules(r))
        self.assertEqual(r["verdict"], "HOLD")

    def test_r8_voluntary_prefill_blocks(self):
        b = base(); b["voluntary"][0]["set_by"] = "system"
        r = evaluate(b)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertIn("R8", rules(r))

    def test_block_beats_hold(self):
        b = base(); b["answers"] = {"authorized": False, "sponsorship": False}
        b["salary"] = {"min": 80000, "max": 89999}
        r = evaluate(b)
        self.assertEqual(r["verdict"], "BLOCK")


if __name__ == "__main__":
    unittest.main()
