"""Offline. Simulated answers test the protocol, not the quality of GPT decisions."""
import io
import json
import unittest
from unittest.mock import patch

from ai.agent import analyze_incident
from ai.catalog import OWNER, GROUPS, label
from ai.model import tool_call
from ai.playback import DEMO
from ai.sources import index_text
from cases import scenarios, evaluate
from test_support import ANSWERS, submit, validate_rows


def incident(*texts):
    return dict(incident_id="internal-only", domain="do-not-send.example", reports=[
        dict(id=key, title='Notice', text=text) for key, text in zip('ABCD', texts)])


def finding(field='email_addresses', term='email addresses', verdict='exposed', passage=1, form='none'):
    return dict(field=field, term=term, verdict=verdict, passage=passage, form=form)


def read(i, key):
    return tool_call(i, 'read_report', dict(id=key))


def finish(*rows):
    return tool_call(5,'finish', dict(reports=[
        dict(id=k, findings=v) for k,v in zip('ABC', rows)]))


def simulated(data, *calls):
    with patch('ai.model.choose_action', side_effect=calls):
        return analyze_incident(data, 'openai')


class Workflow(unittest.TestCase):
    def test_full_suite_simulated(self):
        for number, case in enumerate(scenarios()):
            with self.subTest(case=case.title):
                rows = [r['id'] for r in case.incident['reports']]
                remaining = sorted(rows)

                def reply(mode, history, tools, step):
                    self.assertEqual(mode, 'openai')
                    self.assertEqual(len(tools), 1)
                    fn = tools[0]['function']
                    self.assertTrue(fn['strict'])
                    if remaining:
                        self.assertEqual(fn['name'], 'read_report')
                        self.assertEqual(fn['parameters']['properties']['id']['enum'], remaining)
                        return read(step, remaining.pop())
                    self.assertEqual(fn['name'], 'finish')
                    self.assertEqual(len(history), 2+2*len(rows))
                    return submit(*ANSWERS[number])
                with patch('ai.model.choose_action', side_effect=reply) as model:
                    result = analyze_incident(case.incident, 'openai')
                self.assertEqual(model.call_count, len(rows)+1)
                self.assertEqual(evaluate(case,result), [])

    def test_demo(self):
        data = analyze_incident(DEMO, 'demo')
        self.assertEqual(data['password_exposure'], 'ruled_out')
        self.assertEqual(data['assessment']['by_verdict']['exposed'], ['email_addresses'])
        with self.assertRaises(ValueError):
            analyze_incident(incident('A different file'), 'demo')

    def test_untrusted_input(self):
        with patch('ai.model.choose_action') as model:
            for data in (incident(), incident('a','b','c','d')):
                self.assertEqual(analyze_incident(data)['assessment']['status'], 'needs_review')
            dup = incident('a','b')
            dup['reports'][1]['id'] = 'A'
            for data in (dup, incident(' '), incident(123), {}, None):
                with self.assertRaises(ValueError):
                    analyze_incident(data)
            model.assert_not_called()

    def test_early_finish(self):
        result = simulated(DEMO,read(0,'B'),finish([]))
        self.assertEqual(result['reason'],'Incomplete coverage')
        self.assertEqual(result['unread_ids'],['A'])
        self.assertEqual(result['assessment']['categories'],{})

    def test_unapproved_or_duplicate(self):
        for calls in ([read(0,'Z')], [read(0,'A'),read(1,'A')], [read(0,'A'),read(0,'B')],
                      [tool_call(0,'fetch_url',{'id':'B'})], [None], [dict()], [read(0,[])],
                      [tool_call(0,'read_report',dict(id='B',url='https://example.com'))]):
            with self.subTest(calls=calls):
                self.assertEqual(simulated(DEMO,*calls)['status'],'needs_review')

    def test_invalid_json(self):
        for bad in ('{','null','{"id":"A","id":"B"}'):
            call = read(0,'A')
            call['function']['arguments'] = bad
            self.assertEqual(simulated(DEMO,call)['status'],'needs_review')

    def test_atomic_rejection(self):
        for bad in (finding(passage=True),finding(passage=-1),finding(passage=0),
                    finding(passage=2),finding(term='unrelated'),finding(term=' '),
                    finding(field='unknown'),finding(form='hashes'),finding(verdict='no'),
                    finding(field='passwords'), dict(finding(),quote='Invented'),{},None):
            with self.subTest(bad=bad):
                result = validate_rows(incident('email addresses','email addresses'), finish([finding()],[bad]))
                self.assertEqual(result['assessment']['categories'],{})
                self.assertEqual(result['evidence'],[])

    def test_identical_observation_is_counted_once(self):
        data = incident('email addresses','no details')
        once = validate_rows(data, finish([finding()],[]))
        twice = validate_rows(data, finish([finding(),finding()],[]))
        self.assertEqual(once,twice)
        self.assertEqual(twice['assessment']['by_verdict']['exposed'],['email_addresses'])

    def test_missing_duplicate_and_wrong_source(self):
        for call in (finish([]),
                     finish([],[finding()]), tool_call(4, 'finish', dict(reports=[
                         dict(id='A',findings=[]),dict(id='A',findings=[])]))):
            self.assertEqual(validate_rows(incident('email addresses','no details'), call)['assessment']['categories'],{})

    def test_exact_offsets(self):
        text = '  📩 First.\r\n \t“Quoted text!”  3.14 is a number.\n中文'
        items = index_text(text)
        self.assertEqual([p.quote for p in items], ['📩 First.', '“Quoted text!”','3.14 is a number.','中文'])
        for p in items:
            self.assertEqual(text[p.start:p.end],p.quote)

    def test_conflict_isolation(self):
        data = incident('email addresses and phones leaked.', 'No phones leaked.')
        result = validate_rows(data, finish(
            [finding(),finding('phone_numbers','phones')],
            [finding('phone_numbers','phones','ruled_out')]))
        a = result['assessment']
        self.assertEqual(a['review_fields'],['phone_numbers'])
        self.assertEqual(a['by_verdict']['exposed'],['email_addresses'])
        self.assertEqual(a['categories']['contact']['verdict'],'conflicting')
        self.assertEqual(a['categories']['financial']['verdict'],'not_mentioned')

    def test_broad_denial(self):
        result = validate_rows(incident('No contact data exposed.','email addresses leaked.'), finish([finding('contact_general','contact data','ruled_out')],[finding()]))
        self.assertEqual(set(result['assessment']['by_verdict']['conflicting']),
                         {'email_addresses','contact_general'})

    def test_unmapped_terms_do_not_overwrite(self):
        result = validate_rows(incident('Sky flux leaked. Light units were safe.'),
                           finish([finding('other','Sky flux'),finding('other','Light units','ruled_out',2)]))
        self.assertEqual(len(result['assessment']['review_fields']),2)
        self.assertEqual(result['assessment']['by_verdict']['conflicting'],[])

    def test_password_compatibility(self):
        data = incident('Email addresses leaked.')
        result = validate_rows(data, finish([finding(term='Email addresses')]))
        self.assertNotIn('password_exposure',result)
        self.assertEqual(result['status'],'needs_review')
        self.assertEqual(result['assessment']['status'],'draft')
        self.assertEqual(result['evidence'][0]['quote'],'')

    def test_every_catalog_entry_round_trips(self):
        for field, key in OWNER.items():
            with self.subTest(field=field):
                term = label(field)
                sample = incident(term+' were exposed.')
                form = 'unspecified' if field == 'passwords' else 'none'
                result = validate_rows(sample, finish([finding(field,term,form=form)]))
                self.assertEqual(set(result['assessment']['categories']),set(GROUPS))
                self.assertEqual(result['assessment']['categories'][key]['verdict'],'exposed')


