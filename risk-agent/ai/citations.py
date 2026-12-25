"""Source-bound vocabulary for extraction. A match never establishes a verdict."""
from collections import defaultdict
import re

from .grounding import _NAMES, context_only


# Reviewed equivalent names. They are used in addition to the full catalog.
# Especially useful when the field ID is not the phrase a reporter uses.
_ALIASES = {
    'customer_ids': ('customer identifier','customer identifiers','customer number',
                     'customer numbers','customer identification numbers'),
    'religion': ('religious belief', 'religious beliefs', 'religious affiliation',
                 'religious affiliations'),
    'dates_of_birth': ('date of birth', 'birth date', 'birth dates', 'birthdate', 'birthdates'),
    'postal_addresses': ('mailing address', 'mailing addresses'),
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


def _lookup():
    names = {' '.join(words): field for words, field in _NAMES.items()}
    for field, aliases in _ALIASES.items():
        for name in aliases:
            names[_key(name)] = field
    return names


_LOOKUP = _lookup()
_WIDTH = max(len(_WORD.findall(name)) for name in _LOOKUP)


def candidates(quote):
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
