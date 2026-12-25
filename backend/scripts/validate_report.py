"""Check a local report against a job without making network requests."""

import argparse
from pathlib import Path

from pydantic import ValidationError

from forge.contracts import Job, Report


def validate(job, report):
    if report.job_id != job.job_id or report.revision != job.incident.revision:
        raise ValueError("Job ID or revision mismatch")
    allowed = {entry.id for entry in job.evidence}
    if any(not set(claim.evidence_ids) <= allowed for claim in report.claims):
        raise ValueError("A citation is missing from the job evidence")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("job", type=Path)
    cli.add_argument("report", type=Path)
    args = cli.parse_args()
    try:
        job = Job.model_validate_json(args.job.read_bytes())
        report = Report.model_validate_json(args.report.read_bytes())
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
