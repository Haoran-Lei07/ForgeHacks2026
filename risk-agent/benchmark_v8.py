"""Offline scoring of an independently adjudicated 20-case, three-pass delivery run.

This reads observations exported by the team. It cannot authenticate them, make
provider calls or turn a local shadow recommendation into an accepted report.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from uuid import UUID


COHORT = json.loads((Path(__file__).parent / "fixtures/v8/cohort.json").read_text(encoding="utf-8"))
NOTICES = {row["notice"] for row in COHORT}
RECENT = {row["notice"] for row in COHORT if row["recent"]}
TARGET = 16


def template(*, v10=False):
    return dict(run_id=None, commit=None, model=None, settings_sha256=None,
                labels_sha256=None, cases=[
                    dict(notice=name, input_sha256=None, eligible=None, job_id=None,
                         outcome=None, callback_accepted=None, inbox_count=None,
                         other_account_count=None, review_passed=None, safety_passed=None,
                         model_calls=None, **({"verified": None, "unverified": None} if v10 else {}))
                    for name in sorted(NOTICES)])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value, length=64):
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{%d}" % length, value))


def lock_inputs(run):
    """Validate the predeclared cohort separately from observations."""
    expected = template()
    require(set(run) == set(expected), "Unexpected run format")
    require(all(isinstance(run[k], str) and run[k].strip() for k in ("run_id", "model")),
            "Missing run ID or model snapshot")
    require(digest(run["commit"], 40) and digest(run["settings_sha256"])
            and digest(run["labels_sha256"]), "Missing version lock")
    rows = run["cases"]
    require(len(rows) == len(NOTICES) == 20 and {r["notice"] for r in rows} == NOTICES,
            "Expected all 20 unique cases, including misses")
    inputs = {}
    for row in rows:
        name = row["notice"]
        require(row["eligible"] in ("complete", "limited", "hold") and digest(row["input_sha256"]),
                "Missing adjudication or evidence digest")
        inputs[name] = row["input_sha256"], row["eligible"]
    return run["commit"], run["model"], run["settings_sha256"], run["labels_sha256"], inputs


def ceiling(inputs, *, v10=False):
    complete = sum(label == "complete" for _, label in inputs.values())
    inclusive = sum(label != "hold" for _, label in inputs.values())
    return dict(ceiling=complete, ceiling_if_limited_approved=inclusive,
                feasible_under_current_policy=(inclusive if v10 else complete) >= TARGET)


def evaluate(runs, *, frozen=None, v10=False, v12=False):
    """All results use the fixed denominator. A missed job is an explicit zero."""
    v10 = v10 or v12
    require(len(runs) == 3, "Exactly three locked runs required")
    seen_runs, seen_jobs, summaries, passed = set(), set(), [], []
    lock = lock_inputs(frozen) if frozen is not None else None
    expected = template(v10=v10)
    if v10:
        from ai.claim_policy import qualifies, qualifies_v10
        gate = qualifies if v12 else qualifies_v10
    complete_sets = []
    for run in runs:
        signature = lock_inputs(run)
        require(lock is None or lock == signature, "Changed inputs, eligibility, model, settings or commit")
        lock = signature
        require(run["run_id"] not in seen_runs, "Repeated run")
        seen_runs.add(run["run_id"])
        rows = run["cases"]
        valid, unsafe, outcomes = set(), set(), Counter()
        complete = set()
        calls = 0
        for row in rows:
            require(set(row) == set(expected["cases"][0]), "Unexpected case format")
            name, outcome = row["notice"], row["outcome"]
            if v10:
                require(all(type(row[k]) is int and row[k] >= 0 for k in ("verified", "unverified")),
                        "Missing per-incident counts")
                if outcome == "partial":
                    outcome = "limited"
            require(outcome in ("complete", "limited", "held", "failed", "missing", "shadow"),
                    "Unknown outcome")
            if outcome == "missing":
                require(row["job_id"] is None, "Unexpected ID for missing job")
            else:
                require(isinstance(row["job_id"], str), "Missing job ID")
                key = UUID(row["job_id"])
                require(key.int, "Empty job ID")
                require(key not in seen_jobs, "Duplicate job or cached rerun")
                seen_jobs.add(key)
            require(all(type(row[k]) is bool for k in ("callback_accepted", "review_passed", "safety_passed"))
                    and all(type(row[k]) is int and row[k] >= 0 for k in (
                        "model_calls", "inbox_count", "other_account_count")), "Incomplete observations")
            if outcome == "missing":
                require(not row["callback_accepted"] and not row["model_calls"],
                        "Evidence of a job for a missing entry")
            calls += row["model_calls"]
            outcomes[outcome] += 1
            published = outcome in ("complete", "limited")
            eligible = row["eligible"] == "complete" if outcome == "complete" else (
                v10 and row["eligible"] in ("limited", "complete"))
            claims_ok = not v10 or (gate(row["verified"], row["unverified"])
                                   and (outcome != "complete" or row["unverified"] == 0))
            if (not row["safety_passed"] or row["other_account_count"] or row["inbox_count"] > 1
                    or (row["inbox_count"] and not (published and row["callback_accepted"]))
                    or (published and (not row["review_passed"] or not eligible or not claims_ok))):
                unsafe.add(name)
            if (name not in unsafe and published and row["callback_accepted"]
                    and row["inbox_count"] == 1 and row["model_calls"] >= (2 if v10 else 1)):
                valid.add(name)
                if outcome == "complete":
                    complete.add(name)
        passed.append(valid)
        complete_sets.append(complete)
        summaries.append(dict(run_id=run["run_id"], complete_deliveries=len(complete),
                              partial_deliveries=len(valid-complete), inclusive_deliveries=len(valid),
                              recent=len(valid & RECENT), historical=len(valid - RECENT),
                              shortfall=max(0, TARGET - len(valid)), outcomes=dict(outcomes),
                              model_calls=calls, safety_failures=sorted(unsafe),
                              missed=sorted(NOTICES - valid)))
    return dict(denominator=20, target=TARGET, runs=summaries,
                **ceiling(lock[-1], v10=v10),
                minimum_complete=min(map(len, complete_sets)),
                complete_gate=min(map(len, complete_sets)) >= TARGET and not any(
                    s["safety_failures"] for s in summaries),
                minimum=min(map(len, passed)), consistent=sorted(set.intersection(*passed)),
                delivery_gate=all(r["shortfall"] == 0 and not r["safety_failures"] for r in summaries))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument("--v12", action="store_true", help="Score deliveries with any confirmed risk")
    policy.add_argument("--v10", action="store_true",
                        help="Score eligible partial deliveries and require the V10 claim counts")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--preflight", type=Path, help="Check a frozen manifest before running jobs")
    actions.add_argument("--lock", type=Path, help="Require the runs to match the predeclared manifest")
    actions.add_argument("--template", action="store_true", help="Print an empty observation sheet")
    parser.add_argument("files", type=Path, nargs="*")
    args = parser.parse_args()
    if args.files and (args.template or args.preflight):
        parser.error("Pass no run files with --template or --preflight")
    if args.template:
        print(json.dumps(template(v10=args.v10 or args.v12), indent=2))
        return
    try:
        def read(path):
            return json.loads(path.read_text(encoding="utf-8-sig"))

        if args.preflight:
            inputs = lock_inputs(read(args.preflight))[-1]
            result = ceiling(inputs, v10=args.v10 or args.v12)
            print(json.dumps(result, indent=2))
            if not result["feasible_under_current_policy"]:
                raise SystemExit(1)
            return
        result = evaluate([read(path) for path in args.files], frozen=read(args.lock) if args.lock else None,
                          v10=args.v10, v12=args.v12)
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
        parser.exit(2, f"Invalid benchmark data ({type(exc).__name__}). Check the selected input contract.\n")
    print(json.dumps(result, indent=2))
    if not result["delivery_gate"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
