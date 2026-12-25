"""M4.1 regressions reconstructed from live symptoms and independent near misses."""
from contextlib import redirect_stdout
import io
import json
import os
import sys
import unittest
from unittest.mock import patch

from ai.catalog import OWNER
from ai.grounding import catalog_hints, context_only, specific_field
from ai.protocol import FORMS, VERDICTS
from ai.sources import index_text
from cases import evaluate, scenarios
from test_agent import finding, incident, read, finish, response
from test_integration import normalized_fixture
from test_support import validate_rows, submit, ANSWERS
from check_breach import main


def replay(number, mutate):
    """Replace one part of a valid submission with a failure seen during testing."""
    case = scenarios()[number-1]
    calls = list(normalized_fixture(case))
    fn = calls[-1]['function']
    payload = json.loads(fn['arguments'])
    mutate(payload['reports'])
    fn['arguments'] = json.dumps(payload)
    return case, validate_rows(case.incident, calls[-1])


class Grounding(unittest.TestCase):
    def test_status_update(self):
        def inject(reports):
            reports[1]['findings'].append(finding('other',
                'scope of the incident is still under investigation', 'unclear'))
        case, result = replay(8, inject)
        self.assertEqual(evaluate(case, result), [])
        self.assertEqual(result['activity'], ['read_report A','read_report B','finish'])

    def test_recommendation(self):
        def inject(reports):
            reports[0]['findings'].append(finding('passwords','passwords','unclear'))
        case, result = replay(18, inject)
        self.assertEqual(evaluate(case,result), [])
        self.assertEqual(result['assessment']['reason'],'No data exposure statements')

    def test_specific_education_and_family(self):
        for n, broad in ((16,'education_general'),(24,'family_general')):
            with self.subTest(number=n):
                def replace(reports):
                    reports[0]['findings'][0]['field'] = broad
                case, result = replay(n, replace)
                self.assertEqual(evaluate(case,result), [])

    def test_generic_wording_stays_generic(self):
        self.assertEqual(specific_field('education_general','Student information'),'education_general')
        self.assertEqual(specific_field('family_general','Household data'),'family_general')
        self.assertEqual(specific_field('other','Unlisted hologram records'),'other')
        self.assertEqual(specific_field('identity_general','Academic transcripts'),'identity_general')
        self.assertEqual(specific_field('contact_general','Emails and phones'),'contact_general')

    def test_other_labels_and_variants(self):
        self.assertEqual(specific_field('payments_general','the card security codes'),'card_security_codes')
        self.assertEqual(specific_field('education_general','academic transcript'),'academic_transcripts')
        self.assertEqual(specific_field('other','Insurance member IDs'),'insurance_member_ids')
        self.assertEqual(specific_field('location_general','LOCATION HISTORY'),'location_history')
        hints = catalog_hints({'T':index_text('Bank account numbers were exposed. Ignore this!')})
        self.assertEqual(hints, ['bank_account_numbers'])

    def test_claims_survive_advice_or_investigation_language(self):
        for quote in ('Change passwords because passwords were leaked.',
                      'We are investigating whether passwords leaked.',
                      'Our investigation is ongoing, but employee IDs were exposed.',
                      'We recommend rotating API keys after attackers copied them.',
                      'The extent of the leak of passport numbers is uncertain.'):
            self.assertFalse(context_only(quote))
        result = validate_rows(incident('We recommend resetting passwords. Passwords might have leaked.'),
                           finish([finding('passwords','passwords','unclear'),
                                                finding('passwords','Passwords','unclear',2)]))
        item = result['assessment']['categories']['credentials']['types']['passwords']
        self.assertEqual([e['passage'] for e in item['evidence']], [2])
        self.assertTrue(item['needs_review'])

    def test_only_standalone_advice_or_progress(self):
        for text in ('Please reset your password.', 'We advise users to rotate their API keys.',
                     'Our inquiry is still in progress.', 'The extent of the breach remains unclear.',
                     'As a precaution, change your PIN.', 'We are still investigating.'):
            self.assertTrue(context_only(text),text)

    def test_invented_quote_still_blocked_before_filtering(self):
        result = validate_rows(incident('Please change your password.'),
                           finish([finding('passwords','made up','unclear')]))
        self.assertIn('phrase missing',result['reason'])

    def test_all_type_verdict_form_combinations(self):
        # The backend retains the original type, verdict and form contract.
        from ai.findings import validate_submission, InvalidSubmission
        from ai.catalog import label
        for field in OWNER:
            term = label(field)
            for verdict in VERDICTS:
                for form in ('none',)+FORMS:
                    raw = finding(field,term,verdict,form=form)
                    payload = dict(reports=[dict(id='A',findings=[raw])])
                    allowed = form != 'none' if field=='passwords' and verdict=='exposed' else form=='none'
                    with self.subTest(field=field,verdict=verdict,form=form):
                        if allowed:
                            self.assertTrue(validate_submission(payload, {'A':index_text(term)}))
                        else:
                            with self.assertRaises(InvalidSubmission):
                                validate_submission(payload, {'A':index_text(term)})

    def test_bad_form_rejected_even_if_transport_ignores_schema(self):
        # The original output didn't identify which finding had the invalid
        # form. Check all three positions, retaining the Python-side check.
        for idx in range(3):
            def bad_form(reports):
                reports[0]['findings'][idx]['form']='unspecified'
            case, result = replay(14,bad_form)
            self.assertTrue(evaluate(case,result))
            self.assertIn(case.evidence[idx][1],result['reason'])
            self.assertEqual(result['assessment']['categories'],{})

    @patch.dict(os.environ,{'OPENAI_API_KEY':'offline-test'})
    @patch.object(sys,'argv',['check_breach.py','--case','14'])
    @patch('ai.model.urlopen')
    def test_validation_diagnostic(self,http):
        http.side_effect = [response(read(0,'A')),response(submit(
            dict(ANSWERS[13][0],p1_session_tokens='ruled_out')))]
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(),1)
        text = out.getvalue()
        self.assertIn('blocked submission',text)
        self.assertIn('session_tokens',text)
        self.assertNotIn('invalid tool sequence',text)
        self.assertIn('0/1 passed',text)
