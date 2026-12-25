"""Plain-language, provider-independent action details. No report text is rendered."""
from .catalog import label

# Short title, ordered steps, observable completion and limits.
GUIDES = {
    'secure_account': (
        'Check access to your account',
        ['Open the app you normally use or type the service’s known address.',
         'If you cannot sign in, use its account recovery option or contact official support.',
         'If you can sign in, review recent activity and report anything you did not do.'],
        'You can sign in and have reported any activity you did not recognize.',
        'The cause may still be unknown. Check your recovery details next.'),
    'check_recovery': (
        'Check where recovery messages go',
        ['Open the account’s security settings and find the recovery email and phone number.',
         'Confirm you control a recovery method before removing any unfamiliar ones.',
         'If you cannot correct the details, contact the service through its official support page.'],
        'Every listed recovery method belongs to you and you can use it.',
        'Someone who signed in earlier may still be signed in.'),
    'secure_password': (
        'Set a new password for this account',
        ['Open the service directly and find the password setting.',
         'Choose a long password you use only here. A password manager can generate and save one.',
         'Save the change and check for confirmation from the service.'],
        'The service confirmed the change and you have the new password stored securely.',
        'Other accounts using the old password still need a separate change.'),
    'other_passwords': (
        'Check other accounts for the old password',
        ['Check your password manager or recall where else you used that password. Keep the list private.',
         'Open each relevant service directly. Start with your email account if it used the same password.',
         'Set a different password for each account. Never send the old password to a checking service.'],
        'You checked for reuse and replaced the old password everywhere you found it.',
        'Accounts you missed may still use the old password.'),
    'end_sessions': (
        'Sign out on other devices',
        ['Make sure you can sign back in and have access to your recovery method.',
         'Look for devices or active sessions in security settings. A session is an existing sign-in.',
         'Choose sign out everywhere if available. If you cannot end an unfamiliar sign-in, contact official support.'],
        'The service confirmed sign-out or the device list shows only sign-ins you recognize.',
        'Signing out cannot undo activity or data copying that already happened.'),
    'check_access_methods': (
        'Check how you sign in and recover access',
        ['Open the service’s security settings. Review sign-in methods and backup options.',
         'If backup codes were affected, use the service’s replacement option and store the new set privately.',
         'Ask official support about any affected method you cannot replace yourself.'],
        'You recognize every sign-in method and the service confirms affected access methods were replaced or disabled.',
        'Replacing a recovery method may leave earlier sign-ins active.'),
    'enable_mfa': (
        'Add a second sign-in check',
        ['Find two-step verification or multi-factor authentication in account settings.',
         'If available and currently off, follow the setup instructions using a method you control.',
         'Save any backup codes privately. If the option is missing, check the service’s help page.'],
        'The security settings show that the extra check is on.',
        'An extra check protects future sign-ins. It may leave existing sessions open.'),
    'review_history': (
        'Review recent account activity',
        ['Open recent activity or sign-in history in the official app.',
         'Check devices, times and account changes since the incident.',
         'Report anything unfamiliar through the service. Ask support if the history is unavailable.'],
        'You reviewed the available history and reported anything unfamiliar.',
        'An empty history does not prove that no one accessed the account.'),
    'financial_review': (
        'Check for payments you did not make',
        ['Open your bank or card app directly. Review recent transactions and statements.',
         'Report unfamiliar transactions immediately using the app or the number on your card.',
         'Follow the institution’s instructions and keep any case number private.'],
        'You checked the statements available to you and reported any unauthorized transactions.',
        'More transactions may appear later. Keep reviewing new statements.'),
    'verify_messages': (
        'Verify unexpected messages independently',
        ['Pause before clicking a link, opening an attachment or replying.',
         'Open the official app yourself or call a number you already trust.',
         'Check whether the request is genuine. Never share a sign-in code with a caller.'],
        'You verified the request independently or reported and ignored it.',
        'A convincing message can include real details about you. Repeat this check for future requests.'),
    'verify_scope': (
        'Find out which records were involved',
        ['Open the organization’s official breach notice through its website.',
         'Check whether the notice identifies your account or group and the specific records involved.',
         'If unclear, ask the organization’s privacy or support team what applies to you.'],
        'You know which records were affected or have a follow-up arranged with the organization.',
        'While you wait, treat your own exposure as unconfirmed. A general notice may cover several groups.')
}


def explain(output, risk, context):
    """Enrich an ephemeral plan, preserving every action ID and M5 reference."""
    actions = output['actions']
    direct = context.suspicious_activity == 'yes'
    if direct:
        summary = 'You noticed unfamiliar activity. Check your account now. The cause is still unknown.'
    elif risk['status'] == 'unavailable':
        summary = 'We could not assess this incident. Check the organization’s official notice for updates.'
    elif actions:
        summary = 'The report describes a breach. It does not tell us whether your own records were affected.'
    elif risk['current']['organization']['level']:
        summary = 'The report describes an impact on the organization. We could not establish an impact on individuals.'
    else:
        summary = 'We do not have enough evidence to recommend a specific personal action. Check for an updated notice.'
    if risk['status']=='needs_review' and not direct and actions:
        summary += ' Some details still need review.'
    output['summary'] = summary
    output['first_action_id'] = actions[0]['id'] if actions else None
    output['privacy_note'] = 'You can skip any question. Never enter passwords, account numbers or verification codes here.'
    for a in actions:
        title, steps, done, limits = GUIDES[a['id']]
        if a['id']=='secure_password' and direct and context.password_changed=='yes':
            title = 'Check when the unfamiliar activity happened'
            steps = ['Compare the activity time with your last password change.',
                     'If you suspect access after that change, replace the password again through the official service.',
                     'If you cannot tell when it happened, ask official support to help review it.']
            done = 'You checked the timing and addressed any suspected access after the change.'
        if a['id']=='other_passwords' and context.password_reused=='yes':
            title = 'Replace the old password on other accounts'
        if a['id']=='secure_password' and context.password_reused=='no':
            limits = 'Changing the password may leave existing sign-ins active.'
        if a['id']=='review_history' and context.suspicious_activity=='no':
            title = 'Keep an eye on account activity'
        if a['id']=='end_sessions' and not direct:
            a['reason'] = 'The report describes exposed sign-in data. We cannot confirm that every affected sign-in has ended.'
        if a['id']=='check_access_methods':
            a['reason'] = 'The report mentions information used to sign in or recover access.'
        if a['id']=='verify_messages' and a['priority']=='soon':
            a['reason'] = 'The report links contact details to other records. Someone could use those details to make a message sound genuine.'
        evidence = []
        for i in a['basis_indices']:
            row = risk['basis'][i]
            for cite in row['citations']:
                if not isinstance(cite.get('source_id'), str) or type(cite.get('passage')) is not int:
                    output['review_required'] = True
                    continue
                for field in row['fields']:
                    ref = dict(field=field, label=label(field), source_id=cite['source_id'],
                               passage=cite['passage'])
                    if ref not in evidence:
                        evidence.append(ref)
        a.update(title=title, steps=list(steps), done_when=done, remaining_risk=limits,
                 evidence=evidence)
    return output
