"""Network-free demonstration. No classifier or hidden model is used here."""
from .model import tool_call

DEMO = {
    'incident_id':'demo-01', 'domain':'example.com',
    'reports':[
        dict(id='A', title='Initial public notice',
             text='Some customer email addresses were exposed. The investigation continues.'),
        dict(id='B', title='Final update on the same incident',
             text='The exposed data included email addresses. Passwords were not exposed.'),
    ],
}


def play(step):
    if step < 2:
        return tool_call(step, 'read_report', {'id': 'AB'[step]})
    return tool_call(step, 'finish', {
        'report_1': dict(p1_email_addresses='exposed'),
        'report_2': dict(p1_email_addresses='exposed', p2_passwords='ruled_out',
                         additional_claims=[])
    })
