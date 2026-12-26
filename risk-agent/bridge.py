"""Agent C, version 1 service-only wire format."""
import json
import re
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from ai.sources import index_text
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
                reports=[dict(id=e['id'], title=job['incident']['title'], text=e['excerpt'])
                         for e in rows])


def hold(job):
    return dict(schema_version='1.0', job_id=job['job_id'], revision=job['incident']['revision'],
                personal_exposure='unknown', status='unclear', severity='unknown',
                confidence='limited', claims=[], actions=[], notification_title='Service notice pending review')


def explicit(fact, sources):
    text = sources.get(fact['source_id'], '')
    quote, term = fact['quote'], fact['term']
    start, end = fact['start'], fact['end']
    if (not term or not 0 <= start < end <= len(text) or text[start:end] != quote
            or term.casefold() not in quote.casefold() or fact['verdict'] != 'exposed'):
        return False
    # Only simple affirmative constructions qualify for automatic delivery.
    noun = re.escape(term)
    subject = r'(?:the breach|the incident|the leak|(?:some )?(?:[A-Z][\w-]* ){0,5}support requests)'
    pattern = (rf'{subject} (?:exposed|leaked|disclosed) {noun}'
               rf'|(?:some |the )?(?:customer |user )?{noun} (?:was|were) (?:exposed|leaked|stolen)')
    if re.search(r'\b(no|not|never|possibly|if|unconfirmed|disputed|false|allegedly|'
                 r'hypothetical|fictional|reportedly|unless|may|might|could|whether)\b',quote,re.I):
        return False
    return bool(re.fullmatch(rf'(?:{pattern})\.?', quote, re.I))


def project(job, result):
    """Return the backend report and a local-only reason code."""
    inc = inputs(job)
    sources = {r['id']:r['text'] for r in inc['reports']}
    assessment, risk = result['assessment'], result['risk']
    def pending(reason):
        return hold(job), reason

    if (result['incident_id'] != inc['incident_id'] or result['domain'] != inc['domain']
            or result['unread_ids'] or result['activity'][-1:] != ['finish']
            or sorted(result['activity'][:-1]) != sorted('read_report '+k for k in sources)):
        return pending('coverage')
    if (assessment['status'] != 'draft' or assessment['review_fields']
            or risk['status'] != 'draft' or risk['review_reasons'] or risk['scenarios']):
        return pending('assessment_review')
    severity = LEVEL.get(risk['current']['individual']['level'])
    if not severity:
        return pending('individual_impact_unknown')
    claims, labels, covered = [], set(), set()
    for category in assessment['categories'].values():
        for field, item in category['types'].items():
            if item['verdict'] != 'exposed' or item['needs_review'] or field.startswith('other'):
                return pending('field_review')
            facts = item['evidence']
            if not facts or not all(explicit(f,sources) for f in facts):
                return pending('citation_review')
            ids = sorted({f['source_id'] for f in facts})
            covered.update((f['source_id'],f['start'],f['end']) for f in facts)
            labels.add(item['label'].casefold())
            claims.append(dict(text='The incident involved exposure of '+item['label'].lower()+'.',
                               evidence_ids=ids))
    passages = {(rid,p.start,p.end) for rid,text in sources.items() for p in index_text(text)}
    if (covered != passages or not claims or
            labels != {s.strip().casefold() for s in job['incident']['data_classes']}):
        return pending('catalog_or_source_review')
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


def assess(job):
    inc = inputs(job)
    if len(inc['reports']) > 3:
        return hold(job), 'source_limit'
    result = analyze_incident(inc, mode='openai', service_name=job['service']['name'])
    # No valid finish means the tool protocol failed, not a judgment about evidence.
    if result['activity'][-1:] != ['finish'] or result['risk']['status']=='unavailable':
        raise RuntimeError('Incomplete model tool sequence')
    return project(job, result)
