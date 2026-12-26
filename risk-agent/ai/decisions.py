"""Bind decisions to the text Python actually read, before requesting verdicts."""
from dataclasses import dataclass
import re

from .citations import candidates, short_email
from .findings import EvidenceMismatch, InvalidSubmission
from .grounding import context_only
from .relations import explicit
from .timeline import mitigation_only
from .protocol import ADDITIONAL_FIELDS, DECISIONS, VERDICTS


@dataclass(frozen=True)
class Target:
    passage: int
    field: str
    term: str
    check: str = ''


@dataclass
class Report:
    source_id: str
    targets: dict
    open_passages: tuple
    scoped: dict
    inventory: bool = False


# This guard only rejects contradictions with simple, complete declarative
# sentences. It cannot turn missing model evidence into a positive decision.
_DECLARATION = re.compile(
    r'(?P<items>.+?)\s+(?:was|were|has been|have been)\s+(?P<negative>not\s+)?'
    r'(?:exposed|leaked|disclosed|stolen|compromised|accessed without permission)'
    r'[.!]?', re.IGNORECASE
)
_PREFIX = re.compile(r'^(?:(?:the|our|some|only|customer|user|client)\s+)+', re.IGNORECASE)


def direct_statement(quote, matches):
    """Only apply to a list made up entirely of named terms and simple modifiers."""
    declaration = _DECLARATION.fullmatch(quote)
    if not declaration or not matches:
        return ''
    names = [term.casefold() for values in matches.values() for term in values]
    if any(short_email(term) for term in names):
        # The bare term may describe a message, not an address.
        return ''
    if declaration['items'].casefold() in names and len(names) == 1:
        # A single catalog phrase can itself contain "and".
        return 'ruled_out' if declaration['negative'] else 'exposed'
    items = re.split(r'\s*,\s*(?:and\s+)?|\s+and\s+', declaration['items'], flags=re.I)
    if len(items) != len(names):
        return ''
    for item in items:
        term = item.casefold()
        if term not in names:
            term = _PREFIX.sub('', term)
        if term not in names:
            return ''
        names.remove(term)
    return 'ruled_out' if declaration['negative'] else 'exposed'


def bind_report(source_id, passages, terms, service_name=None, *, inventory=False):
    """Schema keys use only generated indices and trusted catalog IDs."""
    targets = {}
    shown, open_passages, scoped = [], [], {}
    for p in passages:
        # Exclude only an exact service name in the subject. Preserve the
        # original passage, offsets and any occurrence in the object.
        search = p.quote
        if service_name and service_name.strip():
            prefix = re.match(r'(?:some )?' + re.escape(service_name.strip()) +
                              r' (?=support requests (?:exposed|leaked|disclosed) )',
                              p.quote, re.I)
            if prefix:
                search = p.quote[prefix.end():]
        matches = candidates(search, inventory=inventory)
        terms[source_id, p.number] = matches
        # Keep both the source and term index for timeline verification.
        # A standalone remediation update has no exposure decisions to make.
        if mitigation_only(p.quote, matches):
            shown.append(dict(number=p.number, text=p.quote, decisions={},
                              allow_additional=False, use='mitigation_only'))
            continue
        polarity = direct_statement(p.quote, matches)
        # Recognize only a complete, unqualified statement with every list
        # member grounded. A group noun is scope, never another data type.
        marked = [Target(p.number, field, term) for field, phrases in matches.items()
                  for term in phrases]
        if len(matches) >= 2 and len(marked) == len(matches):
            state = explicit(p.quote, marked)
            if state:
                scoped[p.number] = state
                polarity = 'exposed'
        if not polarity and not context_only(p.quote):
            open_passages.append(p.number)
        slots = {}
        for field, phrases in matches.items():
            for occurrence, phrase in enumerate(phrases, 1):
                suffix = f'_{occurrence}' if len(phrases) > 1 else ''
                name = f'p{p.number}_{field}{suffix}'
                targets[name] = Target(p.number, field, phrase, polarity)
                slots[name] = phrase
        shown.append(dict(number=p.number, text=p.quote, decisions=slots,
                          allow_additional=p.number in open_passages))
    return Report(source_id, targets, tuple(open_passages), scoped, inventory), shown


def password_form(phrase):
    words = phrase.casefold()
    if 'hash' in words or 'digest' in words:
        return 'hashes'
    if 'plain' in words or 'cleartext' in words:
        return 'plaintext'
    return 'unspecified'


