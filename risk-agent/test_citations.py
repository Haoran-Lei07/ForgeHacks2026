"""Offline stress cases for M4.2. Submitted phrases in these tests are synthetic."""
from contextlib import redirect_stdout
import io
import json
import os
import sys
import unittest
from unittest.mock import patch

from ai.citations import candidates, source_term
from cases import evaluate
from check_breach import main
from test_agent import finding, finish, incident, read, response, simulated
from test_grounding import replay
from test_support import validate_rows, wire_playback, submit, ANSWERS


class TestCitations(unittest.TestCase):
    def test_case_14_case_and_spacing(self):
        def rephrase(rows):
            for entry in rows[0]['findings']:
                entry['term'] = '  ' + entry['term'].lower().replace(' ', '  ') + ' '
        case, result = replay(14, rephrase)
        self.assertEqual(evaluate(case,result), [])
        self.assertEqual(result['evidence'][0]['quote'], 'Passwords were not exposed.')
        self.assertEqual(result['assessment']['categories']['authentication']['types']
                         ['session_tokens']['details'], ['Session tokens'])

    def test_case_16_duplicate_after_specificity(self):
        def repeat(rows):
            items = rows[0]['findings']
            items.insert(0,dict(items[0], field='education_general'))
        case, result = replay(16,repeat)
        self.assertEqual(evaluate(case,result), [])
        self.assertEqual(len(result['assessment']['categories']['education']['types']
                             ['academic_transcripts']['evidence']),1)

    def test_case_24_catalog_label_is_not_returned_as_evidence(self):
        def replace(rows):
            for rec in rows[0]['findings']:
                rec['term'] = rec['field']
        case, result = replay(24,replace)
        self.assertEqual(evaluate(case,result), [])
        item = result['assessment']['categories']['sensitive']['types']['religion']
        self.assertEqual(item['details'],['religious beliefs'])
        self.assertNotIn('religion', item['evidence'][0]['quote'])

    def test_other_source_or_other_passage_never_used(self):
        data = incident('A notice. Religious beliefs were exposed.', 'Religious beliefs were exposed.')
        calls = [read(0,'A'),read(1,'B'), finish([finding('religion','religion')],[])]
        detail = []
        result = validate_rows(data,calls[-1],on_rejection=detail.append)
        self.assertEqual(result['assessment']['categories'],{})
        self.assertEqual(detail[0]['passage'],1)
        self.assertEqual(detail[0]['source'],'A notice.')
        self.assertEqual(detail[0]['field'],'religion')
        self.assertNotIn('A notice.',json.dumps(result))

    def test_arbitrary_text_or_wrong_field_is_rejected(self):
        quote = 'Session tokens and backup codes were exposed.'
        for phrase in ('stolen secrets','backup codes','oken','   ',None,42):
            self.assertIsNone(source_term('session_tokens',phrase,quote,candidates(quote)))
        self.assertIsNone(source_term('other','Backup data',quote,candidates(quote)))

    def test_conflicting_sources_kept_separate(self):
        data = incident('Session tokens leaked. Session tokens leaked.', 'Session tokens did not leak.')
        a = finding('session_tokens','session tokens')
        result = validate_rows(data,
                           finish([a,a,dict(a,passage=2)],[dict(a,verdict='ruled_out')]))
        record = result['assessment']['categories']['authentication']['types']['session_tokens']
        self.assertEqual(record['verdict'],'conflicting')
        self.assertEqual(record['source_ids'],['A','B'])
        self.assertEqual(len(record['evidence']),3)

    def test_duplicate_form_disagreement_is_blocked(self):
        a = finding('passwords','Passwords',form='hashes')
        result = validate_rows(incident('Passwords leaked.'),finish([a,dict(a,form='plaintext')]))
        self.assertIn('Inconsistent duplicate forms',result['reason'])

    def test_ambiguous_or_different_form_is_not_repaired(self):
        quote = 'Religious beliefs and religious affiliations were exposed.'
        self.assertIsNone(source_term('religion','religion',quote,candidates(quote)))
        quote = 'Password hashes were exposed.'
        self.assertIsNone(source_term('passwords','plaintext passwords',quote,candidates(quote)))

    @patch.dict(os.environ,{'OPENAI_API_KEY':'test-only'})
    @patch.object(sys,'argv',['check_breach.py','--case','14','16','24'])
    @patch('ai.model.urlopen')
    def test_retry_sends_actual_passage_terms(self,http):
        http.side_effect = [response(action) for i in (14,16,24) for action in wire_playback(i)]
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(),0)
        self.assertEqual(http.call_count,6)
        for i in (1,3,5):
            request = json.loads(http.call_args_list[i].args[0].data)
            passages = json.loads(request['messages'][-1]['content'])['passages']
            for passage in passages:
                for phrase in passage['decisions'].values():
                    self.assertIn(phrase, passage['text'])
        self.assertIn('3/3 passed',out.getvalue())

    @patch.dict(os.environ,{'OPENAI_API_KEY':'test-only'})
    @patch.object(sys,'argv',['check_breach.py','--case','11'])
    @patch('ai.model.urlopen')
    def test_synthetic_failure_detail(self,http):
        http.side_effect=[response(read(0,'A')), response(submit(dict(ANSWERS[10][0],additional_claims=[
            dict(field='email_addresses',term='missing phrase',verdict='exposed',passage=1)])))]
        out=io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(),1)
        text=out.getvalue()
        for fragment in ('"submitted_term": "missing phrase"','"passage": 1','"candidates": ["Email addresses"]'):
            self.assertIn(fragment,text)
        self.assertNotIn('test-only',text)
