"""Publish a cited subset of a single service notice, with independent scoring."""
import re
from functools import partial

from . import risk
from .catalog import label
from .citations import candidates
from .notice_review import anchored, catalog_fields, inspect_notice, trusted_notice

# Only unambiguous, individually scored categories qualify for this projection.
INDEPENDENT = frozenset({
    "email_addresses", "phone_numbers", "names", "usernames", "approximate_locations",
    "postal_addresses", "job_titles", "employer_names", "passwords", "ip_addresses",
})

# Isolated denials may concern fields we are NOT publishing. Do not consume
# arbitrary negation, corrections, product exclusions or conditional statements.
DENIAL = re.compile(
    r"(?:(?:[\w &-]{1,60} (?:confirmed|stated) that "
    r"|[\w &-]{1,60} confirmed the incident and stated that )?"
    r"no (?:passwords?|authentication tokens?|banking information)"
    r"(?: (?:or|and) (?:passwords?|authentication tokens?|banking information))*"
    r" (?:were |had been |have been )(?:exposed|compromised|disclosed)"
    r"(?:, and that the incident did not enable access to [\w /-]+)?"
    r"|(?:passwords?|authentication tokens?) were not (?:disclosed|exposed|compromised))\.?",
    re.I,
)


def eligible(job, native):
    return (not job["demo"] and len(job["evidence"]) == 1
            and job["evidence"][0]["source"] == "hibp"
            and trusted_notice(job, job["evidence"][0])
            and job["match"]["decision"] == "confirmed"
            and not native["updates"]
            and not any(link["state"] == "conflicting" for link in native["links"]))


def from_votes(job, records, native, fields, audit, diagnostics):
    """Consume only this review's complete vote set. Never retry a veto."""
    if not eligible(job, native) or diagnostics is None or diagnostics.get("context_vote") != "clear":
        return None
    votes = diagnostics.get("votes", {})
    if votes.keys() != audit.checks.keys() or not set(votes.values()) <= {"supported", "unclear"}:
        return None
    accepted = {}
    catalog = catalog_fields(job["incident"]["data_classes"])
    for field, facts in fields.items():
        if field not in INDEPENDENT or field not in catalog or field in risk.HOLD:
            continue
        keys = [k for k, check in audit.checks.items() if check["data_type"] == label(field)]
        if keys and all(votes[k] == "supported" for k in keys):
            accepted[field] = facts
    if not accepted:
        return None
    # Never infer a joint effect from individual votes or ignore a material
    # unresolved relationship between retained fields.
    if any(set(row["contributor"]["fields"]) <= accepted.keys()
           for row in native["scenarios"]):
        return None
    basis = [risk.base(k, {"label": label(k), "evidence": facts}, {})
             for k, facts in sorted(accepted.items())]
    for row in native["basis"]:
        if "rule" in row and set(row["fields"]) <= accepted.keys():
            if not any(link["state"] == "linked" and link["fields"] == row["fields"]
                       for link in native["links"]):
                return None
            basis.append(row)
    score = risk.snapshot(basis)
    if not score["individual"]["level"]:
        return None
    diagnostics["omitted"] = sorted((set(records) & INDEPENDENT) - set(accepted))
    diagnostics["published_fields"] = sorted(accepted)
    return accepted, dict(native, limited=True, status="draft", basis=basis,
                          current=score, original=score, scenarios=[], links=[],
                          conditional_rules=[], review_reasons=[])


def limited_review(job, sources, records, native, audit, stops, reviewer, diagnostics):
    if not reviewer or not eligible(job, native) or diagnostics is None:
        return None
    recoverable = {"mixed_or_unknown", "blocking_risk_issue", "unresolved_fields",
                   "unscored_field", "catalog_mismatch", "unanchored", "missing_citation",
                   "qualified_context", "material_link_rating", "material_link_guidance"}
    if any(b["detail"] not in recoverable for b in stops + audit.blockers):
        return None
    catalog = catalog_fields(job["incident"]["data_classes"])
    fields = {}
    for k in sorted(INDEPENDENT.intersection(records, catalog)):
        item = records[k]
        facts = item.get("evidence", [])
        if (item["verdict"] == "exposed" and not item["needs_review"] and facts
                and item["label"] == label(k)
                and all(anchored(k, f, audit.passages, inventory=True) for f in facts)):
            fields[k] = facts
    if not fields:
        return None
    denials = set()
    for key, passage in audit.passages.items():
        if DENIAL.fullmatch(passage.quote):
            denied = set(candidates(passage.quote, inventory=True))
            if not denied or denied.intersection(fields):
                return None
            denials.add(key)
    subset = inspect_notice(job, sources, dict(sorted(fields.items())),
                            limited=True, denial_passages=denials)
    if subset.blockers:
        return None
    diagnostics["context_check"] = "limited"
    diagnostics["checks"] = {k: {"field": v["data_type"], "passage": v["passage"], "source": 1}
                             for k, v in subset.checks.items()}
    reason = subset.decision(job, partial(reviewer, limited=True), diagnostics)
    if reason and diagnostics.get("detail") != "disputed_citation":
        return None
    return from_votes(job, records, native, dict(sorted(fields.items())), subset, diagnostics)
