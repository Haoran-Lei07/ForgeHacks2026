"""SiteWatch wire projection. The model never writes callback fields."""
import json
import re
from functools import partial
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from ai.notice_review import catalog_fields, catalog_gaps, check_notice, second_read
from ai.catalog import OWNER, label
from ai.protocol import VERDICTS
from ai.agent import analyze_incident
from ai.context import excludes_mobile, password_form, public_statement, scope_excluded
from ai.publication import evaluate
from ai import claim_policy
from ai.notice_safety import UnsafeNotice, event_issue
from shared.notice_guard import unsafe
from ai.personalization import recommend

ROOT = Path(__file__).parent / 'v1'


def schema(name, version='v1'):
    return Draft202012Validator(json.loads((ROOT.parent/version/ (name+'.schema.json')).read_text()),
                                format_checker=FormatChecker())


JOB, REPORT = schema('job'), schema('report')
JOB2, REPORT2 = schema('job','v2'), schema('report','v2')
LEVEL = {1:'low', 2:'low', 3:'medium', 4:'high', 5:'critical'}


def inputs(job):
    rich = isinstance(job, dict) and job.get("schema_version") == "2.0"
    (JOB2 if rich else JOB).validate(job)
    if rich and any(len(e["excerpt"]) != min(e["original_length"], 1500) for e in job["evidence"]):
        raise ValueError("Incorrect excerpt length")
    rows = job['evidence']
    ids = {e['id'] for e in rows}
    if (len(ids) != len(rows) or [e['id'] for e in rows] != job['match']['evidence_ids']
            or any(not e['excerpt'].strip() for e in rows)
            or not job['incident']['title'].strip() or not job['service']['domain'].strip()):
        raise ValueError('Incomplete or inconsistent evidence')
    return dict(incident_id=job['incident']['id'], domain=job['service']['domain'],
                revision=job['incident']['revision'],
                reports=[dict(id=e['id'], title=job['incident']['title'], text=e['excerpt'])
                         for e in rows])


def hold(job, reason='assessment_review'):
    extra = {}
    if job['schema_version']=='2.0':
        extra = dict(review_reason=reason, citations=[], plan=[], scope_notes=[])
    return dict(**extra, schema_version=job['schema_version'], job_id=job['job_id'], revision=job['incident']['revision'],
                personal_exposure='unknown', status='unclear', severity='unknown',
                confidence='limited', claims=[], actions=[], notification_title='Service notice pending review')


def review_details(job, records, risk):
    """Local triage only. No source text, raw labels, generated terms or user answers."""
    exposed = {k for k, v in records.items() if v['verdict'] == 'exposed'}
    details = catalog_gaps(job['incident']['data_classes'], exposed)
    sources = {e['id']: i for i, e in enumerate(job['evidence'], 1)}
    # Only fixed, local codes, never the suffix which can include free text.
    issues = sorted({code.partition(':')[0] for code in risk.get('review_reasons', [])})
    if issues:
        details['issues'] = issues
    positions = {}
    for field, item in records.items():
        name = field if field in OWNER else 'other'
        for fact in item.get('evidence', ()):
            if (not isinstance(fact.get('source_id'), str) or type(fact.get('passage')) is not int
                    or fact.get('verdict') not in VERDICTS):
                continue
            pos = (sources.get(fact['source_id'], 0), fact['passage'])
            positions.setdefault(pos, set()).add(name + '=' + fact['verdict'])
    if positions:
        details['citations'] = {f's{s}.p{n}': sorted(values)
                                for (s, n), values in sorted(positions.items())}
    return details


def scope_notes(job):
    text = ' '.join(e['excerpt'] for e in job['evidence'])
    notes = []
    if re.search(r'\b(?:users|members|customers|subscribers) not using social logins?\b', text, re.I):
        notes.append('The notice limits part of this finding to accounts without social login.')
    if re.search(r'\b(?:users|members|customers|subscribers) not using single sign-on\b', text, re.I):
        notes.append('The notice limits part of this finding to accounts without single sign-on.')
    if re.search(r'\b(?:employees?|guests?|staff|pupils?|subscribers?|forum members?)\b', text, re.I):
        notes.append('The notice identifies specific groups. Check the cited passages for the affected population.')
    if re.search(r'\b(?:subset|some of|a small number|only those|separate groups|different groups)\b|\d+%|\b\d+(?:[,.]\d+)* (?:million |thousand )?(?:users|people|accounts|records|members)\b', text, re.I):
        notes.append('The reported fields may apply to different subsets of records.')
    if re.search(r"\b(?:exact |total )?number of (?:affected |impacted )?"
                 r"(?:users|accounts|people|records) (?:is|remains) (?:unclear|uncertain|unknown)\b", text, re.I):
        notes.append("The number of affected records or people remains uncertain.")
    return notes


