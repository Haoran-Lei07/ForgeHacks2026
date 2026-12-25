"""Conservative, local evidence checks. These rules never create a verdict."""
from collections import defaultdict
import re

from .catalog import OWNER, label


# Only match a whole standalone statement. Additional clauses such as "because
# some logins leaked" must go through normal evidence processing.
_PROGRESS = re.compile(
    r"(?:(?:the |our )?(?:scope|extent|impact)(?: of (?:the |this |our )?"
    r"(?:incident|event|breach|attack|intrusion))? (?:is |remains )"
    r"(?:still )?(?:under (?:investigation|review)|unknown|unclear|undetermined)"
    r"|(?:an? |the |our |this )?(?:investigation|review|inquiry) "
    r"(?:(?:is |remains )(?:still )?(?:ongoing|open|underway|in progress)|continues)"
    r"|we (?:are (?:still )?investigating|continue to investigate)(?: (?:this|the) incident)?)"
)
_ADVICE = re.compile(
    r"(?:as a precaution,? )?(?:(?:we )?(?:recommend|advise|suggest|encourage|urge) "
    r"(?:(?:all )?(?:users|customers|members|employees|you) (?:to )?)?"
    r"|(?:users|customers|members|employees|you) (?:should|must) |please )?"
    r"(?:chang(?:e|ing)|reset(?:ting)?|rotat(?:e|ing)|updat(?:e|ing)|replac(?:e|ing)|revok(?:e|ing)) "
    r"(?:(?:all|their|your|the|account|existing|current|any) )*"
    r"(?:passwords?|pins?|credentials?|api keys?|access tokens?|recovery codes?)"
    r"(?: (?:regularly|immediately|now|as a precaution|out of caution))?"
)


def context_only(quote):
    text = ' '.join(quote.casefold().split()).rstrip('.!?')
    return bool(_PROGRESS.fullmatch(text) or _ADVICE.fullmatch(text))


def _words(value):
    return tuple(re.findall(r'[^\W_]+', value.casefold()))


def _specific_names():
    names = defaultdict(set)
    for field in OWNER:
        if field == 'other' or field.endswith('_general'):
            continue
        for source in (field, label(field)):
            words = _words(source)
            names[words].add(field)
            last = words[-1]
            if last.endswith('ies'):
                names[words[:-1] + (last[:-3] + 'y',)].add(field)
            elif last.endswith('sses'):
                names[words[:-1] + (last[:-2],)].add(field)
            elif last.endswith('s') and not last.endswith(('ss', 'is', 'us', 'ics')):
                names[words[:-1] + (last[:-1],)].add(field)
    return {words: next(iter(entries)) for words, entries in names.items()
            if len(entries) == 1}


_NAMES = _specific_names()
_MAX_WORDS = max(map(len, _NAMES))


def specific_field(field, term):
    """Refine only unambiguous, explicit type names from the submitted phrase.

    Do not borrow a type from a different clause of the quoted passage. Never
    split a broad claim into a collection of inferred subtypes.
    """
    if not field.endswith('_general') and field != 'other':
        return field
    words = _words(term)
    # Allow modifiers such as "customer" with an exact catalog name. A
    # standalone general group name must remain broad.
    if len(words) > _MAX_WORDS + 3:
        return field
    while words and words[0] in ('the','their','our','some','all','customer','customers','user','users'):
        if words in _NAMES:
            break
        words = words[1:]
    match = _NAMES.get(words)
    if match and (field == 'other' or OWNER[match] == OWNER[field]):
        # Password outcomes have a separate form requirement that cannot be
        # inferred from a generic claim.
        if match != 'passwords':
            return match
    return field


def catalog_hints(indexed):
    """Supply likely IDs for multiword labels, without assuming any exposure."""
    matches = set()
    for passages in indexed.values():
        for passage in passages:
            if context_only(passage.quote):
                continue
            words = _words(passage.quote)
            for i in range(len(words)):
                for width in range(min(_MAX_WORDS, len(words)-i), 1, -1):
                    name = _NAMES.get(words[i:i+width])
                    if name:
                        matches.add(name)
                        break
    return sorted(matches)
