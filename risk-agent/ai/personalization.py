"""Local M6 intent selection. No model, persistence, profile, or network access."""
from collections.abc import Mapping
from dataclasses import dataclass

from .catalog import OWNER
from .guidance import explain
from .risk import VERSION

QUESTIONS = {
    'suspicious_activity': 'Have you noticed any recent account activity you do not recognize?',
    'password_changed': 'Since the incident, have you replaced this password with a unique one?',
    'password_reused': 'Is the old password still in use on another account?',
    'mfa_enabled': 'Do you use a second sign-in check on this account, such as an authenticator app?',
}
CHOICES = ('yes', 'no', 'unknown')
SESSIONS = {'session_tokens', 'session_cookies', 'oauth_access_tokens', 'oauth_refresh_tokens'}
RECOVERY = {'backup_codes', 'recovery_keys', 'password_reset_links', 'mfa_seeds',
            'security_answers', 'login_pins', 'one_time_codes'}
CREDENTIALS = SESSIONS | RECOVERY | {'passwords', 'previous_passwords'}
PAYMENT = {'bank_account_numbers', 'iban', 'payment_card_numbers', 'card_pins',
           'card_security_codes', 'payment_tokens', 'digital_wallet_ids',
           'partial_card_numbers', 'payment_history', 'bank_statements', 'transaction_history'}
CONTACT = {'email_addresses', 'phone_numbers', 'postal_addresses'}
PRIORITY = ('now', 'soon', 'monitor')
GROUPS = {'government', 'identity', 'health', 'insurance', 'employment', 'education',
          'biometrics', 'sensitive', 'family', 'legal'}


@dataclass(frozen=True)
class Context:
    """One ephemeral assessment. A future adapter can emit this same contract."""
    suspicious_activity: str = 'unknown'
    password_changed: str = 'unknown'
    password_reused: str = 'unknown'
    mfa_enabled: str = 'unknown'

    def __post_init__(self):
        if any(type(getattr(self, k)) is not str or getattr(self,k) not in CHOICES
               for k in QUESTIONS):
            raise ValueError('Each answer must be yes, no or unknown.')

    @classmethod
    def from_answers(cls, answers):
        if answers is None:
            return cls()
        if not isinstance(answers, Mapping) or any(k not in QUESTIONS for k in answers):
            raise ValueError('Only supported answer fields are accepted.')
        return cls(**answers)


def recommend(result, answers=None):
    """Pass the exact, trusted M5 result. No user answers go into analyze_incident."""
    return plan(result, Context.from_answers(answers))