def project(job, result, *, reviewer=None, diagnostics=None, allow_partial=False):
    """Return the backend report and a local-only reason code."""
    inc = inputs(job)
    sources = {r['id']:r['text'] for r in inc['reports']}
    assessment, risk = result['assessment'], result['risk']
    records = {k: item for group in assessment['categories'].values()
               for k, item in group['types'].items()}

    def pending(reason):
        if diagnostics is not None:
            diagnostics.update(review_details(job, records, risk))
        return hold(job, reason), reason

    if scope_excluded(job):
        return pending('scope_excluded')
    if (result['incident_id'] != inc['incident_id'] or result['domain'] != inc['domain']
            or result.get('revision') != inc['revision']
            or result['unread_ids'] or result['activity'][-1:] != ['finish']
            or sorted(result['activity'][:-1]) != sorted('read_report '+k for k in sources)):
        return pending('coverage')
    if job["schema_version"] == "2.0":
        accepted, reason = evaluate(job, result, sources, records, reviewer, diagnostics,
                                    allow_partial=allow_partial)
        if reason:
            return pending(reason)
        fields, risk = accepted
        severity = LEVEL[risk["current"]["individual"]["level"]]
        result = dict(result, risk=risk)
    else:
        if any(v.get('reason') == 'ambiguous_repeat' for v in records.values()):
            return pending('ambiguous_repeat')
        if (assessment['status'] != 'draft' or assessment['review_fields']
                or risk['status'] != 'draft' or risk['review_reasons'] or risk['scenarios']):
            return pending('assessment_review')
        severity = LEVEL.get(risk['current']['individual']['level'])
        if not severity:
            return pending('individual_impact_unknown')
        fields = {}
        for category in assessment['categories'].values():
            for field, item in category['types'].items():
                if item['verdict'] != 'exposed' or item['needs_review'] or field.startswith('other'):
                    return pending('field_review')
                facts = item.get('evidence', [])
                if field in fields or label(field) != item['label']:
                    return pending('field_review')
                fields[field] = facts
        reason = check_notice(job, sources, fields, reviewer, diagnostics=diagnostics)
        if reason:
            return pending(reason)
    rich = job['schema_version'] == '2.0'
    web_only = rich and excludes_mobile(job, sources)
    claims = []
    for field, facts in fields.items():
        ids = sorted({f['source_id'] for f in facts})
        text = (public_statement(field, facts, web_only) if rich else
                'The incident involved exposure of '+label(field).lower()+'.')
        claims.append(dict(text=text, evidence_ids=ids))
    guide = recommend(result)
    if guide['review_required']:
        return pending('guidance_review')
    proposal = dict(hold(job), status='verified', severity=severity, claims=claims,
                    actions=[a['action'] for a in guide['actions']],
                    notification_title=('Demo · ' if job['demo'] else '')+'Service security notice')
    if rich:
        refs = [
            dict(offset_unit="unicode_code_point", claim_index=i, field=field, verdict="exposed", source_id=f["source_id"],
                 passage=f["passage"], start=f["start"], end=f["end"], form=password_form(field, f))
            for i, (field, facts) in enumerate(fields.items()) for f in facts
        ]
        # Aliases inside the same passage may map to one identical wire span.
        refs = list({tuple(ref.items()): ref for ref in refs}.values())
        plan = [{k: a[k] for k in ("id","title","priority","reason","steps","done_when","remaining_risk")}
                for a in guide["actions"]]
        notes = scope_notes(job)
        if any(e["source"] == "vendor" for e in job["evidence"]):
            notes.append("Each published finding has citations from both HIBP and the reviewed service notice.")
        if catalog_gaps(job["incident"]["data_classes"], fields).get("extra"):
            notes.append("The cited text identifies additional fields beyond the catalog labels.")
        if web_only:
            notes.append("The service notice excludes the mobile app.")
        if risk.get("limited"):
            notes.insert(0, "Only the listed findings were verified. The rating and actions cover these findings only. Other data types remain unassessed.")
            proposal.update(status="partial", notification_title="Partially verified service notice")
        proposal.update(review_reason=None, citations=refs, plan=plan, scope_notes=notes)
    lines = proposal['actions'] + [c['text'] for c in claims]
    if (not (REPORT2 if rich else REPORT).is_valid(proposal) or any(re.search(
            r'https?://|www\.|[<>]|your.{0,35}(breached|exposed|leaked|compromised|stolen)|'
            r'you (have been|were|are) (affected|hacked|breached)',line,re.I) for line in lines)):
        return pending('wire_review')
    return proposal, 'partial' if proposal["status"] == "partial" else 'supported'


