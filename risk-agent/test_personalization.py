"""M6 preview tests on local fixtures. No model calls after M5."""
from copy import deepcopy
from itertools import product
import json
import unittest
from unittest.mock import patch
from ai.personalization import CHOICES, QUESTIONS, Context, plan, recommend
from test_m5 import run_case
from test_agent import simulated, incident, read
from test_support import submit


def ids(output):
    return [a['id'] for a in output['actions']]


class Personalization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases={i:run_case(i) for i in range(1,40)}

    def test_all_answer_combinations(self):
        count=0
        with patch('ai.model.choose_action',side_effect=AssertionError('network')):
            for result in self.cases.values():
                frozen=deepcopy(result)
                for values in product(CHOICES,repeat=4):
                    answers=dict(zip(QUESTIONS,values))
                    r=recommend(result,answers)
                    self.assertEqual(len(ids(r)),len(set(ids(r))))
                    if answers['suspicious_activity']=='yes':
                        self.assertEqual(ids(r)[0],'secure_account')
                    if answers['password_reused']=='no':
                        self.assertNotIn('other_passwords',ids(r))
                    if answers['mfa_enabled']=='yes':
                        self.assertNotIn('enable_mfa',ids(r))
                    for action in r['actions']:
                        if action['trigger']=='incident':
                            self.assertTrue(action['basis_indices'])
                            self.assertTrue(set(action['basis_indices'])<=
                                            set(result['risk']['original']['basis_indices']))
                    count+=1
                self.assertEqual(result,frozen)
        self.assertEqual(count,3159)

    def test_user_changed_password_elsewhere_unresolved(self):
        r=recommend(self.cases[1],dict(password_changed='yes',password_reused='yes',mfa_enabled='yes'))
        self.assertIn('other_passwords',ids(r))
        self.assertNotIn('secure_password',ids(r))
        self.assertNotIn('enable_mfa',ids(r))

    def test_denied_or_disputed_no_personal_claim(self):
        for i in (2,3,4,14,35):
            r=recommend(self.cases[i],dict(password_reused='yes'))
            self.assertNotIn('secure_password',ids(r))
            self.assertNotIn('other_passwords',ids(r))

    def test_full_and_partial_revocation(self):
        self.assertNotIn('end_sessions',ids(recommend(self.cases[32])))
        self.assertIn('end_sessions',ids(recommend(self.cases[33])))
        self.assertIn('review_history',ids(recommend(self.cases[38])))

    def test_organization_only(self):
        self.assertFalse(recommend(self.cases[34])['actions'])
        self.assertFalse(recommend(self.cases[34])['questions'])

    def test_optional_and_skipped(self):
        self.assertEqual(recommend(self.cases[1]),recommend(self.cases[1],dict.fromkeys(QUESTIONS,'unknown')))
        self.assertEqual(len(recommend(self.cases[1])['questions']),4)
        self.assertIn('other_passwords',ids(recommend(self.cases[1])))

    def test_caller_boundary(self):
        for invalid in ({'password':'private'},{'account_history':[]},{'mfa_enabled':True},
                        {'suspicious_activity':'private'},['private'],{'mfa_enabled':None}):
            with self.assertRaises(ValueError) as e:
                recommend(self.cases[1],invalid)
            self.assertNotIn('private',str(e.exception))
        self.assertEqual(plan(self.cases[1],Context(password_changed='yes')),
                         recommend(self.cases[1],dict(password_changed='yes')))

    def test_blocked_extraction(self):
        result=simulated(incident('x','y'),read(0,'A'),submit({}))
        self.assertFalse(recommend(result)['actions'])
        r=recommend(result,{'suspicious_activity':'yes'})
        self.assertTrue(all(a['trigger']=='user_report' for a in r['actions']))
        self.assertTrue(r['review_required'])

    def test_no_raw_quotes_or_account_ids(self):
        result=deepcopy(self.cases[1])
        result['incident_id']='DO_NOT_ECHO'
        result['risk']['basis'][0]['citations']=[dict(quote='DO_NOT_ECHO')]
        self.assertNotIn('DO_NOT_ECHO',json.dumps(recommend(result)))
