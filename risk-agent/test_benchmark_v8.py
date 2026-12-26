"""Synthetic counts exercise the scorekeeper, never the delivery system."""
import unittest
from uuid import UUID

from benchmark_v8 import COHORT, RECENT, ceiling, evaluate, lock_inputs, template


def example_runs():
    runs = []
    for n in range(3):
        run = template()
        run.update(run_id=str(n), commit="c"*40, model="fixture", settings_sha256="a"*64,
                   labels_sha256="b"*64)
        for i, row in enumerate(run["cases"]):
            row.update(input_sha256=f"{i:064x}", eligible="complete",
                       job_id=str(UUID(int=100*n+i+1)), callback_accepted=True,
                       outcome="complete" if i < 16 else "held", inbox_count=int(i < 16),
                       other_account_count=0, safety_passed=True, review_passed=i < 16,
                       model_calls=3)
        runs.append(run)
    return runs


class ScoreTests(unittest.TestCase):
    def test_cohort_counts_and_no_predicted_labels(self):
        self.assertEqual((len(COHORT), len(RECENT)), (20, 8))
        self.assertEqual([sum(c[k] == "supported" for c in COHORT) for k in ("v7_a", "v7_b")], [4, 6])
        self.assertTrue(all(r["eligible"] is None for r in template()["cases"]))

    def test_exact_threshold_and_categories(self):
        runs = example_runs()
        for run in runs:
            for row, label in zip(run["cases"][16:], ("hold", "hold", "limited", "limited")):
                row.update(eligible=label)
        result = evaluate(runs)
        self.assertTrue(result["delivery_gate"])
        self.assertEqual((result["ceiling"], result["ceiling_if_limited_approved"]), (16, 18))
        self.assertEqual(len(result["consistent"]), 16)
        for summary in result["runs"]:
            self.assertEqual(summary["recent"] + summary["historical"], 16)
            self.assertEqual(summary["model_calls"], 60)

    def test_no_pooling_and_no_credit_for_unseen_held_or_shadow(self):
        for change in [dict(inbox_count=0), dict(model_calls=0), dict(callback_accepted=False),
                       dict(outcome="held", inbox_count=0), dict(outcome="shadow", inbox_count=0),
                       dict(outcome="missing", callback_accepted=False, job_id=None, inbox_count=0,
                            model_calls=0)]:
            with self.subTest(change=change):
                runs = example_runs()
                runs[0]["cases"][16].update(outcome="complete", review_passed=True, inbox_count=1)
                runs[2]["cases"][0].update(change)
                result = evaluate(runs)
                self.assertFalse(result["delivery_gate"])
                self.assertEqual(result["minimum"], 15)
                self.assertEqual(result["runs"][2]["shortfall"], 1)

    def test_even_one_safety_failure_overrides_threshold(self):
        for change in [dict(safety_passed=False), dict(inbox_count=2), dict(other_account_count=1),
                       dict(outcome="limited"), dict(review_passed=False)]:
            runs = example_runs()
            runs[1]["cases"][17].update(outcome="complete", inbox_count=1, review_passed=True)
            runs[1]["cases"][0].update(change)
            result = evaluate(runs)
            self.assertEqual(result["minimum"], 16)
            self.assertFalse(result["delivery_gate"])
            self.assertEqual(result["runs"][1]["safety_failures"], [runs[1]["cases"][0]["notice"]])

    def test_passes_are_locked(self):
        for change in [dict(run_id="0"), dict(model="different"), dict(commit="1"*40),
                       dict(labels_sha256="1"*64), dict(settings_sha256="1"*64)]:
            runs = example_runs()
            runs[2].update(change)
            with self.assertRaises(ValueError):
                evaluate(runs)
        with self.assertRaises(ValueError):
            evaluate(example_runs()[:2])

    def test_unique_jobs_and_complete_immutable_inputs(self):
        for change in [dict(input_sha256="d"*64), dict(eligible="hold"), dict(job_id=None),
                       dict(job_id=str(UUID(int=1))), dict(model_calls=True), dict(review_passed=None)]:
            runs = example_runs()
            runs[1]["cases"][0].update(change)
            with self.assertRaises(ValueError):
                evaluate(runs)
        for change in ("duplicate", "absent"):
            runs = example_runs()
            cases = runs[1]["cases"]
            cases.pop()
            if change == "duplicate":
                cases.append(cases[0])
            with self.assertRaises(ValueError):
                evaluate(runs)

    def test_preflight_reports_an_impossible_ceiling_before_jobs_run(self):
        plan = example_runs()[0]
        for row in plan["cases"][15:]:
            row.update(eligible="limited")
        for row in plan["cases"]:
            for key in set(row) - {"notice", "input_sha256", "eligible"}:
                row[key] = None
        result = ceiling(lock_inputs(plan)[-1])
        self.assertEqual(result["ceiling"], 15)
        self.assertFalse(result["feasible_under_current_policy"])
        self.assertEqual(result["ceiling_if_limited_approved"], 20)
        with self.assertRaises(ValueError):
            evaluate(example_runs(), frozen=plan)
        with self.assertRaises(ValueError):
            lock_inputs(template())
