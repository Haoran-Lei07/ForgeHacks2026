"""Resolve explicit same-record claims. Never infer linkage from co-occurrence."""
import re
from collections import defaultdict

def eligible(report):
    return any(len({t.field for t in report.targets.values() if t.passage == n}) >= 2
               for n in report.open_passages)


def reference(rid, passage):
    return dict(source_id=rid, passage=passage.number, quote=passage.quote,
                start=passage.start, end=passage.end)


def explicit(quote, targets):
    """A complete list, direct exposure and explicit population scope."""
    terms = sorted(t.term.casefold() for t in targets)
    if len(terms) < 2 or len(set(terms)) != len(terms):
        return None
    text = ' '.join(quote.casefold().split()).rstrip('.!')
    singular = r'(?:customer|user|employee|person|individual|patient|client)'
    plural = r'(?:customers|users|employees|people|individuals|patients|clients)'
    action = r'(?:were|was) (?:exposed|leaked|disclosed|stolen)'
    patterns = [
        ('linked', rf'each (?:exposed|leaked|stolen) record contained (?:one |a |the same ){singular}[’\x27]s (.+)'),
        ('linked', rf'for each (?:affected )?{singular}, (.+) {action}'),
        ('linked', rf'(.+) {action} for each (?:affected )?{singular}'),
        ('linked', rf'(.+) {action} for the same (?:affected )?{singular}'),
        ('separate', rf'(.+) {action} for (?:separate|disjoint|non-overlapping) groups of {plural}'),
        ('separate', rf'(.+) {action} in (?:separate|disjoint|non-overlapping) {singular} groups'),
    ]
    for state, pattern in patterns:
        matched = re.fullmatch(pattern, text)
        if not matched:
            continue
        parts = re.split(r'\s*,\s*(?:and\s+)?|\s+and\s+', matched[1])
        # More than two types in separate groups need explicit assignments.
        if sorted(parts) == terms and (state == 'linked' or len(terms) == 2):
            return state
    return None


def reviewed_wording(quote, targets):
    """Validate a proposed link inside a narrowly recognized reporting clause."""
    body = re.sub(r'^(?:the (?:notice|company) confirmed that |we confirmed that )',
                  '', quote, count=1, flags=re.I)
    return explicit(body, targets)


def extract(bindings, answers, indexed, issues):
    """Detach optional link proposals before strict, independent M4 validation."""
    proof = defaultdict(list)
    for key, report in bindings.items():
        row = answers.get(key)
        if not isinstance(row, dict):
            continue
        rid = report.source_id
        for n, state in report.scoped.items():
            members = {key: t for key, t in report.targets.items() if t.passage == n}
            if not all(row.get(key) == 'exposed' for key in members):
                # The exposure validator will block missing or contrary decisions.
                continue
            fields = frozenset(t.field for t in members.values())
            p = indexed[rid][n-1]
            proof[fields].append(dict(reference(rid, p), relationship=state,
                                      members=sorted(members), method='explicit_scope'))
        if not eligible(report):
            continue
        links = row.pop('links',None)
        if not isinstance(links,list) or len(links)>100:
            issues.add('invalid_or_missing_links:'+rid)
            continue
        for link in links:
            if not isinstance(link,dict) or set(link)!={'members','relationship','passage','support'}:
                issues.add('invalid_link:'+rid)
                continue
            names,n = link['members'],link['passage']
            if (type(n) is not int or n not in report.open_passages or
                not isinstance(names,list) or not 2<=len(names)<=len(report.targets) or
                not all(isinstance(s,str) and s in report.targets and
                        report.targets[s].passage==n and row.get(s)=='exposed' for s in names)):
                issues.add('invalid_link:'+rid)
                continue
            p = indexed[rid][n-1]
            targets = [report.targets[s] for s in names]
            fields = frozenset(t.field for t in targets)
            state = reviewed_wording(p.quote,targets)
            # An exact quotation can support individual fields without
            # proving a relationship. This never supplies a positive link.
            if (report.inventory and len(fields) == len(names) and link['support'] == p.quote and not state
                    and link['relationship'] == 'linked' and not re.search(
                        r'\b(?:separate|different|disjoint|unrelated|never|not)\b', p.quote, re.I)):
                issues.add(f'unproven_proposal:{rid}:{n}')
                continue
            if (len(fields)!=len(names) or link['support']!=p.quote or
                not state or state!=link['relationship']):
                issues.add(f'unverified_link:{rid}:{n}')
                continue
            citation = dict(reference(rid,p), relationship=state, members=sorted(names), method='verified_proposal')
            if citation not in proof[fields]:
                proof[fields].append(citation)
    # A model omission must never hide an explicit disjoint clause or
    # silently settle a dispute. Do not invent a positive link on omission.
    for report in bindings.values():
        rid = report.source_id
        for n in report.open_passages:
            p = indexed[rid][n-1]
            targets = [t for t in report.targets.values() if t.passage==n]
            fields = frozenset(t.field for t in targets)
            if len(fields)<2:
                continue
            state = reviewed_wording(p.quote,targets)
            if state and not any(c['source_id']==rid and c['passage']==n
                                 for c in proof.get(fields,())):
                issues.add(f'link_omitted:{rid}:{n}')
                # An explicit separation vetoes a hypothetical too.
                if state=='separate':
                    proof[fields].append(dict(reference(rid,p),relationship=state,members=[]))
    return proof


def resolve(fields, proof):
    # A single joint assertion can cover a subset. Never join separate pairs.
    required = frozenset(fields)
    citations = [c for group,rows in proof.items() if required<=group for c in rows]
    votes = {c['relationship'] for c in citations}
    # Even one disjoint pair rules out a larger joint record.
    for group,rows in proof.items():
        if len(group & required)>=2:
            for c in rows:
                if c['relationship']=='separate' and c not in citations:
                    citations.append(c)
                    votes.add('separate')
    state = 'conflicting' if len(votes)>1 else next(iter(votes),'unknown')
    return dict(fields=sorted(fields),state=state,
                citations=sorted(citations,key=lambda c:(c['source_id'],c['passage'])))
