import json

import httpx
import pytest

from forge import monitoring, terra


def test_classifier_is_opt_in(monkeypatch):
    monkeypatch.setenv("FORGE_MONITOR_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    assert monitoring.classifier() is None
    monkeypatch.setattr(monitoring, "LOCAL", False)
    assert monitoring.classifier() is terra.predict
    monkeypatch.delenv("OPENAI_API_KEY")
    monkeypatch.setattr(terra, "read_key", lambda: None)
    assert monitoring.classifier() is None


def test_verification_and_payload(monkeypatch):
    calls = []

    def post(url, **kwargs):
        calls.append(url)
        assert url == "https://api.openai.com/v1/responses"
        assert not kwargs["follow_redirects"]
        body = kwargs["json"]
        assert body["store"] is False
        assert body["model"] == "gpt-6.1-terra"
        assert json.loads(body["input"]) == terra.SAMPLE
        assert "test-secret" not in json.dumps(body)
        answer = {
            "id": "svc1",
            "decision": "review",
            "reason": "product_mentioned",
            "evidence_id": "ev1",
            "quote": "Notes Example",
        }
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "status": "completed",
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {"type": "output_text", "text": json.dumps(answer)}
                        ],
                    }
                ],
            },
        )

    monkeypatch.setattr(terra.httpx, "post", post)
    assert terra.check_key("test-secret") == "verified"
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("code", "status"),
    [(401, "unauthorized"), (403, "permission_denied"), (429, "rate_or_quota_limit")],
)
def test_safe_errors(monkeypatch, code, status, capsys):
    def post(url, **kwargs):
        return httpx.Response(code, request=httpx.Request("POST", url), text="secret")

    monkeypatch.setattr(terra.httpx, "post", post)
    assert terra.check_key("secret") == status
    assert capsys.readouterr() == ("", "")
