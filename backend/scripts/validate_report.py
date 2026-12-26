"""Check a local report against a job without making network requests."""

import argparse
from pathlib import Path

from pydantic import ValidationError

import json
from forge.contracts import parse_job, parse_report, ReportV2
from forge.jobs import valid_citations


def validate(job, report):
    if report.job_id != job.job_id or report.revision != job.incident.revision:
        raise ValueError("Job ID or revision mismatch")
    if job.schema_version != report.schema_version:
        raise ValueError("Contract version mismatch")
    if isinstance(report, ReportV2) and report.status in ("verified", "partial") and not valid_citations(
        report, job.model_dump(mode="json")["evidence"]
    ):
        raise ValueError("Invalid passage reference")
    allowed = {entry.id for entry in job.evidence}
    if any(not set(claim.evidence_ids) <= allowed for claim in report.claims):
        raise ValueError("A citation is missing from the job evidence")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("job", type=Path)
    cli.add_argument("report", type=Path)
    args = cli.parse_args()
    try:
        job = parse_job(json.loads(args.job.read_bytes()))
        report = parse_report(json.loads(args.report.read_bytes()))
        validate(job, report)
    except ValidationError as exc:
        for issue in exc.errors(include_input=False, include_url=False):
            print(exc.title, issue["type"])
        raise SystemExit(1) from None
    except OSError:
        raise SystemExit("Cannot read the input files.") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("Valid contract and evidence IDs. Factual verification belongs to C.")


if __name__ == "__main__":
    main()
