"""M5.1 regression checks for explicit records, population nouns and cost gates."""
from contextlib import redirect_stdout
import io
import itertools
import os
import sys
from unittest import TestCase
from unittest.mock import patch

from ai.citations import candidates, source_term
from ai.decisions import bind_report
from ai.protocol import allowed_tools, DECISIONS
from ai.sources import index_text
from cases import evaluate
from cases_m5 import extra, evaluate_risk, LINKED, SEPARATE, UNKNOWN_LINK
from check_breach import main
from test_agent import read, simulated, incident, response
from test_m5 import PAIR, Y, classify, level, linked, playback, risk_of, run_case
from test_support import submit


class ExplicitScope(TestCase):
    def test_strict_contract_on_all_four(self):
        for i in (28,30,31,36):
            case=extra()[i-28]
            reports=case.incident['reports']
            bindings={}
            for j,r in enumerate(reports,1):
                b,shown=bind_report(r['id'],index_text(r['text']),{})
                self.assertFalse(shown[0]['allow_additional'])
                self.assertTrue(b.scoped)
                bindings['report_'+str(j)]=b
            props=allowed_tools([],bindings,True)[0]['function']['parameters']['properties']
            for j,row in enumerate(classify[i-28],1):
                report=props['report_'+str(j)]
                self.assertEqual(set(report['properties']), set(row))
                self.assertFalse(report['additionalProperties'])
                self.assertTrue({'links','additional_claims','customer_ids'}.isdisjoint(report['properties']))
            result=run_case(i)
            self.assertEqual(evaluate(case,result)+evaluate_risk(i,result),[])
            for group in result['risk']['links']:
                for cite in group['citations']:
                    self.assertEqual(cite['method'],'explicit_scope')
                    source=next(r['text'] for r in reports if r['id']==cite['source_id'])
                    self.assertEqual(source[cite['start']:cite['end']],cite['quote'])

    def test_exhaustive_decisions(self):
        # Exactly one full set of per-field decisions agrees with each disclosure.
        for i in (28,30,31,36):
            case=extra()[i-28]
            rows=classify[i-28]
            accepted=0
            for values in itertools.product(DECISIONS,repeat=sum(map(len,rows))):
                decisions=iter(values)
                altered=[{k:next(decisions) for k in row} for row in rows]
                result=simulated(case.incident,*[read(j,r['id']) for j,r in enumerate(
                                     case.incident['reports'])],submit(*altered))
                if result['assessment']['categories']:
                    accepted+=1
                    self.assertEqual(evaluate(case,result)+evaluate_risk(i,result),[])
                else:
                    self.assertEqual(result['risk']['status'],'unavailable')
            self.assertEqual(accepted,1)

    def test_group_nouns_cannot_be_identifiers(self):
        for noun in ('customer','customers','groups of customers','separate groups of customers'):
            self.assertIsNone(source_term('customer_ids',noun,SEPARATE,candidates(SEPARATE)))
        bad=dict(field='customer_ids',passage=1,verdict=Y,term='customers')
        result=risk_of([SEPARATE],[dict(PAIR,additional_claims=[bad])])
        self.assertEqual(result['status'],'unavailable')
        text='Some customers reported that email addresses were exposed.'
        result=risk_of([text],[dict(p1_email_addresses=Y,additional_claims=[bad])])
        self.assertEqual(result['status'],'unavailable')

    def test_positive_customer_identifiers(self):
        for term in ('Customer IDs','Customer numbers','Customer identifiers'):
            text=term+' were exposed.'
            r=simulated(incident(text),read(0,'A'),submit(dict(p1_customer_ids=Y)))
            self.assertEqual(r['assessment']['by_verdict']['exposed'],['customer_ids'])

    def test_per_passage_scope(self):
        text=LINKED+' The incident also exposed employee IDs.'
        row=dict(PAIR,p2_employee_ids=Y,additional_claims=[])
        result=risk_of([text],[row])
        self.assertEqual(result['links'][0]['state'],'linked')
        self.assertEqual(level(result),4)
        row['additional_claims']=[dict(field='customer_ids',passage=1,term='customer',verdict=Y)]
        self.assertEqual(risk_of([text],[row])['status'],'unavailable')

    def test_varied_wording_and_order(self):
        for text in ("Each stolen record contained a user's order history and email address.",
                     "For each affected patient, order history and email addresses were disclosed.",
                     "Email addresses and order history were exposed for the same employee."):
            result=risk_of([text],[PAIR])
            self.assertEqual(result['links'][0]['state'],'linked')
            self.assertEqual(level(result),4)
        reversed_sources=risk_of([SEPARATE,LINKED],[PAIR,PAIR])
        self.assertEqual(reversed_sources['links'][0]['state'],'conflicting')
        self.assertEqual(level(reversed_sources),3)

    def test_never_infer_from_coexistence_or_qualifiers(self):
        for text in (UNKNOWN_LINK,'If '+LINKED,'It is untrue that '+LINKED,
                     'For each affected customer, email addresses and order history may have leaked.',
                     'Email addresses and order history were exposed for the same customers.',
                     'Each exposed record contained a customer’s email address or order history.',
                     'Each exposed record contained a customer’s email address, order history and unknown material.',
                     'For each affected user, email addresses and order history were not exposed.',
                     'For each customer, email addresses and order history were exposed?',
                     'Names, email addresses and order history were exposed for separate groups of customers.'):
            with self.subTest(text=text):
                b,_=bind_report('A',index_text(text),{})
                self.assertEqual(b.scoped,{})

    def test_model_proposals_remain_checked(self):
        text='We confirmed that '+LINKED
        proposed=risk_of([text],[linked(text)])
        self.assertEqual(level(proposed),4)
        self.assertEqual(proposed['links'][0]['citations'][0]['method'],'verified_proposal')
        omitted=risk_of([text],[dict(PAIR,links=[],additional_claims=[])])
        self.assertEqual(level(omitted),3)
        self.assertIn('link_omitted:A:1',omitted['review_reasons'])


class Retest(TestCase):
    @patch.dict(os.environ,{'OPENAI_API_KEY':'test'})
    @patch.object(sys,'argv',['check_breach.py','--retest'])
    def test_two_checkpoints(self):
        order=[33,28,29,30,31,32,34,35,36,37,38,39]+list(range(1,28))
        for fail,limit in ((33,3),(29,30),(None,91)):
            calls=[]
            for i in order:
                segment=list(playback(i))
                if i==fail:
                    segment[-1]=submit({})
                calls.extend(segment)
            with patch('ai.model.urlopen',side_effect=[response(c) for c in calls]) as http:
                output=io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(main(),int(bool(fail)),output.getvalue())
                self.assertEqual(http.call_count,limit)
                if not fail:
                    self.assertIn('39/39 passed',output.getvalue())