def response(*calls, model='gpt-5.4-mini-2026-03-17', reason='tool_calls'):
    payload = dict(model=model,choices=[dict(finish_reason=reason,message=dict(tool_calls=calls))])
    return io.BytesIO(json.dumps(payload).encode())


@patch.dict('os.environ', {'OPENAI_API_KEY':'dummy-offline-key'})
class Transport(unittest.TestCase):
    @patch('ai.model.urlopen')
    def test_model_access_and_payload(self, http):
        data = incident('email addresses leaked.', 'Other notice.')
        data['user_profile'] = 'never-send-user'
        data['reports'][0]['url'] = 'private-link'
        http.side_effect=[response(read(0,'A')), response(read(1,'B')), response(submit({'p1_email_addresses':'exposed','additional_claims':[]},{'additional_claims':[]}))]
        result = analyze_incident(data, 'openai')
        self.assertEqual(result['assessment']['status'],'draft')
        for i, entry in enumerate(http.call_args_list):
            request = entry.args[0]
            self.assertEqual(request.full_url,'https://api.openai.com/v1/chat/completions')
            text = request.data.decode()
            body = json.loads(text)
            self.assertEqual(body['model'],'gpt-5.4-mini')
            self.assertFalse(body['parallel_tool_calls'])
            self.assertFalse(body['store'])
            self.assertEqual(body['tool_choice'],'required')
            for secret in ['internal-only','do-not-send.example','never-send-user','private-link','dummy-offline-key']:
                self.assertNotIn(secret,text)
            self.assertEqual('email addresses leaked.' in text, i>0)
            self.assertEqual('Other notice.' in text, i>1)

    @patch('ai.model.urlopen')
    def test_no_substitute(self,http):
        for name in ('gpt-5.4','gpt-5.4-mini-other',None):
            http.return_value=response(read(0,'A'),model=name)
            with self.assertRaises(RuntimeError):
                analyze_incident(DEMO,'openai')

    @patch('ai.model.urlopen')
    def test_multiple_missing_truncated(self,http):
        for reply in (response(),response(read(0,'A'),read(1,'B')),response(read(0,'A'),reason='length')):
            http.return_value=reply
            result=analyze_incident(DEMO,'openai')
            self.assertEqual(result['activity'],[])
            self.assertEqual(result['assessment']['status'],'needs_review')


if __name__ == '__main__':
    unittest.main()
