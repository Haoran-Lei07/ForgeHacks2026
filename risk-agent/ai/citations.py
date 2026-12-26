"""Source-bound vocabulary for extraction. A match never establishes a verdict."""
from collections import defaultdict
import re

from .grounding import _NAMES, context_only


# Reviewed equivalent names. They are used in addition to the full catalog.
# Especially useful when the field ID is not the phrase a reporter uses.
ALIASES = {
    'customer_ids': ('customer identifier','customer identifiers','customer number',
                     'customer numbers','customer identification numbers'),
    'religion': ('religious belief', 'religious beliefs', 'religious affiliation',
                 'religious affiliations', 'religions'),
    'dates_of_birth': ('date of birth', 'birth date', 'birth dates', 'birthdate', 'birthdates'),
    'email_addresses': ('email', 'emails', 'e-mail', 'e-mails', 'e-mail address',
                        'e-mail addresses'),
    'email_contents': ('email message', 'email messages', 'e-mail messages', 'e-mail contents'),
    'usernames': ('user names', 'user name'),
    'approximate_locations': ('cities of residence', 'city of residence', 'geographic location', 'geographic locations'),
    'postal_addresses': ('mailing address', 'mailing addresses', 'physical address',
                         'physical addresses', 'street address', 'street addresses'),
    'gender': ('genders',),
    'employer_names': ('employer', 'employers'),
    'purchase_details': ('purchases', 'order information'),
    'age': ('ages',),
    'nationality': ('nationalities',),
    'place_of_birth': ('places of birth',),
    'marital_status': ('marital statuses',),
    'sexual_orientation': ('sexual orientations',),
    'previous_passwords': ('historical passwords',),
    'browsing_history': ('browsing histories',),
    'payment_history': ('payment histories',),
    'user_agents': ('browser user agent details',),
    'license_plates': ('licence plates', 'vehicle registration plates'),
    'imei': ('imei numbers',),
    'cryptocurrency_addresses': ('cryptocurrency wallet addresses',),
    'sms_contents': ('sms messages',),
    'shipment_tracking': ('shipment tracking numbers',),
    'phone_numbers': ('telephone number', 'telephone numbers'),
    'passports': ('passport numbers', 'passport number'),
    'drivers_licenses': ("driver's licenses", "driver's license"),
    'social_security_numbers': ('SSN', 'SSNs'),
    'contact_general': ('contact information', 'contact details', 'contact data'),
    'education_general': ('educational information', 'education records'),
    'health_general': ('health information', 'medical information'),
    'financial_general': ('financial information', 'financial data'),
    'passwords': ('password hashes', 'password hash', 'hashed passwords', 'hashed password',
                  'salted password hashes', 'plaintext passwords', 'plain text passwords',
                  'plaintext password', 'plain text password', 'cleartext passwords',
                  'cleartext password', 'password digests', 'password digest',
                  'passwords in plaintext', 'passwords in plain text', 'passwords in cleartext',
                  'passwords in hashed form', 'hashes of passwords', 'passphrase', 'passphrases'),
}

_WORD = re.compile(r"[^\W_]+")
_JOIN = re.compile(r"[\s\-‐‑’']+")


def _key(text):
    # Normalize only case, spacing and word separators, never arbitrary words.
    return ' '.join(re.split(r"[\s_\-‐‑]+", text.strip().casefold().replace('’', "'")))


def short_email(term):
    return _key(term) in {'email', 'emails', 'e mail', 'e mails'}


def _lookup():
    names = {' '.join(words): field for words, field in _NAMES.items()}
    for field, aliases in ALIASES.items():
        for name in aliases:
            names[_key(name)] = field
    return names


_LOOKUP = _lookup()
_WIDTH = max(len(_WORD.findall(name)) for name in _LOOKUP)


# "Internal ID" alone could refer to a ticket, device or transaction.
# Bind only a field in an explicit account inventory, with no intervening noun.
_ACCOUNT_ID = re.compile(
    r"\b(?:user |customer |member )?accounts? (?:"
    r"(?:(?:were|was) )?breached with each containing|"
    r"(?:each )?(?:contained|included)|records? (?:contained|included))"
    r"\s+(?:an? )?(?P<term>internal IDs?)\b(?=\s*(?:[,.;:]|and\b|$))", re.I)
_LOCATION_PAIR = re.compile(
    r"\b(?P<country>countries) (?:and|&) (?P<code>postcodes|postal codes|zip codes)\b", re.I)


def inventory_terms(quote):
    """These contextual phrases are never global aliases or metadata."""
    for match in _ACCOUNT_ID.finditer(quote):
        yield 'account_ids', match['term']
    if re.search(r'\b(?:contained|included|exposed|comprised|leaked)\b', quote, re.I):
        for match in _LOCATION_PAIR.finditer(quote):
            yield 'approximate_locations', match['country']
            yield 'approximate_locations', match['code']


def candidates(quote, *, inventory=False):
    """Return longest, non-overlapping catalog terms with original spelling."""
    if context_only(quote):
        return {}
    words = list(_WORD.finditer(quote))
    result = defaultdict(list)
    i = 0
    while i < len(words):
        stop = i + 1
        while (stop < len(words) and stop - i < _WIDTH and
               _JOIN.fullmatch(quote[words[stop-1].end():words[stop].start()])):
            stop += 1
        for end in range(stop, i, -1):
            term = quote[words[i].start():words[end-1].end()]
            field = _LOOKUP.get(_key(term))
            if field:
                result[field].append(term)
                i = end
                break
        else:
            i += 1
    if inventory:
        for field, term in inventory_terms(quote):
            result[field].append(term)
    return dict(result)


def _literal(phrase, quote):
    # Match only whole words, so an invented fragment cannot match inside a word.
    if not phrase or not any(ch.isalnum() for ch in phrase):
        return None
    pattern = r'(?<!\w)' + r'\s+'.join(re.escape(part) for part in phrase.split()) + r'(?!\w)'
    hits = list(re.finditer(pattern, quote, re.IGNORECASE))
    exact = [m.group() for m in hits if m.group() == phrase]
    if exact:
        return exact[0]
    if len(hits) == 1:
        return hits[0].group()
    return None


def source_term(field, proposed, quote, matches):
    """Get an exact substring from this passage only. Never search other reports."""
    if not isinstance(proposed, str) or not proposed.strip():
        return None
    phrase = proposed.strip()
    if len(phrase) > max(len(quote) * 2, 256):
        return None
    literal = _literal(phrase, quote)
    if field == 'customer_ids':
        # A population word such as "customers" is not an identifier.
        return literal if literal in matches.get(field, ()) else None
    if field == 'passwords':
        # A literal multi-item phrase, a whole sentence or the word "tokens"
        # cannot establish a password claim. Insist on a local, recognized match.
        return literal if literal in matches.get('passwords', ()) else None
    if literal is not None:
        # An exact phrase explicitly naming a different field is still a bad
        # citation. Let the existing general-to-specific logic handle broad IDs.
        named = _LOOKUP.get(_key(literal))
        if named and named != field and field != 'other' and not field.endswith('_general'):
            return None
        return literal
    # An ID or recognized label can refer to a single source occurrence.
    # Never substitute arbitrary paraphrases, ambiguous matches or unknown types.
    local = matches.get(field, [])
    if len(local) == 1 and _LOOKUP.get(_key(phrase)) == field:
        return local[0]
    return None
