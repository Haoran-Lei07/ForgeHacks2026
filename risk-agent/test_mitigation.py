"""Exposure and remediation are independent, including across report order."""
import unittest
from ai.citations import candidates
from ai.decisions import bind_report
from ai.protocol import allowed_tools
from ai.sources import index_text
from ai.timeline import mitigation_only, REVOCABLE
from ai.catalog import label
from cases_m5 import extra, evaluate_risk, PARTIAL, EXPOSURE, REVOKED
from cases import evaluate
from test_agent import read, simulated, incident
from test_support import submit
from test_m5 import run_case, level, MIXED, ACTION, SOURCE


class MitigationTests(unittest.TestCase):
    def test_partial_in_tool_schema(self):
        terms={}
        binding,shown=bind_report('A',index_text(PARTIAL),terms)
        self.assertEqual(terms['A',1],{'session_tokens':['session tokens']})
        self.assertFalse(shown[0]['allow_additional'])
        self.assertEqual(shown[0]['text'],PARTIAL)
        schema=allowed_tools([],{'report_1':binding},True)[0]['function']['parameters']
        report=schema['properties']['report_1']
        self.assertFalse(report['additionalProperties'])
        self.assertEqual(report['required'],['review'])
        self.assertEqual(report['properties']['review']['enum'],['no_claim'])

    def test_replay_33_in_both_read_orders(self):
        case=extra()[5]
        for order in ('AB','BA'):
            r=simulated(case.incident,read(0,order[0]),read(1,order[1]),submit(ACTION,MIXED))
            self.assertEqual(evaluate(case,r)+evaluate_risk(33,r),[])
            self.assertEqual(r['assessment']['status'],'draft')
            self.assertEqual(r['assessment']['by_verdict']['conflicting'],[])
            risk=r['risk']
            self.assertEqual([level(risk,v) for v in ('original','current')],[4,4])
            self.assertEqual(risk['review_reasons'],['verify_mitigation:session_tokens'])
            self.assertFalse(risk['updates'][0]['applied'])
            self.assertEqual(risk['updates'][0]['evidence'][0]['quote'],PARTIAL)
            self.assertEqual(risk['scenarios'],[])

    def test_stale_or_fabricated_tool_answer_fails_closed(self):
        for verdict in ('exposed','ruled_out','unclear'):
            row={'p1_session_tokens':verdict,'additional_claims':[]}
            r=simulated(extra()[5].incident,read(0,'A'),read(1,'B'),submit(row,MIXED))
            self.assertEqual(r['risk']['status'],'unavailable')
            self.assertFalse(r['assessment']['categories'])

    def test_all_revocable_types(self):
        for field in REVOCABLE:
            for template in ('Some affected {} were revoked.', 'We invalidated half of the {}.',
                             'All {} will be rotated.', 'The remaining {} have been deactivated.'):
                text=template.format(label(field))
                with self.subTest(field=field,text=text):
                    self.assertTrue(mitigation_only(text,candidates(text)))

    def test_partial_coverage_variants_do_not_lower(self):
        for text in ('On 2025-01-02, 25% of the affected session tokens were revoked.',
                     'Some session tokens were invalidated.',
                     'On 2025-01-02, we revoked several affected session tokens.',
                     'On 2025-01-02, not all affected session tokens were revoked.',
                     'On 2025-01-02, all affected session tokens will be revoked.'):
            with self.subTest(text=text):
                r=simulated(incident(EXPOSURE,text),read(0,'A'),read(1,'B'),submit(SOURCE,ACTION))
                self.assertEqual(level(r['risk']),4)
                self.assertFalse(r['risk']['updates'][0]['applied'])

    def test_actual_denials_remain_visible(self):
        text='Session tokens were not exposed.'
        r=simulated(incident(EXPOSURE,text),read(0,'A'),read(1,'B'),
                    submit(SOURCE,dict(p1_session_tokens='ruled_out')))
        self.assertEqual(r['assessment']['by_verdict']['conflicting'],['session_tokens'])

    def test_mixed_clause_is_not_filtered(self):
        for text,verdict in [('Session tokens were exposed and subsequently revoked.','exposed'),
                             ('Session tokens were not exposed but were revoked.','ruled_out'),
                             ('Session tokens were possibly stolen before being revoked.','unclear')]:
            self.assertFalse(mitigation_only(text,candidates(text)))
            row=dict(p1_session_tokens=verdict,additional_claims=[])
            r=simulated(incident(text),read(0,'A'),submit(row))
            self.assertEqual(r['assessment']['by_verdict'][verdict],['session_tokens'])

    def test_keep_adjacent_exposure_and_block_extra_claim(self):
        text=PARTIAL+' '+EXPOSURE
        row=dict(p2_session_tokens='exposed',additional_claims=[])
        ok=simulated(incident(text),read(0,'A'),submit(row))
        self.assertEqual(level(ok['risk']),4)
        self.assertEqual(ok['risk']['updates'][0]['evidence'][0]['passage'],1)
        self.assertEqual(ok['risk']['basis'][0]['citations'][0]['passage'],2)
        row['additional_claims']=[dict(field='session_tokens',verdict='ruled_out',
                                      passage=1,term='session tokens')]
        bad=simulated(incident(text),read(0,'A'),submit(row))
        self.assertEqual(bad['risk']['status'],'unavailable')

    def test_revocation_alone_is_not_a_disclosure(self):
        for text in (REVOKED,PARTIAL):
            r=simulated(incident(text),read(0,'A'),submit(ACTION))
            self.assertIsNone(level(r['risk']))
            self.assertTrue(all(not v for v in r['assessment']['by_verdict'].values()))

    def test_related_live_cases(self):
        for n,applied in ((32,True),(33,False),(37,False),(38,True)):
            r=run_case(n)
            self.assertEqual(evaluate_risk(n,r),[])
            self.assertEqual(r['risk']['updates'][0]['applied'],applied)
