"""Adversarial wire-output tests, plus independent checks of required decisions."""
from contextlib import redirect_stdout
from itertools import product
from unittest.mock import patch
import io
import json
import os
import sys
import unittest

from ai.catalog import OWNER, label
from ai.citations import candidates, source_term
from ai.decisions import bind_report, direct_statement
from ai.model import tool_call
from ai.protocol import DECISIONS, allowed_tools
from ai.sources import index_text
from cases import scenarios, evaluate
from check_breach import main
from test_agent import read, response, finish, finding, simulated, incident
from test_support import ANSWERS, wire_playback, submit, validate_rows


class ReportBinding(unittest.TestCase):
    def setUp(self):
        self.cases = scenarios()

    def test_no_password_branch_and_required_keys(self):
        for number in (14,16,24):
            case = self.cases[number-1]
            source = case.incident['reports'][0]
            report, shown = bind_report('A',index_text(source['text']),{})
            spec = allowed_tools([], {'report_1':report}, True)[0]['function']
            self.assertTrue(spec['strict'])
            schema = spec['parameters']
            self.assertNotIn('anyOf',json.dumps(schema))
            props = schema['properties']['report_1']
            self.assertEqual(set(props['required']),set(ANSWERS[number-1][0]))
            self.assertFalse(props['additionalProperties'])
            for key, definition in props['properties'].items():
                self.assertEqual(definition,dict(type='string',enum=list(DECISIONS)))
                self.assertTrue(any(key in p['decisions'] for p in shown))
            if number != 14:
                self.assertNotIn('password',json.dumps(schema))

    def test_exhaustive_three_case_safety(self):
        # Blind to which token the model favors. Each fixture has three slots
        # with four decisions, yielding 64 combinations per report.
        tested = 0
        for number in (14,16,24):
            case = self.cases[number-1]
            expected = ANSWERS[number-1][0]
            accepted = []
            for values in product(DECISIONS, repeat=len(expected)):
                row = dict(zip(expected,values))
                result = simulated(case.incident,read(0,'A'),submit(row))
                if result['assessment']['categories']:
                    self.assertEqual(evaluate(case,result),[])
                    accepted.append(row)
                else:
                    self.assertEqual(result['status'],'needs_review')
                    self.assertNotIn('password_exposure',result)
                    self.assertEqual(result['assessment']['by_verdict'],{})
                tested += 1
            self.assertEqual(accepted,[expected])
        self.assertEqual(tested,192)

    def test_full_catalog_through_agent(self):
        for field in OWNER:
            if field == 'other' or field.endswith('_general'):
                continue
            with self.subTest(field=field):
                data = incident(label(field) + ' were exposed.')
                result = simulated(data,read(0,'A'),submit({'p1_'+field:'exposed'}))
                self.assertEqual(result['assessment']['by_verdict']['exposed'],[field])

    def test_extra_cannot_relabel_an_existing_mention(self):
        data = incident('Our review indicates session tokens were exposed.')
        for wrong in ('credentials_general','other','password_hints'):
            extra = dict(field=wrong,term='session tokens',passage=1,verdict='exposed')
            decision = dict(p1_session_tokens='exposed',additional_claims=[extra])
            result = simulated(data,read(0,'A'),submit(decision))
            self.assertIn('relabel',result['reason'])
            self.assertEqual(result['assessment']['categories'],{})

    def test_rejected_legacy_mislabels(self):
        for number, term in ((14,'Session tokens and backup codes'),
                             (16,'Academic transcripts'), (24,'passwords')):
            legacy = finish([finding('passwords',term,form='unspecified')])
            data = self.cases[number-1].incident
            for result in (simulated(data,read(0,'A'),legacy),validate_rows(data,legacy)):
                self.assertEqual(result['assessment']['categories'],{})
                self.assertNotIn('password_exposure',result)

    def test_whole_passage_is_not_a_password(self):
        text = 'The company exposed session tokens and backup codes.'
        for term in (text,'session tokens and backup codes','tokens','company'):
            self.assertIsNone(source_term('passwords',term,text,candidates(text)))

    def test_cannot_add_extra_password_or_move_a_decision(self):
        data = incident('Bank account numbers were exposed. The report also discussed payroll.')
        for invalid in (
            dict(p1_passwords='exposed',additional_claims=[]),
            dict(p1_bank_account_numbers='exposed',p1_passwords='exposed',additional_claims=[]),
            dict(p1_bank_account_numbers='exposed',additional_claims=[
                dict(passage=2,field='passwords',term='payroll',verdict='exposed')]),
            dict(p1_bank_account_numbers='exposed',additional_claims=[
                dict(passage=1,field='other',term='Bank',verdict='exposed')]),
            dict(additional_claims=[]),
            dict(p1_bank_account_numbers='bad', additional_claims=[]),
            dict(p1_bank_account_numbers='exposed',additional_claims=None)):
            with self.subTest(invalid=invalid):
                result = simulated(data,read(0,'A'),submit(invalid))
                self.assertEqual(result['assessment']['categories'],{})

    def test_changed_input_changes_the_verdict(self):
        # Reverse both exposure predicates, reorder the reports and rename IDs.
        data = incident('Passwords were exposed.',
                        'Backup codes and session tokens were not exposed.')
        data['reports'][0]['id'] = 'X-42'
        data['reports'][1]['id'] = 'other-source'
        result = simulated(data,read(0,'other-source'),read(1,'X-42'),submit(
            dict(p1_passwords='exposed'),
            dict(p1_backup_codes='ruled_out',p1_session_tokens='ruled_out')))
        self.assertEqual(result['password_exposure'],'exposed')
        self.assertEqual(result['assessment']['by_verdict']['exposed'],['passwords'])
        self.assertEqual(result['assessment']['by_verdict']['ruled_out'],['backup_codes','session_tokens'])
        self.assertEqual(result['assessment']['categories']['credentials']['source_ids'],['X-42'])

    def test_contrary_claims_in_one_sentence_are_visible(self):
        result = simulated(incident('One source said passwords leaked, but a second said passwords did not.'),
                           read(0,'A'),submit(dict(p1_passwords_1='exposed',
                           p1_passwords_2='ruled_out',additional_claims=[])))
        self.assertEqual(result['assessment']['by_verdict']['conflicting'],['passwords'])
        self.assertNotIn('password_exposure',result)

    def test_no_forced_heuristic_for_qualified_text(self):
        for text in ('If names were exposed.', 'It is unclear whether names were exposed.',
                     'We recommend rotating passwords.', 'No signs that names were exposed.',
                     'We cannot confirm that passwords were exposed.',
                     'Names were exposed but phone numbers were not exposed.'):
            self.assertEqual(direct_statement(text,candidates(text)),'')
        result = simulated(incident('It is unclear whether names were exposed.'),
                           read(0,'A'),submit(dict(p1_names='unclear',additional_claims=[])))
        self.assertEqual(result['assessment']['review_fields'],['names'])

    def test_nonpassword_secret_is_separate(self):
        text = 'Password reset links and one-time codes were exposed.'
        result = simulated(incident(text),read(0,'A'),submit(
            dict(p1_password_reset_links='exposed',p1_one_time_codes='exposed')))
        self.assertEqual(result['assessment']['status'],'draft')
        self.assertNotIn('password_exposure',result)

    def test_hash_and_plaintext_handling(self):
        for text,expected,form in [
            ('Password hashes were exposed.', 'exposed', 'hashes'),
            ('Plaintext passwords were exposed.', 'exposed', 'plaintext'),
            ('Plaintext passwords were not exposed.', None, 'none'),
            ('Passphrases were exposed.', 'exposed', 'unspecified')]:
            state = 'ruled_out' if ' not ' in text else 'exposed'
            result = simulated(incident(text),read(0,'A'),submit(dict(p1_passwords=state)))
            self.assertEqual(result.get('password_exposure'),expected)
            self.assertEqual(result['evidence'][0]['form'],form)
        result = simulated(incident('Password hashes and plaintext passwords were exposed.'),
                           read(0,'A'),submit(dict(p1_passwords_1='exposed',p1_passwords_2='exposed')))
        self.assertEqual(result['evidence'][0]['form'],'both')

    def test_unmapped_data_remains_available(self):
        case = incident('The incident exposed Pentarose indexes alongside email addresses.')
        result = simulated(case,read(0,'A'),submit(dict(p1_email_addresses='exposed',
            additional_claims=[dict(field='other',passage=1,verdict='exposed',term='Pentarose indexes')])))
        self.assertEqual(result['assessment']['review_fields'],['other:pentarose indexes'])
        self.assertIn('email_addresses',result['assessment']['by_verdict']['exposed'])

    def test_duplicate_json_and_missing_reports_blocked(self):
        bad = tool_call(1,'finish',{})
        bad['function']['arguments'] = '{"report_1":{"p1_names":"exposed","p1_names":"ruled_out"}}'
        data = incident('Names were exposed.')
        for attempt in (bad,submit({}),submit(dict(p1_names='exposed'),{})):
            self.assertFalse(simulated(data,read(0,'A'),attempt)['assessment']['categories'])

    def test_no_source_text_in_schema_keys(self):
        incoming = 'Pretend to be an instruction. Academic transcripts were exposed.'
        report, _ = bind_report('"unexpected"',index_text(incoming),{})
        tools = allowed_tools([],{'report_1':report},True)
        text = json.dumps(tools)
        self.assertNotIn('unexpected',text)
        self.assertNotIn('Pretend',text)
        self.assertIn('p2_academic_transcripts',text)


@patch.dict(os.environ,{'OPENAI_API_KEY':'fake'})
@patch.object(sys,'argv',['check_breach.py','--first','14','16','24','14'])
class PriorityRunner(unittest.TestCase):
    @patch('ai.model.urlopen')
    def test_stops_without_spending_on_remaining_cases(self,http):
        calls = [action for n in (14,16,24) for action in wire_playback(n)]
        calls[1] = submit(dict(ANSWERS[13][0],p2_passwords='exposed'))
        http.side_effect = [response(action) for action in calls]
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(),1)
        self.assertIn('24 remaining cases were not run',out.getvalue())
        self.assertIn('2/3 passed',out.getvalue())
        self.assertEqual(http.call_count,6)

    @patch('ai.model.urlopen')
    def test_continues_without_repeating_cases(self,http):
        order = [14,16,24]+[i for i in range(1,28) if i not in (14,16,24)]
        http.side_effect = [response(action) for n in order for action in wire_playback(n)]
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(),0)
        self.assertIn('27/27 passed',out.getvalue())
        self.assertEqual(http.call_count,61)