def plan(result, context):
    """Stable seam for a future consent-aware account adapter owned by the caller."""
    if type(context) is not Context:
        raise TypeError('Expected a validated recommendation context.')
    risk = result['risk']
    if risk.get('policy_version') != VERSION:
        raise ValueError('Incompatible risk policy.')
    unavailable = risk['status']=='unavailable'
    active, historical = set(), set()
    refs = {}
    targeting = set()
    if not unavailable:
        current = set(risk['current']['basis_indices'])
        original = set(risk['original']['basis_indices'])
        for i, row in enumerate(risk['basis']):
            if i not in original or not any(d != 'organization' for d in row['scores']):
                continue
            if 'rule' in row:
                if i in current and row['scores'].get('targeting',0)>=4:
                    targeting.update(row['fields'])
                continue
            for field in row['fields']:
                refs[field] = i
                historical.add(field)
                if i in current:
                    active.add(field)
    direct = context.suspicious_activity == 'yes'
    questions = []
    actions = {}
    def add(code, priority, text, why, fields=(), signal=False):
        actions[code] = dict(id=code, priority=priority, action=text, reason=why,
            trigger='user_report' if signal else 'incident',
            basis_indices=sorted({refs[f] for f in fields if f in refs}))

    # User observations remain independent of what the incident did or did not expose.
    if historical or direct:
        questions.append('suspicious_activity')
    if direct:
        add('secure_account','now',
            'Open the service directly. Review unfamiliar activity and use official account recovery if you cannot sign in.',
            'You noticed unfamiliar activity. The cause is unconfirmed.',signal=True)
        add('check_recovery','now',
            'Check recovery email addresses and phone numbers. Remove any changes you did not make.',
            'Recovery details affect who can regain access.',signal=True)
    password = active & {'passwords','previous_passwords'}
    if 'passwords' in password or direct:
        questions.append('password_changed')
        if direct or context.password_changed != 'yes':
            if direct:
                add('secure_password','now',
                    'If you suspect unauthorized access since the last change, replace this password with a new, unique one.',
                    'New suspicious activity can warrant another check even after a password change.',signal=True)
            else:
                add('secure_password','now',
                    'If your account was affected and you have not already done so, set a new, unique password.',
                    'The service reported that password information was exposed.',{'passwords'})
    if password or direct:
        questions.append('password_reused')
        if context.password_reused != 'no':
            reuse = context.password_reused=='yes'
            add('other_passwords','now' if reuse else 'soon',
                'Replace the old password with a different, unique password on each account still using it.'
                if reuse else 'Check whether you still use that password elsewhere. Replace it wherever it is reused.',
                'Changing the password on this service does not change it elsewhere.',
                password,signal=direct)
    sessions = active & SESSIONS
    if sessions or direct:
        add('end_sessions','now',
            'Use the service’s security settings to sign out of all sessions if available.',
            'An unfamiliar session may still have access.' if direct else
            'We cannot confirm that every affected sign-in has ended.',
            sessions,signal=direct)
    if active & RECOVERY:
        add('check_access_methods','now',
            'Check sign-in and recovery methods through the official service. Replace affected recovery codes where supported.',
            'The report identifies authentication or recovery information.',active & RECOVERY)
    if direct or active & CREDENTIALS:
        questions.append('mfa_enabled')
        if context.mfa_enabled != 'yes':
            add('enable_mfa','soon',
                'Check whether multi-factor authentication is enabled. Turn it on if available and currently off.',
                'An extra sign-in check can help protect the account.',
                active & CREDENTIALS,signal=direct)
    if historical & CREDENTIALS and not direct:
        add('review_history','monitor' if context.suspicious_activity=='no' else 'soon',
            'Check account activity since the incident. Report anything unfamiliar through the official service.',
            'Earlier use may still need checking after revocation.' if (historical-active) & CREDENTIALS
            else 'Your sign-in history may show activity you did not authorize.',
            historical & CREDENTIALS)
    if active & PAYMENT:
        add('financial_review','now',
            'Review account and card transactions. Report unauthorized activity immediately through your financial institution’s official channels.',
            'The reported information includes financial or payment records.',active & PAYMENT)
    if active & CONTACT:
        add('verify_messages','soon' if targeting else 'monitor',
            'Open the official app or website independently to verify unexpected messages. Avoid links in those messages.',
            'Linked data could make a message sound convincing.' if targeting else
            'The report includes contact information.', (active & CONTACT) | targeting)
    private = {f for f in active if OWNER[f] in GROUPS}
    covered = {idx for row in actions.values() for idx in row['basis_indices']}
    remaining = {f for f in active if refs[f] not in covered}
    if private or remaining:
        add('verify_scope','soon',
            'Ask the organization through its official channels which records were affected and what help is available.',
            'The report does not identify which records belong to you.',private | remaining)
    output = dict(
        version='M6-1.0', incident_status=risk['status'],
        scope='Follow the breach advice if your records were involved. Check unfamiliar activity even if you are unsure.',
        questions=[dict(id=k, text=QUESTIONS[k], choices=list(CHOICES)) for k in questions
                   if getattr(context,k)=='unknown'],
        actions=sorted(actions.values(), key=lambda a: PRIORITY.index(a['priority'])),
        review_required=risk['status']!='draft')
    return explain(output, risk, context)
