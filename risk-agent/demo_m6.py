"""Run with python3 demo_m6.py. No API keys or network access."""
from ai.personalization import recommend
from test_m5 import run_case


def demo():
    examples=[
        (1,'No answers supplied',{}),
        (1,'Changed here, reused elsewhere',dict(password_changed='yes',password_reused='yes',mfa_enabled='yes')),
        (1,'Suspicious activity',dict(suspicious_activity='yes',mfa_enabled='yes')),
        (33,'Partial revocation',{}),
        (32,'Full revocation',{}),
    ]
    for i,title,answers in examples:
        result=run_case(i)
        output=recommend(result,answers)
        print('\n',title,'| case',i,'| M5',result['risk']['current']['individual']['band'])
        print(output['summary'])
        print(output['scope'])
        for item in output['actions']:
            print(' -',item['priority'],item['title'])
            if item['id']==output['first_action_id']:
                print('   ',item['reason'])
                for n,step in enumerate(item['steps'],1):
                    print(f'    {n}. {step}')
                print('    How to check')
                print('   ',item['done_when'])
                print('    What to watch for')
                print('   ',item['remaining_risk'])
                for ref in item['evidence']:
                    print('    Source',ref['source_id'],'passage',ref['passage'],ref['label'])
        if output['questions']:
            print(output['privacy_note'])
            for q in output['questions']:
                print('  ',q['text'])


if __name__=='__main__':
    demo()
