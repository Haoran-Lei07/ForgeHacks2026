"""Offline fixtures only. This module is never imported by the agent or live runner."""
import json

from ai.findings import InvalidSubmission, reconcile
from ai.agent import _blocked
from ai.sources import index_text
from ai.model import tool_call

Y, N, U = 'exposed', 'ruled_out', 'unclear'

# Hand-authored model outputs for testing the transport and reconciliation,
# independent of the expected results in cases.py. Each tuple follows input order.
ANSWERS = [
    (dict(additional_claims=[]), dict(p1_email_addresses=Y, p1_passwords=Y)),
    (dict(p1_email_addresses=Y), dict(p1_email_addresses=Y, p2_passwords=N, additional_claims=[])),
    (dict(additional_claims=[]), dict(review='no_claim')),
    (dict(p1_passwords=N), dict(p1_passwords=Y)),
    (dict(p1_passwords=Y),),
    (dict(p1_passwords=N, additional_claims=[]),),
    (dict(additional_claims=[]),),
    (dict(p1_passwords=Y), dict(review='no_claim')),
    (dict(p1_email_addresses=Y, p1_passwords=Y, p2_phone_numbers=N),
     dict(p1_phone_numbers=Y, p2_passports=U, additional_claims=[]),
     dict(p1_session_cookies=Y, p2_bank_account_numbers=N, additional_claims=[])),
    (dict(p1_names=Y, p1_dates_of_birth=Y, p1_social_insurance_numbers=Y),),
    (dict(p1_email_addresses=Y, p1_phone_numbers=N, additional_claims=[], links=[]),),
    (dict(p1_payment_card_numbers=Y, p2_card_security_codes=U, additional_claims=[]),),
    (dict(p1_diagnoses=Y, p1_insurance_member_ids=Y, p2_fingerprints=N),),
    (dict(p1_session_tokens=Y, p1_backup_codes=Y, p2_passwords=N),),
    (dict(p1_source_code=Y, p1_api_keys=Y, p1_trade_secrets=Y),),
    (dict(p1_academic_transcripts=Y, p1_employee_ids=Y, p2_salaries=N),),
    (dict(p1_ip_addresses=Y, p1_location_history=Y, p2_browsing_history=N),),
    (dict(review='no_claim'),),
    (dict(p1_email_contents=Y, p2_email_addresses=N),),
    (dict(p1_contact_general=Y),),
    (dict(p1_phone_numbers=Y, p2_phone_numbers=N, additional_claims=[]),),
    (dict(p1_passwords_1=Y, p1_passwords_2=N, additional_claims=[]),),
    (dict(additional_claims=[dict(passage=1, field='other', verdict=Y,
                                  term='Zelphite resonance readings')]),),
    (dict(p1_family_relationships=Y, p1_religion=Y, p1_court_records=Y),),
    (dict(p1_booking_references=Y, p1_order_numbers=Y, p2_policy_numbers=N),),
    (dict(p1_social_connections=Y, p1_calendars=Y),),
    (dict(p1_badge_ids=Y, p1_model_weights=Y),)
]


def submit(*answers):
    return tool_call(9, 'finish', {
        f'report_{i}': row
        for i,row in enumerate(answers,1)
    })


def wire_playback(number):
    rows = ANSWERS[number-1]
    for i in range(len(rows)):
        yield tool_call(i, 'read_report', dict(id='ABC'[i]))
    yield submit(*rows)


def validate_rows(data, final_call, on_rejection=None):
    """Unit-test normalized evidence, independently of the model's wire format."""
    indexed = {r['id']: index_text(r['text']) for r in data['reports']}
    result = dict(status='needs_review', evidence=[], unread_ids=[],
                  activity=['read_report '+rid for rid in indexed] + ['finish'])
    payload = json.loads(final_call['function']['arguments'])
    try:
        return reconcile(result, indexed, payload)
    except InvalidSubmission as exc:
        if on_rejection and exc.diagnostic:
            on_rejection(exc.diagnostic)
        return _blocked(result, str(exc))
