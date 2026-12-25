from copy import deepcopy
from itertools import product
import unittest
from ai.guidance import GUIDES
from ai.personalization import recommend, PRIORITY, QUESTIONS, CHOICES
from test_m5 import run_case


class Guidance(unittest.TestCase):
    def test_full_contract(self):
        seen = set()
        for i in range(1,40):
            result = run_case(i)
            for values in product(CHOICES, repeat=4):
                out = recommend(result, dict(zip(QUESTIONS, values)))
                actions = out['actions']
                self.assertEqual(out['first_action_id'],actions[0]['id'] if actions else None)
                ranks = [PRIORITY.index(a['priority']) for a in actions]
                self.assertEqual(ranks,sorted(ranks))
                for a in actions:
                    seen.add(a['id'])
                    self.assertTrue(2<=len(a['steps'])<=3)
                    for k in ['title','reason','action','done_when','remaining_risk']:
                        self.assertTrue(a[k].strip())
                    if a['trigger']=='incident':
                        self.assertTrue(a['evidence'])
                    for e in a['evidence']:
                        self.assertIn(e['source_id'],result['assessment']['report_ids'])
                        self.assertGreaterEqual(e['passage'],1)
                        self.assertNotIn('quote',e)
        self.assertEqual(seen,set(GUIDES))

    def test_missing_citation(self):
        r=deepcopy(run_case(1))
        r['risk']['basis'][0]['citations']=[{'quote':'private'}]
        out=recommend(r)
        self.assertTrue(out['review_required'])
        self.assertNotIn("'private'",repr(out))

    def test_reuse(self):
        out=recommend(run_case(1),dict(password_changed='yes',password_reused='yes'))
        self.assertEqual(out['first_action_id'],'other_passwords')
        self.assertNotIn('secure_password',[a['id'] for a in out['actions']])

    def test_no_unsupported_claim(self):
        self.assertIsNone(recommend(run_case(34))['first_action_id'])
        self.assertIsNone(recommend(run_case(4))['first_action_id'])
        out=recommend(run_case(4),dict(suspicious_activity='yes'))
        self.assertEqual(out['first_action_id'],'secure_account')
        self.assertTrue(all(a['trigger']=='user_report' for a in out['actions']))
