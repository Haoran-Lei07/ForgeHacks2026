"""Narrow, deterministic evidence rules for remaining access at the latest update."""
from datetime import date
import re
from .relations import reference

# Only revocable access artifacts. Resets do not retract leaked passwords,
# personal information or previously copied data.
REVOCABLE = {
    'session_tokens','session_cookies','backup_codes','recovery_keys',
    'password_reset_links','oauth_access_tokens','oauth_refresh_tokens',
    'api_keys','personal_access_tokens','cloud_credentials','service_account_secrets',
}
DAY = r'\d{4}-\d\d-\d\d'
PREFIX = re.compile(rf'^(?:on )?({DAY})(?:,|:)?\s+',re.I)
ACTION = re.compile(r'\b(?:revok\w*|invalidat\w*|rotat\w*|deactivat\w*|expir\w*|'
                    r'remain\w*|still|active|usable|valid|unrevoked|reactivat\w*|'
                    r'retract\w*|disput\w*|withdraw\w*|incorrect|false|revers\w*|revocation|failed|misus\w*|used|abuse\w*|unauthorized use|granted access)\b',re.I)


def parse_day(raw):
    try:
        return date.fromisoformat(raw)
    except (TypeError,ValueError):
        return None


def split_day(text):
    match = PREFIX.match(text)
    return (parse_day(match[1]), text[match.end():]) if match else (None,text)


def mitigation_only(quote, matches):
    """Single, fully parsed action. The timeline still sees its original terms.

    Never filter a sentence just because it contains a remediation verb.
    Exposure qualifiers and additional clauses still need a model decision.
    This predicate cannot authorize a reduction in severity.
    """
    if len(matches) != 1:
        return False
    field, phrases = next(iter(matches.items()))
    if field not in REVOCABLE or len(phrases) != 1:
        return False
    _, sentence = split_day(' '.join(quote.split()))
    noun = re.escape(' '.join(phrases[0].split()))
    scope = (r'(?:(?:all|some|most|many|several|few|only some|only a subset|a subset|'
             r'half|none|not all|\d{1,3}%)(?: of)? )?'
             r'(?:(?:the|our|their) )?(?:(?:affected|impacted|remaining) )?')
    verb = r'(?:revoked|invalidated|deactivated|rotated)'
    passive = r'(?:was|were|is|are|has been|have been|will be|will not be)(?: not)?'
    active = r'(?:we|the company|the provider)(?: have| has)?'
    return bool(re.fullmatch(
        rf'(?:{scope}{noun} {passive} {verb}|{active} {verb} {scope}{noun})[.!]?',
        sentence, re.I))


def complete_action(sentence,term):
    field = re.escape(term)
    action = r'(?:revoked|invalidated|deactivated)'
    scope = rf'all (?:the )?(?:affected|exposed|compromised|leaked) {field}'
    return bool(re.fullmatch(rf'(?:{scope} (?:were|have been) {action}|we {action} {scope})[.!]?',
                             sentence,re.I))


def timeline(records, indexed, terms, issues, today=None):
    today = today or date.today()
    history, retired = [], set()
    for field in sorted(REVOCABLE & records.keys()):
        rows = records[field]['evidence']
        exposures = [x for x in rows if x['verdict']=='exposed']
        dates = [split_day(x['quote'])[0] for x in exposures]
        actions, doubts = [], []
        for rid in sorted(indexed):
            for p in indexed[rid]:
                day, sentence = split_day(p.quote)
                names = terms[rid,p.number]
                mentions = names.get(field,[])
                # "Active" at exposure time is compatible with later revocation.
                if day and len(mentions)==1 and re.fullmatch(
                        rf'(?:active|valid) {re.escape(mentions[0])} were (?:exposed|leaked)[.!]?',
                        sentence,re.I):
                    continue
                if not ACTION.search(sentence):
                    continue
                # Unattributed contrary updates must not silently authorize a downgrade.
                if not mentions:
                    if not names or re.search(r'\b(?:these|they|some|those|them)\b', sentence,re.I):
                        doubts.append(reference(rid,p))
                    continue
                citation = reference(rid,p)
                if (len(mentions)==1 and day and day<=today and
                        complete_action(sentence,mentions[0])):
                    actions.append((day,citation))
                else:
                    doubts.append(citation)
        if not actions and not doubts:
            continue
        actions.sort(key=lambda a:a[0])
        valid = (actions and not doubts and exposures and all(dates)
                 and all(e['verdict']=='exposed' for e in rows)
                 and max(dates)<actions[-1][0])
        if valid:
            retired.add(field)
            issues.add('earlier_harm_unresolved:'+field)
        else:
            issues.add('verify_mitigation:'+field)
        history.append(dict(field=field,applied=bool(valid),
                            effective_date=actions[-1][0].isoformat() if valid else None,
                            evidence=[c for _,c in actions]+doubts,
                            reason=('Full revocation after every dated disclosure. Prior use or copied data remains unresolved.'
                                    if valid else 'Incomplete, undated or competing evidence. No automatic reduction.')))
    return retired,history
