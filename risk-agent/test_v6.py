"""Offline passage reconstructions, not recordings of provider output."""
from contextlib import closing, redirect_stdout
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from jsonschema import Draft202012Validator

import bridge
import service
from ai.agent import analyze_incident
from ai.catalog import REVIEW_ONLY
from ai.citations import ALIASES, candidates
from ai.model import tool_call
from ai.notice_review import catalog_fields, second_read
from ai.personalization import recommend
from ai.sources import index_text


def notice(name, text, classes):
    job = json.loads((bridge.ROOT / 'job.json').read_text())
    job['demo'] = False
    job['incident'].update(title=name, revision=7, data_classes=classes)
    job['service'].update(name=name, domain=name.lower() + '.example')
    job['evidence'][0].update(source='hibp', excerpt=text,
                              url='https://haveibeenpwned.com/Breach/' + name)
    return job


def support(count):
    return {'context': 'clear', **{f'claim_{i+1}': 'supported' for i in range(count)}}


class V6(unittest.TestCase):
    def replay(self, job, decisions, reason, votes=None, *, incomplete=False):
        """Exercise the real bridge. An unexpected second read fails immediately."""
        source = job['evidence'][0]
        script = [('read_report', {'id': source['id']}), ('finish', {'report_1': decisions})]
        if votes is not None:
            script.append(('review_claims', votes))

        def provider(mode, history, tools, step):
            name, args = script.pop(0)
            function = tools[0]['function']
            self.assertEqual(function['name'], name)
            if not (incomplete and name == 'review_claims'):
                Draft202012Validator(function['parameters']).validate(args)
            return tool_call(step, name, args)

        def capture(*args, **kwargs):
            self.native = analyze_incident(*args, **kwargs)
            return self.native

        self.diag = {}
        with patch('ai.model.choose_action', side_effect=provider), \
                patch('bridge.analyze_incident', side_effect=capture):
            result, actual = bridge.assess(job, diagnostics=self.diag)
        self.assertFalse(script)
        self.assertEqual(actual, reason, self.diag)
        bridge.REPORT.validate(result)
        self.assertEqual(result['revision'], job['incident']['revision'])
        self.assertEqual(result['personal_exposure'], 'unknown')
        if reason == 'supported':
            self.assertEqual(result['status'], 'verified')
            self.assertTrue(result['claims'])
            self.assertEqual(self.diag, {})
            for claim in result['claims']:
                self.assertEqual(claim['evidence_ids'], [source['id']])
        else:
            self.assertEqual(result, bridge.hold(job))

        self.facts = {k: item['evidence'] for group in self.native['assessment']['categories'].values()
                      for k, item in group['types'].items()}
        passages = index_text(source['excerpt'])
        for facts in self.facts.values():
            for fact in facts:
                self.assertEqual(fact['source_id'], source['id'])
                p = passages[fact['passage'] - 1]
                self.assertEqual((fact['start'], fact['end'], fact['quote']), (p.start, p.end, p.quote))
                self.assertEqual(source['excerpt'][p.start:p.end], p.quote)
                self.assertIn(fact['term'], p.quote)
        return result

    def test_doublecounter_p4_unresolved_postal_terms(self):
        job = notice('DoubleCounter',
                     'A breach occurred. An investigation followed. The service published an update. '
                     'Subscriber records included names, countries and postcodes.',
                     ['Names', 'Geographic locations'])
        extras = [dict(field='postal_addresses', term=t, passage=4, verdict='exposed')
                  for t in ['countries', 'postcodes', 'postcodes']]
        self.replay(job, dict(p4_names='exposed', additional_claims=extras), 'ambiguous_repeat')
        self.assertEqual([f['term'] for f in self.facts['postal_addresses']], ['countries', 'postcodes'])
        self.assertEqual(self.diag['missing'], ['approximate_locations'])
        self.assertEqual(self.diag['extra'], ['postal_addresses'])
        self.assertIn('s1.p4', self.diag['citations'])

    def test_youhack_p3_different_phrases_and_population(self):
        job = notice('YouHack', 'The forum disclosed a breach. Member email addresses were exposed. '
                     'Posts listed an email address for each entry and email addresses of other victims.',
                     ['Email addresses'])
        self.replay(job, dict(p2_email_addresses='exposed', p3_email_addresses_1='exposed',
                              p3_email_addresses_2='exposed', additional_claims=[]), 'citation_review')
        self.assertEqual([(f['passage'], f['term']) for f in self.facts['email_addresses']],
                         [(2, 'email addresses'), (3, 'email address'), (3, 'email addresses')])
        self.assertEqual((self.diag['detail'], self.diag['passage']), ('qualified_claim', 3))

    def test_two_supported_mentions_one_claim_no_duplicate_weight(self):
        job = notice('Example', 'The breach exposed mailing addresses and physical addresses.',
                     ['Physical addresses'])
        repeat = dict(passage=1, field='postal_addresses', verdict='exposed', term='mailing addresses')
        row = dict(p1_postal_addresses_1='exposed', p1_postal_addresses_2='exposed',
                   additional_claims=[repeat, repeat])
        result = self.replay(job, row, 'supported', support(2))
        self.assertEqual(len(self.facts['postal_addresses']), 2)
        self.assertEqual(len(self.native['risk']['basis']), 1)
        self.assertEqual(len(result['claims']), 1)

    def test_conflicting_repeat_is_a_hold(self):
        job = notice('Example', 'A breach exposed email addresses.', ['Email addresses'])
        extra = dict(passage=1, field='email_addresses', term='email addresses', verdict='ruled_out')
        self.replay(job, dict(p1_email_addresses='exposed', additional_claims=[extra]), 'ambiguous_repeat')
        self.assertEqual(self.native['assessment']['by_verdict']['conflicting'], ['email_addresses'])
        self.assertEqual(len(self.facts['email_addresses']), 2)

    def test_adobe_short_email_and_revision_guard(self):
        job = notice('Adobe', 'In October 2013, breached Adobe accounts contained a username, email, '
                     'encrypted password and a password hint. The password protection was weak.',
                     ['Email addresses', 'Password hints', 'Passwords', 'Usernames'])
        row = dict(p1_usernames='exposed', p1_email_addresses='exposed', p1_passwords='exposed',
                   p1_password_hints='exposed', p2_passwords='no_claim', links=[], additional_claims=[])
        self.replay(job, row, 'supported', support(4))
        self.assertEqual(self.facts['email_addresses'][0]['term'], 'email')
        job['incident']['revision'] += 1
        with patch('ai.model.choose_action') as model:
            self.assertEqual(bridge.project(job, self.native, reviewer=second_read)[1], 'coverage')
            model.assert_not_called()

    def test_canva_p2_city_is_not_a_street_address(self):
        job = notice('Canva', 'Canva reported a breach. The exposed data included email addresses, '
                     'usernames, names, cities of residence and passwords for users not using social logins.',
                     ['Email addresses', 'Usernames', 'Names', 'Geographic locations', 'Passwords'])
        row = dict(p2_email_addresses='exposed', p2_usernames='exposed', p2_names='exposed',
                   p2_approximate_locations='exposed', p2_passwords='exposed', links=[], additional_claims=[])
        self.replay(job, row, 'supported', support(5))
        self.assertNotIn('postal_addresses', self.facts)
        self.assertEqual(self.facts['approximate_locations'][0]['term'], 'cities of residence')
        row['additional_claims'] = [dict(passage=2, field='postal_addresses',
                                         term='cities of residence', verdict='exposed')]
        self.replay(job, row, 'citation_review')
        self.assertEqual(self.diag['passage'], 2)

    def test_linkedin_and_dangdang_baselines(self):
        job = notice('LinkedIn', 'LinkedIn disclosed that email addresses and passwords were exposed. '
                     'The passwords were stored with a legacy hash.', ['Email addresses', 'Passwords'])
        row = dict(p1_email_addresses='exposed', p1_passwords='exposed', p2_passwords='no_claim',
                   links=[], additional_claims=[])
        report = self.replay(job, row, 'supported', support(2))
        self.assertEqual((report['severity'], len(report['claims']), len(report['actions'])), ('high', 2, 5))
        self.assertEqual(set(self.facts), {'email_addresses', 'passwords'})
        self.assertEqual([a['id'] for a in recommend(self.native)['actions']],
                         ['secure_password', 'other_passwords', 'enable_mfa', 'review_history', 'verify_messages'])
        job = notice('Dangdang', 'Dangdang disclosed a breach. Millions of customer email addresses '
                     'were exposed.', ['Email addresses'])
        report = self.replay(job, dict(p2_email_addresses='exposed', additional_claims=[]),
                             'supported', support(1))
        self.assertEqual((report['severity'], len(report['claims']), len(report['actions'])), ('medium', 1, 1))
        self.assertEqual(recommend(self.native)['first_action_id'], 'verify_messages')

    def test_bromcom_denial_even_if_model_disagrees(self):
        job = notice('Bromcom', 'The incident exposed email addresses. Passwords were not exposed.',
                     ['Email addresses'])
        row = dict(p1_email_addresses='exposed', p2_passwords='ruled_out', additional_claims=[])
        self.replay(job, row, 'field_review')
        self.assertEqual(self.native['password_exposure'], 'ruled_out')
        self.assertEqual(self.diag['citations']['s1.p2'], ['passwords=ruled_out'])
        self.replay(job, dict(row, p2_passwords='exposed'), 'citation_review')
        self.assertNotIn('password_exposure', self.native)

    def test_doordash2026_allegation_outside_citation(self):
        job = notice('DoorDash2026', 'The group published a sample with email addresses. '
                     'A larger dataset was allegedly stolen.', ['Email addresses'])
        self.replay(job, dict(p1_email_addresses='exposed', additional_claims=[]), 'context_review')
        self.assertEqual(self.diag['passage'], 2)

    def test_email_messages_and_bare_email(self):
        self.assertEqual(candidates('Email messages and email contents were exposed.'),
                         {'email_contents': ['Email messages', 'email contents']})
        job = notice('Example', 'Emails were exposed.', ['Email addresses'])
        self.replay(job, dict(p1_email_addresses='exposed', additional_claims=[]), 'citation_review')
        self.assertEqual(self.diag['detail'], 'ambiguous_email')

    def test_catalog_coverage_and_unscored_types(self):
        for name, field in [('Genders', 'gender'), ('Purchases', 'purchase_details'),
                            ('Employers', 'employer_names'), ('Website activity', 'website_activity'),
                            ('Warranty claims', 'warranty_claims')]:
            with self.subTest(name=name):
                self.assertEqual(catalog_fields([name]), {field})
                self.assertEqual(candidates(name), {field: [name]})
                job = notice('Example', f'The breach exposed {name}.', [name])
                reason = 'assessment_review' if field in REVIEW_ONLY else 'supported'
                self.replay(job, {'p1_' + field: 'exposed', 'additional_claims': []}, reason)
                if field in REVIEW_ONLY:
                    self.assertEqual(self.diag['review_only'], [field])

    def test_unknown_and_missing_fields_stay_local(self):
        job = notice('Unknown', 'A breach exposed email addresses.',
                     ['Passwords', 'PRIVATE_UNTRUSTED_LABEL', 'another unknown'])
        self.replay(job, dict(p1_email_addresses='exposed', additional_claims=[]), 'catalog_review')
        self.assertEqual(self.diag['unknown_class_positions'], [2, 3])
        self.assertEqual(self.diag['missing'], ['passwords'])
        self.assertEqual(self.diag['extra'], ['email_addresses'])
        self.assertNotIn('PRIVATE', json.dumps(self.diag))
        self.assertNotIn('breach exposed', json.dumps(self.diag))

    def test_missing_quote_skips_review_and_redacts_proposal(self):
        job = notice('Example', 'A breach exposed email addresses.', ['Email addresses', 'Names'])
        extra = dict(passage=1, field='names', term='NOT_IN_SOURCE', verdict='exposed')
        self.replay(job, dict(p1_email_addresses='exposed', additional_claims=[extra]), 'citation_review')
        self.assertEqual(self.diag, dict(field='names', passage=1, detail='unsupported_decision'))

    def test_second_read_missing_vote_and_explicit_objection(self):
        job = notice('Example', 'A breach exposed email addresses.', ['Email addresses'])
        row = dict(p1_email_addresses='exposed', additional_claims=[])
        self.replay(job, row, 'context_review', {'context': 'clear', 'untrusted': 'x'}, incomplete=True)
        self.assertEqual(self.diag['missing_votes'], ['claim_1'])
        self.assertEqual(self.diag['extra_vote_count'], 1)
        self.assertNotIn('untrusted', json.dumps(self.diag))
        self.replay(job, row, 'context_review', dict(context='clear', claim_1='unclear'))
        self.assertEqual(self.diag['detail'], 'disputed_citation')

    def test_truncation_and_malformed_tool_are_separate(self):
        job = notice('Example', 'x' * 1500, ['Email addresses'])
        with patch('ai.model.choose_action', return_value=tool_call(0, 'read_report', {})) as model:
            self.assertEqual(bridge.assess(job), (bridge.hold(job), 'possible_truncation'))
            model.assert_not_called()
            job['evidence'][0]['excerpt'] = 'Email addresses were exposed.'
            with self.assertRaises(RuntimeError) as exc:
                bridge.assess(job)
            self.assertEqual(service.error_code(exc.exception), 'model_error')

    def test_team_fixtures_match_native_evidence_and_v1(self):
        for case in ('verified', 'mixed'):
            with self.subTest(case=case):
                folder = Path(__file__).parent / 'fixtures' / 'v6' / case
                job, expected, report = [json.loads((folder / (name + '.json')).read_text(encoding='utf-8'))
                                         for name in ('job', 'expected', 'report')]
                self.assertEqual(service.allowed(job, False), case == 'verified')
                actual = self.replay(job, expected['decisions'], expected['reason'])
                self.assertEqual(report, actual)
                self.assertEqual(expected['diagnostics'], self.diag)
                self.assertEqual(expected['evidence'], self.facts)
                self.assertEqual(expected['local_guidance'], recommend(self.native))

    def test_vocabulary_matches_at_both_stages(self):
        for field, names in ALIASES.items():
            for name in names:
                with self.subTest(name=name):
                    self.assertEqual(catalog_fields([name]), {field})
                    self.assertEqual(candidates(name), {field: [name]})

    def test_incomplete_or_corrupt_evidence_never_reaches_second_read(self):
        job = notice('Example', 'A breach exposed email addresses.', ['Email addresses'])
        self.replay(job, dict(p1_email_addresses='exposed', additional_claims=[]), 'supported', support(1))
        fact = self.facts['email_addresses'][0]
        with patch('ai.model.choose_action') as model:
            for key in ('source_id', 'passage', 'start', 'end', 'quote', 'term', 'verdict'):
                with self.subTest(key=key):
                    saved = fact.pop(key)
                    result, code = bridge.project(job, self.native, reviewer=second_read, diagnostics={})
                    self.assertEqual((result, code), (bridge.hold(job), 'citation_review'))
                    fact[key] = saved
            model.assert_not_called()

    def test_single_mention_with_population_prefix(self):
        job = notice('Example', 'The breach exposed customer email addresses.', ['Email addresses'])
        extra = dict(passage=1, field='email_addresses', term='customer email addresses', verdict='exposed')
        self.replay(job, dict(p1_email_addresses='exposed', additional_claims=[extra]), 'supported', support(1))
        self.assertEqual(len(self.facts['email_addresses']), 1)

    def test_repeated_password_with_uncertain_scope(self):
        job = notice('Example', 'Some passwords were exposed but other passwords may be safe.', ['Passwords'])
        row = dict(p1_passwords_1='exposed', p1_passwords_2='unclear', additional_claims=[])
        self.replay(job, row, 'ambiguous_repeat')
        self.assertEqual({f['verdict'] for f in self.facts['passwords']}, {'exposed', 'unclear'})

    def test_worker_logs_only_safe_fields_and_returns_v1_hold(self):
        job = notice('Example', 'SecretPhrase records included countries and postcodes.',
                     ['Geographic locations', 'UNTRUSTED_LABEL'])
        row = dict(additional_claims=[dict(passage=1, field='postal_addresses', verdict='exposed', term=t)
                                      for t in ['countries', 'postcodes']])
        calls = [tool_call(0, 'read_report', {'id': job['evidence'][0]['id']}),
                 tool_call(1, 'finish', {'report_1': row})]
        log = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, patch.object(service, 'DB', Path(tmp) / 'local.sqlite'), \
                patch('ai.model.choose_action', side_effect=calls), redirect_stdout(log), \
                patch.object(service, 'AUTH', 'synthetic-token'), patch('service.httpx.Client.post') as callback:
            callback.return_value.status_code = 200
            callback.return_value.json.return_value = dict(job_id=job['job_id'], accepted=True)
            service.initialize()
            with closing(sqlite3.connect(service.DB)) as db, db:
                db.execute("INSERT INTO jobs VALUES (?, 'test', ?, NULL, 'queued')",
                           (job['job_id'], json.dumps(job)))
            self.assertTrue(service.process())
            self.assertFalse(service.process())
            callback.assert_called_once()
            self.assertEqual(callback.call_args.kwargs['json'], bridge.hold(job))
            with closing(sqlite3.connect(service.DB)) as db:
                self.assertEqual(db.execute('SELECT reason,payload FROM jobs').fetchone(),
                                 ('ambiguous_repeat', None))
        self.assertIn('s1.p1', log.getvalue())
        self.assertIn('unknown_class_positions', log.getvalue())
        for private in ['SecretPhrase', 'UNTRUSTED_LABEL', 'synthetic-token', 'countries', 'additional_claims']:
            self.assertNotIn(private, log.getvalue())
