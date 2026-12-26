"""V8 publication rules for schema 2.0. No model calls or callback writes."""
from . import risk
from .catalog import OWNER, label
from .decisions import direct_statement
from .citations import candidates
from .notice_review import anchored, inspect_notice
from .personalization import recommend


def action_signature(view):
    return [(a["id"], a["priority"], a["action"], a["reason"])
            for a in recommend({"risk": view})["actions"]]


def supported_view(native, fields):
    """Rebuild a public score from supported fields without hypothetical increases.

    The agent keeps its native scenarios and warnings. A malformed, opposed or
    omitted mandatory link cannot use this path. Optional linkage uncertainty
    is harmless only if every plausible alternative keeps the same user action.
    """
    issues = {code.partition(":")[0] for code in native["review_reasons"]}
    if issues - {"unproven_proposal", "unconfirmed_link"}:
        return None, "blocking_risk_issue"
    if native["status"] != ("needs_review" if issues else "draft"):
        return None, "incomplete_score"
    if any(f not in risk.FIELDS or f in risk.HOLD for f in fields):
        return None, "unscored_field"
    if native["updates"] or any(link["state"] == "conflicting" for link in native["links"]):
        return None, "unresolved_history_or_link"
    # Use the policy's original per-field scorer. A user-supplied reviewed fact
    # is never imported into a public job. Carry only verified combined rules.
    basis = [risk.base(f, {"label": label(f), "evidence": fields[f]}, {})
             for f in sorted(fields)]
    for row in native["basis"]:
        if "rule" not in row or not set(row["fields"]).issubset(fields):
            continue
        if not any(link["state"] == "linked" and link["fields"] == row["fields"]
                   for link in native["links"]):
            return None, "missing_link_proof"
        basis.append(row)
    score = risk.snapshot(basis)
    if any(score[a]["dimensions"] != native["current"][a]["dimensions"]
           for a in ("individual", "organization")):
        return None, "inconsistent_score"
    view = dict(native, status="draft", basis=basis, current=score, original=score,
                scenarios=[], review_reasons=[])
    for scenario in native["scenarios"]:
        if scenario["assumption"] != "linkage":
            return None, "disputed_exposure"
        proposed = basis + [scenario["contributor"]]
        alt = risk.snapshot(proposed)
        if any(alt[a]["level"] != score[a]["level"] for a in ("individual", "organization")):
            return None, "material_link_rating"
        if action_signature(view) != action_signature(dict(view, basis=proposed, current=alt, original=alt)):
            return None, "material_link_guidance"
    return view, None


def denial_preview(job, sources, records, fields, view):
    """Shadow only. No callback-shaped object and no paid review.

    Require exact standalone denials of distinct fields, complete positive
    coverage and a direct affirmative statement. Never infer that another
    source's silence is a denial. Never omit an uncertain or disputed field.
    """
    if len(sources) != 1 or not fields or not view or not view["current"]["individual"]["level"]:
        return None
    denied = set(records) - set(fields)
    if not denied or any(k not in OWNER or k.endswith("_general") for k in denied):
        return None
    audit = inspect_notice(job, sources, fields)
    positions = set()
    for k in denied:
        item = records[k]
        if item["verdict"] != "ruled_out" or item["needs_review"] or not item["evidence"]:
            return None
        for fact in item["evidence"]:
            if fact["verdict"] != "ruled_out" or not anchored(
                    k, fact, audit.passages, inventory=True, verdict="ruled_out"):
                return None
            terms = candidates(fact["quote"], inventory=True)
            if set(terms) != {k} or direct_statement(fact["quote"], terms) != "ruled_out":
                return None
            positions.add((fact["source_id"], fact["passage"]))
    preview = inspect_notice(job, sources, fields, denial_passages=positions)
    if preview.blockers or not preview.simple:
        return None
    guide = recommend({"risk": view})
    if guide["review_required"] or not guide["actions"]:
        return None
    return {"mode": "shadow_only", "supported": sorted(fields), "denied": sorted(denied),
            "individual_level": view["current"]["individual"]["level"],
            "actions": [a["id"] for a in guide["actions"]],
            "citations": [{"claim": i, "field": k, "passage": fact["passage"],
                           "start": fact["start"], "end": fact["end"]}
                          for i, (k, facts) in enumerate(fields.items()) for fact in facts]}


