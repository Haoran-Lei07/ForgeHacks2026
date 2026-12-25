"""M5. Pure incident-level scoring. No lookups, storage, user profiles or UI."""
from itertools import product
import json
from pathlib import Path
from .relations import resolve,reference
from .timeline import timeline
from .decisions import password_form

POLICY=json.loads(Path(__file__).with_name('policy.json').read_text(encoding='utf-8'))
FIELDS=POLICY['fields']
PERSON=POLICY['individual_dimensions']
DIMS=POLICY['dimensions']
HOLD=set(POLICY['requires_content_review'])
VERSION=POLICY['version']


def candidates():
    for rule in POLICY['rules']:
        slots=[[k for k in slot['allow'] if slot['property'] in FIELDS[k]['properties']]
               for slot in rule['distinct_slots']]
        for fields in product(*slots):
            if len(set(fields))==len(fields):
                yield rule,tuple(sorted(fields))


MATCHES=tuple(candidates())
PASSWORD,ACCESS=POLICY['overrides']
GATES={(rule['extra_required_fact'],keys) for rule,keys in MATCHES if rule['extra_required_fact']}
GATES.update((ACCESS['extra_required_fact'],(k,)) for k in ACCESS['fields'])


def verified_reviews(reviewed,indexed,terms):
    """A separate trusted caller argument. Never accept attestations from the LLM or the incident."""
    facts={}
    for entry in reviewed:
        if not isinstance(entry,dict) or set(entry)!={'fact','fields','source_id','passage','quote'}:
            raise ValueError('Malformed reviewed fact')
        keys=entry['fields']
        if not isinstance(keys,list) or not all(isinstance(k,str) for k in keys):
            raise ValueError('Invalid review fields')
        gate=(entry['fact'],tuple(sorted(keys)))
        rid,n=entry['source_id'],entry['passage']
        if (not isinstance(entry['fact'],str) or gate not in GATES or
            not isinstance(rid,str) or rid not in indexed or type(n) is not int or
            not 1<=n<=len(indexed[rid]) or indexed[rid][n-1].quote!=entry['quote']
            or not set(keys)<=terms[rid,n].keys()):
            raise ValueError('Reviewed fact must cite its exact source passage and fields')
        facts[gate]=reference(rid,indexed[rid][n-1])
    return facts


def band(value):
    return POLICY['levels'][value-1].title() if value else None


def snapshot(basis,retired=()):
    scores={d:None for d in DIMS}
    active=[]
    for i,row in enumerate(basis):
        if set(row['fields']).intersection(retired):
            continue
        active.append(i)
        for dim,n in row['scores'].items():
            scores[dim]=max(scores[dim] or 0,n)
    def audience(dims):
        value=max((scores[d] or 0 for d in dims),default=0) or None
        return dict(level=value,band=band(value),dimensions={d:scores[d] for d in dims},
                    reason=None if value else 'insufficient_evidence')
    return dict(individual=audience(PERSON), organization=audience(['organization']),
                basis_indices=active)


def base(field,item,review,assumed=False):
    rows=[e for e in item['evidence'] if e['verdict']=='exposed']
    if assumed and not rows:
        rows=[e for e in item['evidence'] if e['verdict']=='unclear']
    scores=FIELDS[field]['base'].copy()
    reason=item['label']+' — policy baseline'
    cites=[dict(source_id=e['source_id'],passage=e['passage'],term=e['term']) for e in rows]
    forms = {password_form(e['term']) if assumed and e['verdict']=='unclear' else e['form']
             for e in rows}
    if field=='passwords' and forms.intersection(PASSWORD['affirmative_form']):
        scores['account']=PASSWORD['floor']
        reason='Plaintext exposure assumed for this scenario.' if assumed else 'Plaintext exposure is explicitly reported.'
    elif field=='passwords':
        reason=('Password hashes were reported. Plaintext exposure is not established.'
                if 'hashes' in forms
                else 'Password storage form is unspecified.')
    gate=(ACCESS['extra_required_fact'],(field,))
    if field in ACCESS['fields'] and gate in review and not assumed:
        scores['account']=ACCESS['floor']
        reason='A reviewed source confirms direct account access.'
        cites.append(review[gate])
    return dict(fields=[field],scores=scores,reason=reason,citations=cites)


def assess(assessment,indexed,terms,proof,issues,reviewed=(),uncertain_passwords=()):
    review=verified_reviews(reviewed,indexed,terms)
    records={k:item for g in assessment['categories'].values() for k,item in g['types'].items()}
    issues.update('m4_review:'+k for k in assessment['review_fields'])
    if not records:
        issues.add('no_data_claims')
    supported={}
    hypotheses=[]
    for k,item in sorted(records.items()):
        verdict=item['verdict']
        if verdict=='ruled_out':
            continue
        if k not in FIELDS or k in HOLD:
            issues.add('needs_specific_context:'+k)
            continue
        if verdict=='exposed' and not item['needs_review']:
            supported[k]=item
        elif verdict in ('unclear','conflicting'):
            eligible=[e for e in item['evidence'] if e['verdict']=='exposed' or
                      (e['verdict']=='unclear' and (k!='passwords' or
                       (e['source_id'],e['passage'],e['term']) in uncertain_passwords))]
            if eligible:
                hypotheses.append(('exposure',base(k,dict(item,evidence=eligible),review,True)))
    retired,updates=timeline(supported,indexed,terms,issues)
    basis=[base(k,item,review) for k,item in supported.items()]
    links={}
    pending=[]
    for rule,keys in MATCHES:
        if not all(k in supported for k in keys):
            continue
        if keys not in links:
            links[keys]=resolve(keys,proof)
        link=links[keys]
        gate=rule['extra_required_fact']
        if link['state']=='separate':
            continue
        if link['state']=='conflicting':
            issues.add('conflicting_link:'+','.join(keys))
        if gate and (gate,keys) not in review:
            pending.append(dict(rule=rule['id'],fields=list(keys),requires=gate))
            continue
        cites=link['citations'].copy()
        if gate:
            cites.append(review[gate,keys])
        row=dict(fields=list(keys),rule=rule['id'],scores={rule['dimension']:rule['floor']},
                 reason=rule['reason'],citations=cites)
        if link['state']=='linked':
            basis.append(row)
        else:
            hypotheses.append(('linkage',row))
    original=snapshot(basis)
    current=snapshot(basis,retired)
    scenarios=[]
    for kind,row in hypotheses:
        # Recompute only this assumption. No automatic stacking of uncertainties.
        alt=snapshot(basis+[row],retired)
        changes={d:n for audience in ('individual','organization')
                 for d,n in alt[audience]['dimensions'].items()
                 if n!=current[audience]['dimensions'][d]}
        if not changes and kind=='linkage':
            continue
        if kind=='linkage':
            issues.add('unconfirmed_link:'+','.join(row['fields']))
        scenarios.append(dict(assumption=kind,contributor=row,changed_dimensions=changes,
                              individual_level=alt['individual']['level'],
                              organization_level=alt['organization']['level']))
    if retired and not current['individual']['level'] and original['individual']['level']:
        current['individual']['reason']='earlier_harm_unresolved'
    if retired and not current['organization']['level'] and original['organization']['level']:
        current['organization']['reason']='earlier_harm_unresolved'
    return dict(policy_version=VERSION,status='needs_review' if issues else 'draft',
                primary='current',current=current,original=original,basis=basis,
                links=list(links.values()),updates=updates,scenarios=scenarios,
                conditional_rules=pending,review_reasons=sorted(issues))
