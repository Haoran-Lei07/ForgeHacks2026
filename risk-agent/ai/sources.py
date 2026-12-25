"""Restrict analysis to the supplied public excerpts and index evidence locally."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Passage:
    number: int
    start: int
    end: int
    quote: str


# Source offsets use Python Unicode character indices and an exclusive end.
# These are citation units. They need not be grammatically complete sentences.
_BREAK = re.compile(r'''[.!?。！？]+[”’"')\]]*(?=\s|$)|\r?\n+''')


def index_text(text):
    result = []
    left = 0
    for boundary in list(_BREAK.finditer(text)) + [None]:
        right = boundary.end() if boundary else len(text)
        piece = text[left:right]
        if piece.strip():
            start = left + len(piece) - len(piece.lstrip())
            end = left + len(piece.rstrip())
            result.append(Passage(len(result) + 1, start, end, text[start:end]))
        left = right
    return result


def require_text(record, key):
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'Expected nonempty {key}')
    return value


def read_input(incident):
    if not isinstance(incident, dict):
        raise ValueError('Expected an incident object')
    require_text(incident, 'incident_id')
    require_text(incident, 'domain')
    if not isinstance(incident.get('reports'), list):
        raise ValueError('Expected reports array')
    reports = {}
    for item in incident['reports']:
        if not isinstance(item, dict):
            raise ValueError('Expected report object')
        key = require_text(item, 'id')
        if key in reports:
            raise ValueError('Duplicate source IDs')
        if len(key) > 128 or not key.isprintable():
            raise ValueError('Use short printable report IDs')
        # Only these three fields can cross the model boundary.
        reports[key] = dict(id=key, title=require_text(item, 'title'),
                            text=require_text(item, 'text'))
    return reports
