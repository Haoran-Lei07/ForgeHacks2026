"""The current policy must never promote a disputed notice or an unsupported field."""
import json
from pathlib import Path
import unittest

from replay_v8 import replay
from test_v8 import EMAIL, EMAIL_ROW, example, votes


class LimitedTests(unittest.TestCase):
    def mixed(self, vote):
        fixture = Path(__file__).parent / "fixtures/v8/mixed.json"
        return replay(**json.loads(fixture.read_text()), votes=vote, allow_partial=True)

    def test_separate_denial(self):
        row = self.mixed(votes(1))
        report = row["report"]
        self.assertEqual(report["status"], "partial")
        self.assertEqual(report["personal_exposure"], "unknown")
        self.assertEqual([r["field"] for r in report["citations"]], ["email_addresses"])
        self.assertEqual([r["id"] for r in report["plan"]], ["verify_messages"])
        self.assertTrue(report["scope_notes"])
        self.assertEqual(row["calls"].count("review_claims"), 1)

    def test_context_veto_and_no_surviving_claim(self):
        for vote in [votes(1, context="hold"), votes(1, claim_1="unclear")]:
            row = self.mixed(vote)
            self.assertEqual(row["report"]["status"], "unclear")
            self.assertFalse(row["report"]["claims"])
            self.assertFalse(row["report"]["actions"])
            self.assertEqual(row["calls"].count("review_claims"), 1)

    def test_catalog_omission_never_creates_a_password_claim(self):
        job = example(EMAIL, ["Email addresses", "Passwords"])
        row = replay(job, {"report_1": EMAIL_ROW}, votes(1), allow_partial=True)
        self.assertEqual(row["report"]["status"], "partial")
        self.assertEqual(row["diagnostics"]["published_fields"], ["email_addresses"])
        self.assertNotIn("password", json.dumps(row["report"]).lower())

    def test_single_disputed_field_does_not_trigger_a_second_review(self):
        job = example("The breach exposed email addresses and names.", ["Email addresses", "Names"])
        decisions = {"report_1": dict(EMAIL_ROW, p1_names="exposed", links=[])}
        row = replay(job, decisions, votes(2, claim_2="unclear"), allow_partial=True)
        self.assertEqual(row["report"]["status"], "partial")
        self.assertEqual(len(row["report"]["claims"]), 1)
        self.assertEqual(row["report"]["citations"][0]["claim_index"], 0)
        self.assertEqual(row["calls"].count("review_claims"), 1)
        veto = replay(job, decisions, votes(2, context="hold", claim_2="unclear"), allow_partial=True)
        self.assertEqual(veto["report"]["status"], "unclear")

    def test_withdrawal_is_not_an_omittable_field(self):
        job = example(EMAIL + " The report was withdrawn.", ["Email addresses", "Names"])
        row = replay(job, {"report_1": EMAIL_ROW}, allow_partial=True)
        self.assertEqual(row["report"]["status"], "unclear")
        self.assertNotIn("review_claims", row["calls"])