def _password_claims(records, *, preserve_forms=False):
    """Reduce occurrences within ONE passage, keeping opposing broad claims."""
    output = []
    exposed = [row for row in records if row['verdict'] == 'exposed']
    if preserve_forms:
        # V2 can cite each distinct form and the original passage separately.
        output.extend(exposed)
    elif exposed:
        forms = {r['form'] for r in exposed} - {'unspecified'}
        form = 'both' if len(forms) == 2 else next(iter(forms), 'unspecified')
        primary = next((r for r in exposed if r['form'] == form), exposed[0])
        output.append(dict(primary, form=form))
    denied = [row for row in records if row['verdict'] == 'ruled_out']
    broad = next((r for r in denied if password_form(r['term']) == 'unspecified'), None)
    if broad:
        output.append(broad)
    elif denied:
        # A denial about one form cannot exclude another form. When the same
        # form is both affirmed and denied we keep both claims for review.
        overlap = next((r for r in denied
                        if any(password_form(r['term']) == q['form'] for q in exposed)), None)
        if overlap:
            output.append(overlap)
        elif not exposed:
            output.append(dict(denied[0], verdict='unclear'))
    output.extend(r for r in records if r['verdict'] == 'unclear')
    return output


def _decode_report(report, answers):
    keys = set(report.targets)
    if report.open_passages:
        keys.add('additional_claims')
    if not keys:
        if answers != {'review': 'no_claim'}:
            raise InvalidSubmission('No supported data claim in this source')
        return dict(id=report.source_id, findings=[])
    if not isinstance(answers, dict) or set(answers) != keys:
        raise InvalidSubmission(f'Incomplete or unrecognized decisions for {report.source_id}',
                                dict(report=report.source_id, required=sorted(keys),
                                     received=sorted(answers) if isinstance(answers, dict) else []))
    findings = []
    passwords = {}
    for name, target in report.targets.items():
        value = answers[name]
        if value not in DECISIONS:
            raise InvalidSubmission(f'Invalid decision for {name}')
        if target.check and value != target.check:
            raise EvidenceMismatch(
                f'Decision contradicts explicit wording in report {report.source_id}, '
                f'passage {target.passage}, {target.field}',
                dict(report=report.source_id, passage=target.passage,
                     field=target.field, submitted=value, wording=target.check))
        if value == 'no_claim':
            continue
        record = dict(field=target.field, passage=target.passage, term=target.term,
                      verdict=value, form='none')
        if target.field == 'passwords':
            if value == 'exposed':
                record['form'] = password_form(target.term)
            passwords.setdefault(target.passage, []).append(record)
        else:
            findings.append(record)
    for records in passwords.values():
        findings.extend(_password_claims(records, preserve_forms=report.inventory))
    extras = answers.get('additional_claims', [])
    if not isinstance(extras, list):
        raise InvalidSubmission('Expected additional claims array')
    for extra in extras:
        if (not isinstance(extra, dict) or set(extra) != {'passage', 'term', 'field', 'verdict'}
                or extra['field'] not in ADDITIONAL_FIELDS or extra['verdict'] not in VERDICTS):
            raise InvalidSubmission('Invalid additional claim or unbound password decision')
        if type(extra['passage']) is not int or extra['passage'] not in report.open_passages:
            raise InvalidSubmission('Additional claim cited a closed or unknown passage')
        # No extra may reassign an existing mention, even on a passage
        # that also contains an uncatalogued kind of data.
        phrase = extra['term']
        if isinstance(phrase, str):
            bound = [(name, t) for name, t in report.targets.items()
                     if t.passage == extra['passage'] and
                     t.term.casefold() == phrase.strip().casefold()]
            if bound and not any(t.field == extra['field'] and answers[name] != 'no_claim'
                                 for name,t in bound):
                raise EvidenceMismatch('Additional claim would relabel a marked term',
                                       dict(report=report.source_id, passage=extra['passage'],
                                            field=extra['field']))
        # The standard validator checks the evidence against this exact source
        # and passage. Extra claims cannot provide a password field or form.
        findings.append(dict(extra, form='none'))
    return dict(id=report.source_id, findings=findings)


def expand_decisions(bindings, submission):
    """Convert the narrow tool response to the existing M4 evidence contract."""
    if not isinstance(submission, dict) or set(submission) != set(bindings):
        raise InvalidSubmission('Missing or extra report decisions')
    return dict(reports=[_decode_report(report, submission[name])
                         for name, report in bindings.items()])
