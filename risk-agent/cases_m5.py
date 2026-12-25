"""Independent synthetic acceptance checks. No expected responses enter the model."""
from cases import Scenario, fact, single, YES, NO, UNKNOWN

LINKED = 'Each exposed record contained one customer’s email address and order history.'
SEPARATE = 'Email addresses and order history were exposed for separate groups of customers.'
UNKNOWN_LINK = 'Email addresses and order history were exposed.'
EXPOSURE = 'On 2025-01-01, session tokens were exposed.'
REVOKED = 'On 2025-01-02, all affected session tokens were revoked.'
PARTIAL = 'On 2025-01-02, some affected session tokens were revoked.'


def example(title,texts,items):
    return Scenario(title,dict(incident_id='m5-synthetic',domain='example.com',
        reports=[dict(id=i,title='Public notice '+i,text=text)
                 for i,text in zip('ABC',texts)]),items)


def pair(title,*texts):
    return example(title,texts,[fact(i,k,YES,k.replace('_',' '))
                   for i,_ in zip('ABC',texts) for k in ('email_addresses','order_history')])


def updates(title,action):
    return example(title,[action,EXPOSURE+' Email addresses were exposed.'],
                   [fact('B','session_tokens',YES,'session tokens'),
                    fact('B','email_addresses',YES,'Email addresses',2)])


def extra():
    return [
        pair('Same record raises targeting',LINKED),
        pair('Co-occurrence alone',UNKNOWN_LINK),
        pair('Separate populations',SEPARATE),
        pair('Competing linkage evidence',LINKED,SEPARATE),
        updates('Full revocation, reports reversed',REVOKED),
        updates('Partial revocation preserves severity',PARTIAL),
        single('Organizational impact only','Source code was exposed.',('source_code',YES,'Source code')),
        example('Disputed plaintext exposure',
                ['Email addresses and plaintext passwords were exposed.','Passwords were not exposed.'],
                [fact('A','email_addresses',YES,'Email addresses'),
                 fact('A','passwords',YES,'plaintext passwords',form='plaintext'),
                 fact('B','passwords',NO,'Passwords')]),
        single('No automatic Critical on identity records',
               'For each affected customer, names, dates of birth and passport numbers were exposed.',
               ('names',YES,'names'),('dates_of_birth',YES,'dates of birth'),('passports',YES,'passport numbers')),
        updates('Earlier revocation cannot cover later exposure',REVOKED.replace('2025','2024')),
        example('Revocation only with unresolved prior harm',[EXPOSURE,REVOKED],
                [fact('A','session_tokens',YES,'session tokens')]),
        single('Uncertain passport claim','Passport numbers may have been exposed.',
               ('passports',UNKNOWN,'Passport numbers'))
    ]


# A fixed baseline for the original 27 cases, in addition to M4's oracle.
ORIGINAL=[5,3,None,None,4,None,None,4,4,4,3,4,4,4,None,4,4,None,4,None,None,4,None,4,3,3,3]

# current individual, original individual, current organization, link states, what-if levels
EXPECTED = {
    28:(4,4,None,{'linked'},[]),
    29:(3,3,None,{'unknown'},[4]),
    30:(3,3,None,{'separate'},[]),
    31:(3,3,None,{'conflicting'},[4]),
    32:(3,4,None,set(),[]),
    33:(4,4,None,set(),[]),
    34:(None,None,4,set(),[]),
    35:(3,3,None,set(),[5]),
    36:(4,4,None,{'linked'},[]),
    37:(4,4,None,set(),[]),
    38:(None,4,None,set(),[]),
    39:(None,None,None,set(),[4]),
}


def evaluate_risk(i,result):
    risk=result.get('risk',{})
    if risk.get('primary')!='current' or not risk.get('current'):
        return ['M5 result unavailable']
    current=risk['current']
    actual=(current['individual']['level'],risk['original']['individual']['level'],
            current['organization']['level'],{s['state'] for s in risk['links']},
            [s['individual_level'] for s in risk['scenarios']])
    errors=[]
    if i<=27:
        targets=(ORIGINAL[i-1],ORIGINAL[i-1],4 if i in (15,27) else None)
        if actual[:3]!=targets:
            errors.append(f'incorrect M5 severity {actual[:3]}, expected {targets}')
    if i in EXPECTED and actual!=EXPECTED[i]:
        errors.append(f'expected {EXPECTED[i]}, received {actual}')
    if i in (32,38) and not any(u['applied'] for u in risk['updates']):
        errors.append('missing completed mitigation')
    if i in (31,32,33,35,37,38,39) and risk['status']!='needs_review':
        errors.append('missing review status')
    if i==36 and not any(r['rule']=='I3' for r in risk['conditional_rules']):
        errors.append('missing Critical evidence gate')
    if any('invalid_link' in x or 'unverified_link' in x or 'link_omitted' in x
           or 'invalid_or_missing_links' in x for x in risk['review_reasons']):
        errors.append('check relationship evidence')
    return errors
