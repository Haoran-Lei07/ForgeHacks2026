"""Validate a complete submission before publishing any of its findings."""
from collections import defaultdict
from .grounding import context_only, specific_field
from .citations import source_term, candidates
from .catalog import GROUPS, OWNER, label
from .protocol import VERDICTS, FORMS
from .timeline import mitigation_only


class InvalidSubmission(ValueError):
    """Model output that does not satisfy the evidence contract."""

    def __init__(self, message, diagnostic=None):
        super().__init__(message)
        self.diagnostic = diagnostic


class EvidenceMismatch(InvalidSubmission):
    """A well-formed decision cannot be justified by its cited wording."""


def validate_submission(payload, indexed, terms=None):
    if not isinstance(payload, dict) or set(payload) != {'reports'}:
        raise InvalidSubmission('Expected a report list')
    rows = payload['reports']
    if not isinstance(rows, list) or len(rows) != len(indexed) or not indexed:
        raise InvalidSubmission('Missing or extra report assessments')
    pending = set(indexed)
    unique = {}
    facts = defaultdict(list)
    for report in rows:
        if not isinstance(report, dict) or set(report) != {'id', 'findings'}:
            raise InvalidSubmission('Invalid report shape')
        key = report['id']
        if not isinstance(key, str) or key not in pending:
            raise InvalidSubmission('Duplicate or unapproved source')
        pending.remove(key)
        if not isinstance(report['findings'], list):
            raise InvalidSubmission('Missing findings list')
        for raw in report['findings']:
            if not isinstance(raw, dict) or set(raw) != {'field','verdict','passage','term','form'}:
                raise InvalidSubmission('Invalid finding shape')
            field, verdict, form = raw['field'], raw['verdict'], raw['form']
            if not isinstance(field, str) or field not in OWNER or verdict not in VERDICTS:
                raise InvalidSubmission('Unknown type or verdict')
            allowed = FORMS if field == 'passwords' and verdict == 'exposed' else ('none',)
            if form not in allowed:
                raise InvalidSubmission(f'Invalid exposure form in report {key} for {field} ({verdict})')
            n = raw['passage']
            if type(n) is not int or not 1 <= n <= len(indexed[key]):
                raise InvalidSubmission('Passage outside source')
            p = indexed[key][n-1]
            matches = terms[(key,n)] if terms is not None else candidates(p.quote)
            if mitigation_only(p.quote, matches):
                raise InvalidSubmission('A mitigation-only passage cannot supply an exposure verdict')
            if context_only(p.quote):
                # These passages have no decision keys. If repeated through the
                # extra channel, verify an actual phrase before ignoring them.
                text = raw['term']
                if isinstance(text, str) and text.strip() and text in p.quote:
                    continue
            if not isinstance(raw['term'], str) or not raw['term'].strip():
                raise InvalidSubmission('Invalid evidence phrase')
            term = source_term(field, raw['term'], p.quote, matches)
            if term is None:
                raise EvidenceMismatch(
                    f'Evidence phrase missing from cited passage (report {key}, passage {n}, {field})',
                    {'report': key, 'passage': n, 'field': field,
                     'submitted_term': raw['term'],
                     'source': p.quote, 'candidates': matches.get(field, [])})
            field = specific_field(field, term)
            # Unmapped phrases remain separate, pending human classification.
            name = 'other:' + ' '.join(term.casefold().split()) if field == 'other' else field
            # A population prefix on a single marked term does not constitute
            # another mention. Keep any genuinely different wording for review.
            local = matches.get(field, ())
            if len(local) == 1 and term != local[0] and term.endswith(' ' + local[0]):
                prefix = term[:-len(local[0])].strip().casefold()
                if prefix in ('user', 'customer', 'member', 'their') and p.quote.count(local[0]) == 1:
                    term = local[0]
            # Collapse only identical references. Different source phrases
            # are evidence, even for one field and verdict in one passage.
            identity = (key, n, name, verdict, term)
            if identity in unique:
                if form != unique[identity]:
                    raise InvalidSubmission(
                        f'Inconsistent duplicate forms (report {key}, passage {n}, {field})')
                continue
            unique[identity] = form
            facts[name].append(dict(source_id=key, passage=n, start=p.start, end=p.end,
                                    quote=p.quote, term=term, verdict=verdict, form=form))
    if pending:
        raise InvalidSubmission('Missing report assessments')
    return facts


def decide(items):
    votes = {e['verdict'] for e in items} - {'unclear'}
    if len(votes) > 1:
        return 'conflicting'
    return next(iter(votes), 'unclear')