def rejected(job, diagnostics):
    diagnostics["context"] = "unsafe_instruction"
    return dict(hold(job, "context_review"), status="rejected",
                notification_title="Service notice blocked"), "unsafe_instruction"


def assess(job, *, diagnostics=None, allow_partial=True, policy="v12"):
    if policy not in ("v9", "v10", "v12"):
        raise ValueError("Unknown policy")
    if diagnostics is None:
        diagnostics = {}
    inc = inputs(job)
    rich = job["schema_version"] == "2.0"
    if policy == "v12" and unsafe(job):
        return rejected(job, diagnostics)
    v12 = rich and policy == "v12"
    claims_policy = rich and policy in ("v10", "v12")
    stops = []
    if claims_policy and not claim_policy.origin_ok(job):
        stops.append("unverified_origin")
    if rich and len(job["evidence"]) > 1:
        origins = {e["origin_id"].casefold() for e in job["evidence"]}
        texts = {" ".join(e["excerpt"].casefold().split()) for e in job["evidence"]}
        if len(origins) != len(job["evidence"]) or len(texts) != len(origins):
            stops.append("unverified_origin")
    if len(inc['reports']) > 3:
        stops.append("source_limit")
    if any(e.get('original_length', 1501 if len(e['excerpt']) >= 1500 else len(e['excerpt'])) != len(e['excerpt'])
           for e in job['evidence']):
        stops.append("possible_truncation")
    if v12 and (issue := event_issue(job)):
        stops.append(issue)
    exclusion = claim_policy.explicit_exclusion if claims_policy else scope_excluded
    if "scope_excluded" not in stops and exclusion(job):
        stops.append("scope_excluded")
    if stops:
        if rich and diagnostics is not None:
            diagnostics.update(blockers=[{"reason": s, "detail": "preflight"} for s in stops],
                               extraction="skipped", context_check="skipped")
        return hold(job, stops[0]), stops[0]
    if claims_policy:
        try:
            accepted, reason = claim_policy.evaluate(job, diagnostics, allow_partial, v12=v12)
        except UnsafeNotice:
            return rejected(job, diagnostics)
        if accepted is None:
            return hold(job, reason), reason
        payload, level = accepted
        proposal = dict(hold(job), severity=LEVEL[level], **payload)
        if v12 and unsafe(proposal):
            return rejected(job, diagnostics)
        if not REPORT2.is_valid(proposal):
            return hold(job, "wire_review"), "wire_review"
        return proposal, reason
    hints = () if job['demo'] else catalog_fields(job['incident']['data_classes']) - {None}
    result = analyze_incident(inc, mode='openai', service_name=job['service']['name'],
                              catalog_fields=hints, inventory=job['schema_version'] == '2.0')
    if 'evidence_issue' in result:
        if diagnostics is not None:
            diagnostics.update(result['evidence_issue'], detail='unsupported_decision')
            if rich:
                diagnostics.update(context_check="skipped", blockers=[
                    {"reason": "citation_review", "detail": "unsupported_decision", **result["evidence_issue"]}])
        return hold(job, 'citation_review'), 'citation_review'
    # No valid finish means the tool protocol failed, not a judgment about evidence.
    if result['activity'][-1:] != ['finish'] or result['risk']['status']=='unavailable':
        raise RuntimeError('Incomplete model tool sequence')
    reviewer = partial(second_read, diagnostics=diagnostics)
    return project(job, result, reviewer=reviewer, diagnostics=diagnostics, allow_partial=allow_partial)
