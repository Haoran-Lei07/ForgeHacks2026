import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import bridge
import service
from test_v6 import notice


def rich(text):
    job = notice("Example", text, ["Email addresses"])
    job["schema_version"] = "2.0"
    job["evidence"][0].update(original_length=len(text), origin_id="hibp/Example")
    return job


class V7(unittest.TestCase):
    def test_scope_exclusion_before_inference(self):
        job = rich("The main platform was not affected. Employee email addresses were exposed.")
        with patch.object(bridge,"analyze_incident") as model:
            report, reason = bridge.assess(job)
            bridge.REPORT2.validate(report)
            self.assertEqual(reason,"scope_excluded")
            self.assertEqual(report["review_reason"],reason)
            model.assert_not_called()

    def test_known_length(self):
        job = rich("x"*1500)
        with patch.object(bridge,"analyze_incident", side_effect=RuntimeError("reached")):
            with self.assertRaisesRegex(RuntimeError,"reached"):
                bridge.assess(job)
            job["evidence"][0]["original_length"] = 1501
            self.assertEqual(bridge.assess(job)[1],"possible_truncation")

    def test_reviewed_notice_host(self):
        job = rich("Email addresses exposed.")
        e = dict(job["evidence"][0],source="vendor",url="https://security.example.example/advisory")
        job["evidence"].append(e)
        self.assertTrue(service.allowed(job,True))
        e["url"] = "https://security.example.example.invalid/advisory"
        self.assertFalse(service.allowed(job,True))

    def test_password_qualifier(self):
        self.assertEqual(bridge.password_form("passwords",dict(quote="Passwords stored as bcrypt hashes.")), "hashed")
        self.assertEqual(bridge.password_form("passwords",dict(quote="Passwords and hashed emails.")), "unspecified")

    def test_invalid_receipts_do_not_repeat_inference(self):
        for receipt in [dict(accepted=True,job_id="foreign"),dict(accepted=False)]:
            job = rich("Email addresses exposed.")
            key = job["job_id"]
            receipt.setdefault("job_id",key)
            with tempfile.TemporaryDirectory() as tmp, patch.object(service,"DB",Path(tmp)/"queue.sqlite"), \
                    patch.object(service,"assess",return_value=(bridge.hold(job),"assessment_review")) as assess, \
                    patch("service.httpx.Client.post") as post:
                service.initialize()
                with sqlite3.connect(service.DB) as c:
                    c.execute("INSERT INTO jobs VALUES(?,?,?,NULL,'queued')",(key,"test",json.dumps(job)))
                c.close()
                post.side_effect = [Mock(status_code=200,json=lambda:receipt),
                                    Mock(status_code=200,json=lambda:dict(accepted=True,job_id=key))]
                self.assertTrue(service.process())
                self.assertEqual(post.call_count,2)
                assess.assert_called_once()
                self.assertFalse(service.process())