def build_field(name, items):
    items = sorted(items, key=lambda e: (e['source_id'], e['passage'], e['verdict']))
    unknown = name.startswith('other:')
    verdict = decide(items)
    by_passage = defaultdict(list)
    for item in items:
        by_passage[item['source_id'], item['passage']].append(item)
    ambiguous = False
    for rows in by_passage.values():
        if len(rows) < 2:
            continue
        # Two different exact aliases can both support the same claim. Never
        # accept an arbitrary literal as corroboration for a recognized term.
        local = candidates(rows[0]['quote'], inventory=True).get(name, ())
        if (len({e['verdict'] for e in rows}) > 1
                or any(e['term'] not in local for e in rows)):
            ambiguous = True
            break
    record = dict(label=items[0]['term'] if unknown else label(name),
                verdict=verdict, needs_review=unknown or verdict in ('unclear', 'conflicting'),
                source_ids=sorted({e['source_id'] for e in items}),
                details=list(dict.fromkeys(e['term'] for e in items)),
                forms=sorted({e['form'] for e in items} - {'none'}),
                evidence=items)
    if ambiguous:
        record.update(needs_review=True, reason='ambiguous_repeat')
    return record


def summarize_group(key, group):
    fields = group['types']
    if not fields:
        return
    broad = fields.get(key + '_general')
    if broad and broad['verdict'] in ('ruled_out', 'conflicting'):
        # A broad denial can contradict a specific disclosure in the same group.
        for name, item in fields.items():
            if item is not broad and item['verdict'] == 'exposed':
                for entry in (broad, item):
                    entry.update(verdict='conflicting', needs_review=True,
                                 reason='Broad denial and specific disclosure')
    values = {v['verdict'] for v in fields.values()}
    group['source_ids'] = sorted({s for f in fields.values() for s in f['source_ids']})
    group['needs_review'] = any(v['needs_review'] for v in fields.values())
    if 'conflicting' in values:
        group['verdict'] = 'conflicting'
    elif 'exposed' in values:
        group['verdict'] = 'exposed'
    elif 'unclear' in values:
        group['verdict'] = 'unclear'
    elif broad:
        group['verdict'] = 'ruled_out'
    else:
        # All specific denials remain visible without extending to unmentioned data.
        group['verdict'] = 'limited_denial'


def password_view(result, ids, password):
    """Retain the V2 top-level status, reason, evidence and exposure semantics."""
    items = password['evidence'] if password else []
    ambiguous = False
    for key in ids:
        rows = [e for e in items if e['source_id'] == key]
        local = decide(rows)
        ambiguous |= local == 'conflicting'
        decisive = [e for e in rows if e['verdict'] == local and local != 'unclear']
        forms = {e['form'] for e in decisive} - {'unspecified', 'none'}
        form = 'none'
        if local == 'exposed':
            form = 'both' if len(forms) > 1 else next(iter(forms), 'unspecified')
        result['evidence'].append(dict(id=key, form=form,
            verdict='unclear' if local == 'conflicting' else local,
            quote=' '.join(e['quote'] for e in decisive)))
    verdict = password['verdict'] if password else 'unclear'
    if ambiguous or verdict == 'conflicting':
        result['reason'] = 'Conflicting reports'
    elif verdict == 'unclear':
        result['reason'] = 'No explicit statement'
    else:
        result.update(status='draft', password_exposure=verdict)


def reconcile(result, indexed, payload, terms=None):
    facts = validate_submission(payload, indexed, terms)
    groups = {key: dict(label=title, verdict='not_mentioned', source_ids=[],
                        needs_review=False, types={})
              for key, (title, _) in GROUPS.items()}
    for name in sorted(facts):
        key = OWNER.get(name, 'unmapped')
        groups[key]['types'][name] = build_field(name, facts[name])
    states = {v: [] for v in (*VERDICTS, 'conflicting')}
    review = []
    for key, group in groups.items():
        summarize_group(key, group)
        for field, record in group['types'].items():
            states[record['verdict']].append(field)
            if record['needs_review']:
                review.append(field)
    status = 'needs_review' if review or not facts else 'draft'
    result['assessment'] = dict(status=status, categories=groups, by_verdict=states,
                                review_fields=review, report_ids=sorted(indexed))
    if status == 'needs_review':
        result['assessment']['reason'] = ('Review flagged data types' if review else
                                          'No data exposure statements')
    password_view(result, sorted(indexed), groups['credentials']['types'].get('passwords'))
    return result
