"""Agent C, version 1 service-only wire format."""
import json
import re
from functools import partial
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from ai.notice_review import catalog_fields, catalog_gaps, check_notice, second_read
from ai.catalog import OWNER, label
from ai.protocol import VERDICTS
from ai.agent import analyze_incident
from ai.personalization import recommend

ROOT = Path(__file__).parent / 'v1'


def schema(name):
    return Draft202012Validator(json.loads((ROOT / (name+'.schema.json')).read_text()),
                                format_checker=FormatChecker())


JOB, REPORT = schema('job'), schema('report')
LEVEL = {1:'low', 2:'low', 3:'medium', 4:'high', 5:'critical'}


def inputs(job):
    JOB.validate(job)
    rows = job['evidence']
    ids = {e['id'] for e in rows}
    if (len(ids) != len(rows) or ids != set(job['match']['evidence_ids'])
            or any(not e['excerpt'].strip() for e in rows)
            or not job['incident']['title'].strip() or not job['service']['domain'].strip()):
        raise ValueError('Incomplete or inconsistent evidence')
    return dict(incident_id=job['incident']['id'], domain=job['service']['domain'],
                revision=job['incident']['revision'],
                reports=[dict(id=e['id'], title=job['incident']['title'], text=e['excerpt'])
                         for e in rows])


def hold(job):
    return dict(schema_version='1.0', job_id=job['job_id'], revision=job['incident']['revision'],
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


def project(job, result, *, reviewer=None, diagnostics=None):
    """Return the backend report and a local-only reason code."""
    inc = inputs(job)
    sources = {r['id']:r['text'] for r in inc['reports']}
    assessment, risk = result['assessment'], result['risk']
    records = {k: item for group in assessment['categories'].values()
               for k, item in group['types'].items()}

    def pending(reason):
        if diagnostics is not None:
            diagnostics.update(review_details(job, records, risk))
        return hold(job), reason

    if (result['incident_id'] != inc['incident_id'] or result['domain'] != inc['domain']
            or result.get('revision') != inc['revision']
            or result['unread_ids'] or result['activity'][-1:] != ['finish']
            or sorted(result['activity'][:-1]) != sorted('read_report '+k for k in sources)):
        return pending('coverage')
    if any(v.get('reason') == 'ambiguous_repeat' for v in records.values()):
        return pending('ambiguous_repeat')
    if (assessment['status'] != 'draft' or assessment['review_fields']
            or risk['status'] != 'draft' or risk['review_reasons'] or risk['scenarios']):
        return pending('assessment_review')
    severity = LEVEL.get(risk['current']['individual']['level'])
    if not severity:
        return pending('individual_impact_unknown')
    claims, fields = [], {}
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
    for field, facts in fields.items():
        ids = sorted({f['source_id'] for f in facts})
        claims.append(dict(text='The incident involved exposure of '+label(field).lower()+'.',
                           evidence_ids=ids))
    guide = recommend(result)
    if guide['review_required']:
        return pending('guidance_review')
    proposal = dict(hold(job), status='verified', severity=severity, claims=claims,
                    actions=[a['action'] for a in guide['actions']],
                    notification_title=('Demo · ' if job['demo'] else '')+'Service security notice')
    lines = proposal['actions'] + [c['text'] for c in claims]
    if (not REPORT.is_valid(proposal) or any(re.search(
            r'https?://|www\.|[<>]|your.{0,35}(breached|exposed|leaked|compromised|stolen)|'
            r'you (have been|were|are) (affected|hacked|breached)',line,re.I) for line in lines)):
        return pending('wire_review')
    return proposal, 'supported'


def assess(job, *, diagnostics=None):
    inc = inputs(job)
    if len(inc['reports']) > 3:
        return hold(job), 'source_limit'
    if any(len(e['excerpt']) >= 1500 for e in job['evidence']):
        return hold(job), 'possible_truncation'
    hints = () if job['demo'] else catalog_fields(job['incident']['data_classes']) - {None}
    result = analyze_incident(inc, mode='openai', service_name=job['service']['name'],
                              catalog_fields=hints)
    if 'evidence_issue' in result:
        if diagnostics is not None:
            diagnostics.update(result['evidence_issue'], detail='unsupported_decision')
        return hold(job), 'citation_review'
    # No valid finish means the tool protocol failed, not a judgment about evidence.
    if result['activity'][-1:] != ['finish'] or result['risk']['status']=='unavailable':
        raise RuntimeError('Incomplete model tool sequence')
    reviewer = partial(second_read, diagnostics=diagnostics)
    return project(job, result, reviewer=reviewer, diagnostics=diagnostics)
