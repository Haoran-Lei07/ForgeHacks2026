"""Replay one public HIBP catalog entry in isolation. No database or delivery."""

import argparse
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / folder) for folder in ("backend", "risk-agent")]


def main():
    from forge.contracts import JobV2, ReportV2
    from forge.monitoring import PUBLIC_NAMES
    from forge.credentials import read_key
    from forge.source import fetch, parse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("incident", help="Public HIBP Name, e.g. Adobe")
    parser.add_argument(
        "--analyze", action="store_true", help="Run one paid Risk Agent analysis"
    )
    args = parser.parse_args()
    rejected = []
    catalog = parse(fetch(), False, rejected)
    row = next(
        (r for r in catalog if r["name"] == args.incident and r["state"] == "active"),
        None,
    )
    if not row or not row["domain"] or row["original_length"] > 1500:
        parser.error(
            "Choose an active notice with an explicit domain and an untruncated excerpt."
        )
    print("Public catalog entries", len(catalog), "rejected", len(rejected))
    print("Have I Been Pwned", row["url"], row["domain"])
    print("Isolated replay. No subscriptions, database writes or notifications.")
    if not args.analyze:
        print("Preview only. No model calls.")
        return
    from ai.model import verified_models
    from bridge import assess
    from service import allowed

    key = os.getenv("RISK_AGENT_API_KEY") or read_key("ForgeHacks2026/OpenAI/Risk")
    if not key:
        parser.error("Configure a Risk Agent key before using --analyze.")
    os.environ.update(RISK_AGENT_API_KEY=key, RISK_API="responses")
    eid = uuid4()
    job = JobV2(
        schema_version="2.0",
        job_id=uuid4(),
        scope="service_only",
        demo=False,
        personal_exposure="unknown",
        incident={
            "id": uuid4(),
            "title": row["title"],
            "revision": 1,
            "kind": "breach",
            "occurred_on": row["occurred"],
            "published_at": row["published"],
            "data_classes": row["classes"],
        },
        service={"id": uuid4(), "domain": row["domain"], "name": PUBLIC_NAMES.get(row["domain"],row["domain"])},
        match={
            "decision": "confirmed",
            "method": "exact_domain",
            "reason_code": "affected_domain_listed",
            "evidence_ids": [eid],
        },
        evidence=[
            {
                "id": eid,
                "source": "hibp",
                "origin_id": "hibp/" + row["name"],
                "original_length": row["original_length"],
                "url": row["url"],
                "excerpt": row["excerpt"],
                "retrieved_at": datetime.now(UTC),
            }
        ],
    ).model_dump(mode="json")
    if not allowed(job, True):
        parser.error("Not a live public source.")
    with verified_models() as models:
        output, reason = assess(job)
        report = ReportV2.model_validate(output)
        if (
            (not models and reason not in ("scope_excluded", "context_review", "unsafe_instruction"))
            or str(report.job_id) != job["job_id"]
            or report.revision != job["incident"]["revision"]
        ):
            raise ValueError("Unconfirmed model or mismatched report")
        print("Model responses", len(models), sorted(set(models)))
        print(
            "Decision",
            report.status,
            reason,
            "personal exposure",
            report.personal_exposure,
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - exclude provider payloads from console output
        sys.exit(
            "Public replay failed (" + type(exc).__name__ + "). No alert was delivered."
        )