def evaluate(job, result, sources, records, reviewer, diagnostics, *, allow_partial=False):
    """Evaluate all safe local checks before at most one contextual review."""
    assessment, native = result["assessment"], result["risk"]
    fields = {k: item.get("evidence", []) for k, item in records.items()
              if k in OWNER and k != "other" and item["verdict"] == "exposed"
              and not item["needs_review"]}
    audit = inspect_notice(job, sources, fields)
    stops = []

    def block(reason, detail):
        stops.append(dict(reason=reason, detail=detail))

    if any(v.get("reason") == "ambiguous_repeat" for v in records.values()):
        block("ambiguous_repeat", "unresolved_repeat")
    if assessment["status"] != "draft" or assessment["review_fields"]:
        block("assessment_review", "unresolved_fields")
    if len(records) != sum(len(g["types"]) for g in assessment["categories"].values()):
        block("field_review", "duplicate_field")
    if any(records[k]["label"] != label(k) for k in fields):
        block("field_review", "label_mismatch")
    if any(b["detail"] in ("unanchored", "missing_citation") for b in audit.blockers):
        # An incomplete fact cannot enter scoring or a paid clarification.
        view = None
    else:
        view, problem = supported_view(native, fields)
        if problem:
            block("assessment_review", problem)
        elif not view["current"]["individual"]["level"]:
            block("individual_impact_unknown", "no_individual_rating")
    if set(records) != set(fields):
        block("field_review", "mixed_or_unknown")
    if len(sources) > 1 and any({f.get("source_id") for f in facts} != set(sources)
                                for facts in fields.values()):
        block("conflicting_sources", "missing_corroboration")
    if native["review_reasons"]:
        # Require a full contextual vote for every recovered optional link.
        audit.simple = False

    if diagnostics is not None:
        diagnostics["blockers"] = stops + audit.blockers
        source_no = {key: i for i, key in enumerate(sources, 1)}
        diagnostics["checks"] = {
            key: {"source": source_no[item["source"]], "passage": item["passage"],
                  "field": item["data_type"]}
            for key, item in audit.checks.items()
        }
        diagnostics["omitted"] = sorted({k if k in OWNER else "other" for k in set(records) - set(fields)})
        diagnostics["context_check"] = "skipped"
        if audit.gaps:
            diagnostics["catalog"] = audit.gaps
        if native["review_reasons"]:
            diagnostics["risk_checks"] = sorted({s.partition(":")[0] for s in native["review_reasons"]})
        if len(stops) == 1 and stops[0]["detail"] == "mixed_or_unknown" and not native["review_reasons"]:
            preview = denial_preview(job, sources, records, fields, view)
            if preview:
                diagnostics["preview"] = preview
    if allow_partial and (stops or audit.blockers):
        from .limited import limited_review
        subset = limited_review(job, sources, records, native, audit, stops, reviewer, diagnostics)
        if subset:
            return subset, None
    if stops:
        return None, stops[0]["reason"]
    if diagnostics is not None and not audit.blockers:
        diagnostics["context_check"] = "direct" if audit.simple else "required"
    reason = audit.decision(job, reviewer, diagnostics)
    if reason:
        if allow_partial and reason == "context_review" and not audit.blockers:
            from .limited import from_votes
            subset = from_votes(job, records, native, fields, audit, diagnostics)
            if subset:
                return subset, None
        if diagnostics is not None and not audit.blockers:
            diagnostics["blockers"].append({"reason": reason, "detail": diagnostics.get("detail", "review")})
        return None, reason
    return (fields, view), None
