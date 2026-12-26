import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
import service
from bridge import ROOT, inputs, assess, REPORT, project
from ai.model import tool_call
from ai.agent import analyze_incident


class Bridge(unittest.TestCase):
    def setUp(self):
        self.job = json.loads((ROOT/'job.json').read_text())
        self.key = self.job['job_id']
        self.rid = self.job['evidence'][0]['id']
        self.calls = [tool_call(0,'read_report',{'id':self.rid}),tool_call(1,'finish',
                      dict(report_1=dict(p1_email_addresses='exposed',
                                         additional_claims=[])))]
        with patch('ai.model.choose_action',side_effect=self.calls):
            self.result = analyze_incident(inputs(self.job), service_name=self.job['service']['name'])

    def test_evidence_modes_and_failure(self):
        from ai.model import ProviderError
        public = copy.deepcopy(self.job)
        public["demo"]=False
        public["evidence"][0].update(source="hibp",url="https://haveibeenpwned.com/Breach/Test")
        self.assertTrue(service.allowed(public,True))
        self.assertFalse(service.allowed(public,False))
        self.assertFalse(service.allowed(self.job,True))
        self.assertEqual(service.error_code(ProviderError(401)),"configuration_error")
        self.assertEqual(service.error_code(ProviderError(429)),"provider_busy")
        with tempfile.TemporaryDirectory() as tmp, patch.object(service,'DB',Path(tmp)/'test.sqlite'), \
                patch.object(service,"work",return_value=None), patch.dict("os.environ",OPENAI_API_KEY="unused"), TestClient(service.app) as client:
            headers = {'Authorization':service.AUTH,'Idempotency-Key':self.key}
            url='/internal/v1/analysis-jobs'
            self.assertEqual(client.post(url,json=self.job,headers=headers).status_code,202)
            with patch("service.assess",side_effect=ProviderError(401)),patch("service.httpx.Client.post",side_effect=httpx.ConnectError("offline")):
                service.process()
            self.assertEqual(client.post(url,json=self.job,headers=headers).json(),
                             {"job_id":self.key,"error_code":"configuration_error"})

    def test_budget_survives_restarts(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp, patch.object(service,"DB",Path(tmp)/"budget.sqlite"), patch.dict("os.environ",RISK_DAILY_JOBS="1"):
            service.initialize()
            with service.closing(sqlite3.connect(service.DB)) as db, db:
                self.assertTrue(service.reserve(db))
            service.initialize()
            with service.closing(sqlite3.connect(service.DB)) as db, db:
                self.assertFalse(service.reserve(db))

    def test_invalid_model_output_is_a_technical_failure(self):
        with patch("ai.model.choose_action",return_value=None):
            with self.assertRaises(RuntimeError):
                assess(self.job)

    def test_verify(self):
        r,why = project(self.job,self.result)
        REPORT.validate(r)
        self.assertEqual(why,'supported')
        self.assertEqual((r['status'],r['severity'],r['personal_exposure']),('verified','medium','unknown'))
        self.assertEqual(r['claims'][0]['evidence_ids'],[self.rid])
        self.assertTrue(r['actions'])

    def test_holds(self):
        for key in ['conflict','risk','coverage','citation','catalog','uncertain']:
            with self.subTest(key=key):
                j,r = copy.deepcopy((self.job,self.result))
                if key=='conflict': r['assessment']['review_fields']=['passwords']
                if key=='risk': r['risk']['review_reasons']=['unconfirmed_link']
                if key=='coverage': r['unread_ids']=[self.rid]
                if key=='citation': j['evidence'][0]['excerpt']='Different text'
                if key=='catalog': j['incident']['data_classes'].append('Passwords')
                if key=='uncertain': r['risk']['status']='needs_review'
                report,_ = project(j,r)
                REPORT.validate(report)
                self.assertEqual(report['status'],'unclear')
                self.assertFalse(report['actions'])

    def test_http(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(service,'DB',Path(tmp)/'test.sqlite'), \
                patch.object(service,"work",return_value=None), patch.dict("os.environ",OPENAI_API_KEY="unused"), TestClient(service.app) as client:
            headers = {'Authorization':service.AUTH,'Idempotency-Key':self.key}
            def send(h=headers):
                return client.post('/internal/v1/analysis-jobs',json=self.job,headers=h)
            self.assertEqual(send({}).status_code,401)
            self.assertEqual(send().status_code,202)
            self.assertEqual(send().status_code,202)
            with patch('ai.model.choose_action',side_effect=self.calls) as model, \
                    patch('service.httpx.Client.post',side_effect=httpx.ConnectError('offline')) as post:
                self.assertTrue(service.process())
                self.assertFalse(service.process())
                self.assertEqual(model.call_count,2)
            self.assertEqual(send().json(),post.call_args.kwargs['json'])
            self.assertEqual(send().json()['status'],'verified')
            self.job['incident']['revision']+=1
            self.assertEqual(send().status_code,409)
            self.job['private_answers']={}
            self.assertEqual(send().status_code,422)

    def test_service_subject(self):
        from ai.decisions import bind_report
        from ai.sources import index_text
        def slots(text):
            return set(bind_report('A',index_text(text),{},'Notes Example')[0].targets)
        self.assertEqual(slots(self.job['evidence'][0]['excerpt']),{'p1_email_addresses'})
        self.assertIn('p1_notes',slots('Some Notes Example support requests exposed notes.'))
        self.assertIn('p1_notes',slots('Notes were exposed.'))
        self.assertIn('p1_notes_2',slots('Some Notes Example support requests did not expose notes.'))

    def test_missing_links(self):
        self.job['service']['name']='Different service'
        calls = [self.calls[0],tool_call(1,'finish',dict(report_1=dict(
            p1_notes='no_claim',p1_email_addresses='exposed',additional_claims=[])))]
        with patch('ai.model.choose_action',side_effect=calls):
            report,why = assess(self.job)
        self.assertEqual((report['status'],why),('unclear','assessment_review'))

    def test_omitted_contradiction(self):
        self.job['evidence'][0]['excerpt'] += ' Email addresses were not exposed.'
        self.assertEqual(project(self.job,self.result)[0]['status'],'unclear')

    def test_more_than_three(self):
        import uuid
        for _ in range(3):
            fresh = str(uuid.uuid4())
            self.job['evidence'].append(dict(self.job['evidence'][0],id=fresh))
            self.job['match']['evidence_ids'].append(fresh)
        with patch('ai.model.choose_action') as model:
            self.assertEqual(assess(self.job)[1],'source_limit')
            model.assert_not_called()
