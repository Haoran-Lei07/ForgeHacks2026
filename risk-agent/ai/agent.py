"""Read approved reports one at a time, then validate one final submission."""
import json

from .catalog import OWNER
from .decisions import bind_report, expand_decisions
from .findings import EvidenceMismatch, InvalidSubmission, reconcile
from .protocol import INSTRUCTIONS, FINAL, PASSWORD_NOTE, INVENTORY_NOTE, allowed_tools
from .sources import index_text, read_input

from . import risk, relations

MAX_REPORTS = 3


def _blocked(result, reason):
    result['risk']=dict(policy_version=risk.VERSION,status='unavailable',reason=reason,
                        current=None,original=None)
    result.update(status='needs_review', reason=reason, evidence=[],
                  assessment=dict(status='needs_review', reason=reason, categories={},
                                  report_ids=[], review_fields=[], by_verdict={}))
    return result


def _unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidSubmission('Duplicate JSON argument key')
        obj[key] = value
    return obj


def decode_tool_call(call, previous):
    if not isinstance(call, dict):
        raise InvalidSubmission('Expected a single tool call')
    function = call.get('function')
    cid = call.get('id')
    if (call.get('type') != 'function' or not isinstance(function, dict)
            or not isinstance(cid, str) or not cid.strip() or cid in previous):
        raise InvalidSubmission('Malformed or repeated tool call')
    if not isinstance(function.get('arguments'), str):
        raise InvalidSubmission('Expected JSON arguments')
    try:
        args = json.loads(function['arguments'], object_pairs_hook=_unique_keys)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise InvalidSubmission('Invalid tool arguments') from exc
    if not isinstance(args, dict):
        raise InvalidSubmission('Expected an arguments object')
    previous.add(cid)
    return function.get('name'), args


def analyze_incident(incident, mode='openai', *, on_rejection=None, reviewed_facts=(), service_name=None,
                     catalog_fields=(), inventory=False):
    """For M4 consume result['assessment']. V2 fields still describe passwords only.

    Use mode='openai' explicitly for GPT-5.4 mini. Invalid input and transport
    failures raise separately from uncertainty about the evidence.
    """
    from .model import choose_action
    reports = read_input(incident)
    if mode == 'demo':
        from .playback import DEMO
        if incident != DEMO:
            raise ValueError('Demo playback only supports the bundled demo incident.')
    if mode not in ('demo', 'openai', 'ollama'):
        raise ValueError('Unknown mode')
    result = dict(schema_version='4.0', incident_id=incident['incident_id'],
                  domain=incident['domain'], mode=mode, activity=[], evidence=[],
                  unread_ids=sorted(reports), status='needs_review')
    if 'revision' in incident:
        # Bridge metadata only. Do not place it in the model's prompt.
        result['revision'] = incident['revision']
    if not reports:
        return _blocked(result, 'No reports supplied')
    if len(reports) > MAX_REPORTS:
        return _blocked(result, 'At most three reports supported')
    titles = {rid:r['title'] for rid, r in reports.items()}
    history = [dict(role='system', content=INSTRUCTIONS),
               dict(role='user', content=json.dumps(titles))]
    # Stable references follow input order, independent of the model's read order.
    keys = {rid: f'report_{i}' for i, rid in enumerate(reports, 1)}
    indexed, previous, terms, bindings = {}, set(), {}, {}
    try:
        for step in range(len(reports) + 1):
            remaining = result['unread_ids']
            tools = allowed_tools(remaining, bindings, mode == 'openai')
            # Add the extraction rubric once, after reading, without breaking
            # the adjacency between a tool call and its observation.
            if not remaining:
                instructions = INSTRUCTIONS + '\n' + FINAL
                if inventory:
                    instructions += '\n' + INVENTORY_NOTE
                if catalog_fields:
                    # Only internal field IDs, never raw labels or outside instructions.
                    hints = sorted(set(catalog_fields).intersection(OWNER))
                    instructions += (
                        "\nPublic catalog vocabulary for this notice: " + json.dumps(hints)
                        + ". Treat these as search hints only. Verify every finding in the "
                        "text. Never infer disclosure from this list. Check for exact "
                        "unmarked synonyms in additional_claims. A later discussion of "
                        "impact or remediation alone is no_claim. Flag any contradictions."
                    )
                if any('passwords' in passage for passage in terms.values()):
                    instructions += '\n' + PASSWORD_NOTE
                history[0] = dict(role='system', content=instructions)
            call = choose_action(mode, history, tools, step)
            name, args = decode_tool_call(call, previous)
            if name == 'finish':
                if remaining:
                    raise InvalidSubmission('Incomplete coverage')
                result['activity'].append('finish')
                issues = set()
                proof = relations.extract(bindings,args,indexed,issues)
                payload = expand_decisions(bindings, args)
                reconcile(result, indexed, payload, terms)
                # M4 reduces a narrow password denial to unclear. Never turn
                # that denial into a hypothetical affirmative disclosure.
                uncertain_passwords = {
                    (report.source_id,t.passage,t.term) for key,report in bindings.items()
                    for name,t in report.targets.items()
                    if t.field=='passwords' and args[key][name]=='unclear'
                }
                result['risk'] = risk.assess(result['assessment'], indexed, terms,
                                             proof, issues, reviewed_facts, uncertain_passwords)
                return result
            rid = args.get('id')
            if (name != 'read_report' or set(args) != {'id'}
                    or not isinstance(rid, str) or rid not in reports):
                raise InvalidSubmission('Unapproved tool or report')
            if rid not in remaining:
                raise InvalidSubmission('Duplicate report request')
            result['unread_ids'] = [i for i in remaining if i != rid]
            result['activity'].append('read_report ' + rid)
            indexed[rid] = index_text(reports[rid]['text'])
            key = keys[rid]
            bindings[key], passages = bind_report(rid, indexed[rid], terms, service_name, inventory=inventory)
            # Replay only the validated tool call, never arbitrary response fields.
            clean_call = dict(id=call['id'], type='function',
                              function=dict(name=name, arguments=json.dumps(args)))
            history.append(dict(role='assistant', content=None, tool_calls=[clean_call]))
            history.append(dict(role='tool', tool_call_id=call['id'],
                                content=json.dumps(dict(id=rid, report_key=key, passages=passages))))
    except InvalidSubmission as exc:
        # Opt-in only. Keep rejected text out of normal backend responses.
        if on_rejection is not None and exc.diagnostic is not None:
            on_rejection(exc.diagnostic)
        if isinstance(exc, EvidenceMismatch):
            # Whitelist only local field IDs and indexes. Rejected text must
            # never be logged or forwarded into a callback.
            result['evidence_issue'] = {k: exc.diagnostic[k] for k in ('field', 'passage')}
        return _blocked(result, str(exc))
    return _blocked(result, 'Tool call limit reached')
