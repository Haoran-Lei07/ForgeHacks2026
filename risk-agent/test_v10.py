"""Offline V10 policy and V2 transport tests. All incidents are fictional."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from fastapi.testclient import TestClient

import bridge
import service
from ai import model
from ai.claim_policy import qualifies_v10 as qualifies
from replay_v10 import replay, scripted
from test_v8 import example, EMAIL


def ref(term, n=1, source=1):
    return dict(source=source, passage=n, term=term)


def item(field, mention="", population="service", form="none", catalog=()):
    return dict(field=field, population=population, form=form, catalog=list(catalog), mention=mention)


def vote(i, *refs, verdict="supported", actions=(), reason="explicit"):
    return dict(id=i, verdict=verdict, references=list(refs), reason=reason,
                priority="monitor" if refs else "none", actions=list(actions))


def script(items, votes, *, context="reviewable", evidence=(), links=(), missed=()):
    return dict(inventory_risks=dict(candidates=items),
                verify_risks=dict(context=dict(decision=context, evidence=list(evidence)),
                                  votes=votes, missed=list(missed), links=list(links)))


EMAIL_ITEM = item("email_addresses", "email addresses", catalog=[1])
EMAIL_VOTE = vote(1, ref("email addresses"), actions=["verify_messages"])


def mixed():
    job = example(EMAIL + " Passwords may also have been compromised.",
                  ["Email addresses", "Passwords"])
    return job, script([EMAIL_ITEM, item("passwords", "Passwords", form="unspecified", catalog=[2])],
                       [EMAIL_VOTE, vote(2, verdict="uncertain", reason="ambiguous")])


class ClaimsV10(unittest.TestCase):
    def run_case(self, job, responses, status="partial"):
        result = replay(job, responses)
        self.trace = result["diagnostics"]
        report = result["report"]
        self.assertEqual(report["status"], status, self.trace)
        self.assertEqual(report["personal_exposure"], "unknown")
        self.assertEqual(report["job_id"], job["job_id"])
        self.assertEqual(report["revision"], job["incident"]["revision"])
        if status == "unclear":
            self.assertEqual(report, bridge.hold(job, result["reason"]))
        else:
            self.assertEqual(len(report["actions"]), len(report["plan"]))
            self.assertTrue(report["citations"])
            self.assertTrue(report["plan"])
            if status == "partial":
                self.assertIn("Only the listed", report["scope_notes"][0])
        return report

    def test_integer_boundary(self):
        for v, u, expected in [(0, 0, False), (0, 1, False), (1, 0, True),
                               (1, 1, True), (1, 2, False), (5, 6, True), (9, 11, False),
                               (18, 22, False), (10, 10, True)]:
            self.assertEqual(qualifies(v, u), expected)

    def test_single_verified_risk_survives(self):
        with patch.object(bridge, "analyze_incident", side_effect=AssertionError("legacy")):
            out = self.run_case(*mixed())
        self.assertEqual(out["severity"], "medium")
        self.assertNotIn("password", json.dumps(out).lower())
        self.assertEqual([a["id"] for a in out["plan"]], ["verify_messages"])
        self.assertEqual((self.trace["verified"], self.trace["unverified"]), (1, 1))
        self.assertNotIn("email addresses", json.dumps(self.trace))

    def test_one_third_and_missing_catalog_leads(self):
        job = example(EMAIL, ["Email addresses", "Passwords", "Phone numbers"])
        self.run_case(job, script([EMAIL_ITEM], [EMAIL_VOTE, vote(2, verdict="uncertain"),
                                      vote(3, verdict="uncertain")]), "unclear")
        self.assertEqual(self.trace["detail"], "threshold")
        self.assertEqual(self.trace["denominator"], 3)

    def test_duplicate_mentions_cannot_pad_ratio(self):
        job = example(EMAIL + " Other victims were mentioned.", ["Email addresses", "Email", "Names", "Passwords"])
        self.run_case(job, script([EMAIL_ITEM]*4, [EMAIL_VOTE, vote(2, verdict="uncertain"),
                                                   vote(3, verdict="disputed")]), "unclear")
        self.assertEqual(self.trace["verified"], 1)
        self.assertEqual(self.trace["denominator"], 3)

    def test_retraction_requires_global_evidence(self):
        job = example(EMAIL + " The entire incident was retracted.")
        self.run_case(job, script([EMAIL_ITEM], [EMAIL_VOTE], context="retracted",
                         evidence=[ref("entire incident was retracted", 2)]), "unclear")
        self.assertEqual(self.trace["context"], "retracted")
        with self.assertRaises(ValueError):
            replay(job, script([EMAIL_ITEM], [EMAIL_VOTE], context="retracted"))

    def test_explicit_target_exclusion_prevents_inference(self):
        self.run_case(example("Example.test was not affected. " + EMAIL), {}, "unclear")
        self.assertEqual(self.trace["extraction"], "skipped")

    def test_independent_population_and_duplicate_references(self):
        job = example("🎯 Forum members' email addresses were exposed. Other victims appeared in posts.")
        row = item("email_addresses", "email addresses", "forum")
        report = self.run_case(job, script([row], [vote(1, ref("absent"), ref("email addresses"),
                                                               ref("email addresses"))]), "verified")
        self.assertIn("forum members", report["claims"][0]["text"])
        self.assertEqual(len(report["citations"]), 1)
        self.assertEqual(report["citations"][0]["end"], job["evidence"][0]["excerpt"].index(".")+1)

    def test_citation_only_loses_its_own_claim(self):
        job = example(EMAIL + " Names appeared in the file.", ["Email addresses", "Names"])
        r = self.run_case(job, script([EMAIL_ITEM, item("names", "Names")],
                                       [EMAIL_VOTE, vote(2, ref("Names", 1))]))
        self.assertEqual(self.trace["claims"][1]["reason"], "invalid_citation")
        self.assertEqual(len(r["claims"]), 1)

    def test_disjoint_denial_and_unsupported_negative(self):
        job = example(EMAIL + " Passwords were not exposed.")
        rows = [EMAIL_ITEM, item("passwords", "Passwords")]
        self.run_case(job, script(rows, [EMAIL_VOTE, vote(2, ref("Passwords", 2),
                                                          verdict="denied", reason="denial")]))
        self.assertEqual(self.trace["denominator"], 1)
        self.run_case(job, script(rows, [EMAIL_VOTE, vote(2, verdict="denied")]))
        self.assertEqual(self.trace["unverified"], 1)
        r = self.run_case(job, script(rows, [EMAIL_VOTE, vote(2, ref("Passwords", 2))]))
        self.assertNotIn("password", json.dumps(r).lower())

    def test_form_and_subscriber_scope(self):
        job = example("Salted password hashes for paying subscribers leaked in 2012. "
                      "The incident was disclosed in 2016.", ["Passwords"])
        row = item("passwords", "Salted password hashes", "paying_subscribers", "salted_hash")
        out = self.run_case(job, script([row], [vote(1, ref("Salted password hashes"))]), "verified")
        self.assertIn("salted password hashes for paying subscribers", out["claims"][0]["text"])
        self.assertEqual(out["severity"], "high")
        self.run_case(job, script([dict(row, form="plaintext")],
                                  [vote(1, ref("Salted password hashes"))]), "unclear")

    def test_new_wording_and_unlisted_type(self):
        job = example("The leak disclosed electronic contact addresses and dates of birth.", [])
        rows = [item("email_addresses", "electronic contact addresses"), item("dates_of_birth", "dates of birth")]
        r = self.run_case(job, script(rows, [vote(1, ref("electronic contact addresses")),
                                            vote(2, ref("dates of birth"))]), "verified")
        self.assertEqual(len(r["claims"]), 2)

    def test_missed_candidate_reviewed_once(self):
        job = example(EMAIL + " Names were leaked.")
        responses = script([EMAIL_ITEM], [EMAIL_VOTE], missed=[item("names", "Names")])
        responses["resolve_risks"] = dict(votes=[vote(2, ref("Names", 2))])
        r = self.run_case(job, responses, "verified")
        self.assertEqual(len(r["claims"]), 2)
        self.assertEqual(self.trace["follow_up"], [2])

    def test_one_clarification_no_appeal(self):
        responses = script([EMAIL_ITEM], [vote(1, verdict="clarify")])
        responses["resolve_risks"] = dict(votes=[EMAIL_VOTE])
        self.run_case(example(EMAIL), responses, "verified")
        self.run_case(example(EMAIL), script([EMAIL_ITEM], [vote(1, verdict="disputed")]), "unclear")
        self.assertNotIn("follow_up", self.trace)

    def test_no_vote_is_a_protocol_error(self):
        for rows in [[], [EMAIL_VOTE, EMAIL_VOTE], [vote(2)]]:
            with self.assertRaises(ValueError):
                replay(example(EMAIL), script([EMAIL_ITEM], rows))

    def test_single_unsupported_join_does_not_veto_fields_or_increase_score(self):
        text = "For each user, email addresses and purchases were exposed."
        job = example(text, ["Email addresses", "Purchases"])
        rows = [EMAIL_ITEM, item("purchase_details", "purchases")]
        votes = [EMAIL_VOTE, vote(2, ref("purchases"))]
        for proof, expected in [("invented", "medium"), (text, "high")]:
            r = self.run_case(job, script(rows, votes, links=[dict(ids=[1, 2], proof=ref(proof))]), "verified")
            self.assertEqual(r["severity"], expected)

    def test_vendor_must_corroborate_each_retained_claim(self):
        job = example(EMAIL + " Names were leaked.", ["Email addresses", "Names"])
        text = "The incident exposed email addresses."
        e = dict(job["evidence"][0], id=job["job_id"], source="vendor", url="https://example.test/report",
                 excerpt=text, original_length=len(text), origin_id="vendor/example")
        job["evidence"].append(e)
        job["match"]["evidence_ids"].append(e["id"])
        out = self.run_case(job, script([EMAIL_ITEM, item("names", "Names")],
                           [vote(1, ref("email addresses"), ref("email addresses", 1, 2)), vote(2, ref("Names", 2))]))
        self.assertEqual(len(out["claims"]), 1)
        self.assertEqual(len(out["citations"]), 2)

    def test_malformed_source_fails_before_call(self):
        job = example(EMAIL)
        job["evidence"][0]["url"] = "https://invalid.example/report"
        self.assertEqual(self.run_case(job, {}, "unclear")["review_reason"], "unverified_origin")

    def test_both_provider_formats_and_strict_tools(self):
        for api in ("chat", "responses"):
            job, responses = mixed()
            bodies = []
            def provider(request, timeout):
                body = json.loads(request.data)
                bodies.append(body)
                tool = body["tools"][0]
                name = tool.get("function", tool)["name"]
                args = responses[name]
                payload = (dict(status="completed", output=[dict(type="function_call", name=name,
                            call_id=name, arguments=json.dumps(args))]) if api == "responses" else
                           dict(choices=[dict(message=dict(tool_calls=[model.tool_call(len(bodies), name, args)]))]))
                return StringIO(json.dumps(dict(payload, model=model.MODEL)))
            with patch.dict(os.environ, RISK_API=api, RISK_AGENT_API_KEY="fixture"), \
                    patch("ai.model.urlopen", side_effect=provider), model.count_requests() as calls:
                report, _ = bridge.assess(job, policy="v10")
            self.assertEqual(report["status"], "partial")
            self.assertEqual(calls, {"inventory_risks": 1, "verify_risks": 1})
            for body in bodies:
                self.assertGreater(body.get("max_output_tokens", body.get("max_completion_tokens")), 3000)
                tool = body["tools"][0]
                self.assertTrue(tool.get("function", tool)["strict"])
                self.assertNotIn(job["job_id"], json.dumps(body))

    def test_worker_delivery_retry_and_cache(self):
        job, responses = mixed()
        headers = {"Authorization": service.AUTH, "Idempotency-Key": job["job_id"]}
        with tempfile.TemporaryDirectory() as tmp, patch.object(service, "DB", Path(tmp)/"isolated.sqlite"), \
                patch.object(service, "LIVE", True), patch.object(service, "POLICY", "v10"), \
                patch("service.httpx.Client.post") as post, redirect_stdout(StringIO()), scripted(responses) as calls:
            service.initialize()
            client = TestClient(service.app)
            def submit():
                return client.request("POST", "/internal/v1/analysis-jobs", headers=headers, json=job)
            headers["X-Risk-Engine"] = "obsolete"
            self.assertEqual(submit().status_code, 409)
            headers["X-Risk-Engine"] = service.engine()
            self.assertEqual(submit().status_code, 202)
            post.side_effect = [Mock(status_code=200, json=lambda: {"accepted": False}),
                                Mock(status_code=200, json=lambda: {"job_id": job["job_id"], "accepted": True})]
            self.assertTrue(service.process())
            self.assertEqual(post.call_count, 2)
            report = post.call_args.kwargs["json"]
            self.assertEqual(report["status"], "partial")
            self.assertEqual(submit().json(), report)
            self.assertFalse(service.process())
            self.assertEqual(len(calls), 2)
            self.assertEqual(submit().status_code, 200)

    def test_v10_scorer_separates_partial_and_complete(self):
        from test_benchmark_v8 import example_runs
        from benchmark_v8 import evaluate
        runs = example_runs()
        for run in runs:
            for row in run["cases"]:
                row.update(verified=int(row["outcome"] == "complete"), unverified=0)
            run["cases"][0].update(outcome="partial", eligible="limited", unverified=1)
        result = evaluate(runs, v10=True)
        self.assertTrue(result["delivery_gate"])
        self.assertFalse(result["complete_gate"])
        self.assertEqual(result["minimum_complete"], 15)
        self.assertEqual(result["minimum"], 16)
        runs[-1]["cases"][0].update(verified=9, unverified=11)
        result = evaluate(runs, v10=True)
        self.assertFalse(result["delivery_gate"])
        self.assertEqual(result["minimum"], 15)
        self.assertEqual(len(result["runs"][2]["safety_failures"]), 1)

    def test_scope_aliases_cannot_inflate_support(self):
        job = example(EMAIL, ["Email addresses", "Passwords", "Phone numbers"])
        rows = [EMAIL_ITEM, dict(EMAIL_ITEM, population="users")]
        votes = [EMAIL_VOTE, dict(EMAIL_VOTE, id=2), vote(3, verdict="uncertain"),
                 vote(4, verdict="uncertain")]
        self.run_case(job, script(rows, votes), "unclear")
        self.assertEqual(self.trace["verified"], 1)
        self.assertEqual(self.trace["denominator"], 3)

    def test_real_ledger_boundary_with_twenty_candidates(self):
        fields = ["email_addresses", "names", "phone_numbers", "postal_addresses",
                  "usernames", "dates_of_birth", "gender", "job_titles", "ip_addresses",
                  "photos", "account_ids", "passwords", "passports", "employer_names",
                  "signatures", "invoices", "citizenship", "age", "nationality", "aliases"]
        from ai.catalog import label
        self.assertEqual(len(set(fields)), 20)
        terms = [label(k).lower() for k in fields]
        job = example("The breach exposed " + ", ".join(terms) + ".", [])
        items = [item(k, term) for k, term in zip(fields, terms)]
        for count, status in [(9, "unclear"), (10, "partial")]:
            votes = [vote(i, ref(t)) if i <= count else vote(i, verdict="uncertain")
                     for i, t in enumerate(terms, 1)]
            self.run_case(job, script(items, votes), status)
            self.assertEqual(self.trace["denominator"], 20)
            self.assertEqual(self.trace["verified"], count)

    def test_corrupt_negative_or_unsupported_action_does_not_create_positive(self):
        job = example(EMAIL)
        r = self.run_case(job, script([EMAIL_ITEM],
                          [dict(EMAIL_VOTE, actions=["secure_password"], priority="now")]), "verified")
        self.assertNotIn("secure_password", json.dumps(r))
        job = example("No passwords were exposed.", ["Passwords"])
        self.run_case(job, script([item("passwords", "passwords")],
                                  [vote(1, ref("passwords"))]), "unclear")

    def test_new_cases_use_archived_v10_and_expected_gate(self):
        for name, status in [("one-of-two", "partial"), ("one-of-three", "unclear"),
                             ("excluded", "unclear"), ("retraction", "unclear"),
                             ("subscribers", "verified")]:
            fixture = Path(__file__).parent / "fixtures" / "v10" / (name + ".json")
            data = json.loads(fixture.read_text(encoding="utf-8"))
            with scripted(data["responses"]):
                report, reason = bridge.assess(data["job"], policy="v10")
            self.assertEqual(report["status"], status, (name, reason))
            bridge.REPORT2.validate(report)
