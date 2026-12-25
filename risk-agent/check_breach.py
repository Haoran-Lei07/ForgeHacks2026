"""A live test uses only synthetic examples. Run --list to preview it offline."""
import argparse
import json
import sys
import time

from ai import agent, model
from cases import evaluate, scenarios
from cases_m5 import extra, evaluate_risk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--suite', choices=['all','v2','m4','m5','original'], default='original')
    selection.add_argument('--retest', action='store_true',
                           help='Check case 33, then remaining M5, then original cases')
    selection.add_argument('--release', action='store_true',
                           help='Run M5 first, then all 27 original cases only if M5 passes')
    selection.add_argument('--case', type=int, nargs='+', help='Rerun only these case numbers')
    selection.add_argument('--first', type=int, nargs='+',
                           help='Run these cases first, then the rest only if they all pass')
    parser.add_argument('--list', action='store_true', help='Preview cases without making requests')
    args = parser.parse_args()
    tests = dict(enumerate(scenarios()+extra(), 1))
    ids = {'all':list(tests), 'v2':list(tests)[:8], 'm4':list(tests)[8:27], 'm5':list(tests)[27:], 'original':list(tests)[:27]}[args.suite]
    if args.release:
        args.first = list(tests)[27:]
    priority = list(dict.fromkeys(args.case or args.first or ()))
    if not set(priority) <= set(tests):
        parser.error('Unknown case. Use --list for case numbers.')
    if args.case:
        ids = priority
    if args.first:
        ids = priority + [i for i in ids if i not in priority]
    checkpoints = {len(priority)} if args.first else set()
    if args.retest:
        first = [33]
        new = list(tests)[27:]
        ids = first + [i for i in new if i not in first] + list(tests)[:27]
        checkpoints = {len(first), len(new)}
    limit = sum(len(tests[i].incident['reports'])+1 for i in ids)
    print(f'{"PREVIEW" if args.list else "LIVE"} | {model.MODEL} | {len(ids)} synthetic incidents | up to {limit} paid requests')
    if args.first:
        budget = sum(len(tests[i].incident['reports'])+1 for i in priority)
        print(f'First {priority} | up to {budget} requests. Continue only if all pass.')
    if args.retest:
        for stop in sorted(checkpoints):
            budget = sum(len(tests[i].incident['reports'])+1 for i in ids[:stop])
            unit = 'case' if stop == 1 else 'cases'
            print(f'Check after {stop} {unit} | up to {budget} cumulative requests. Continue only if all pass.')
    if args.list:
        for i in ids:
            print(f'{i:02d}  {tests[i].title}')
        return 0
    model.prompt_for_key()
    failed, observed = [], []
    started = time.monotonic()
    completed = 0
    for i in ids:
        if completed in checkpoints and failed:
            print(f'Stopped after priority cases. {len(ids)-completed} remaining cases were not run.')
            break
        case = tests[i]
        print(f'[{i:02d}] {case.title} ... ', end='', flush=True)
        diagnostics = []
        with model.verified_models() as names:
            result = agent.analyze_incident(case.incident, mode='openai',
                                            on_rejection=diagnostics.append)
        if not names:
            raise RuntimeError('No verified OpenAI response')
        observed.extend(names)
        completed += 1
        errors = evaluate(case, result) + evaluate_risk(i,result)
        if errors:
            failed.append(i)
            if not result['assessment']['categories']:
                # A blocked submission has no accepted evidence to grade.
                # Preserve the failure and show the validation error directly.
                print('FAIL | blocked submission | ' + result['assessment'].get('reason', 'unknown'))
            else:
                print('FAIL | '+' | '.join(errors))
            if i>27:
                print('M5 review',result['risk'].get('review_reasons',[]))
            for diagnostic in diagnostics:
                print('Synthetic case detail | ' + json.dumps(diagnostic, ensure_ascii=True))
            print(json.dumps({'activity':result['activity'], 'assessment_reason':result['assessment'].get('reason'),
                              'by_verdict':result['assessment']['by_verdict']},ensure_ascii=False))
        else:
            print('PASS')
    print(f'{completed-len(failed)}/{completed} passed in {time.monotonic()-started:.1f}s'
          f' | {len(observed)} requests | {", ".join(sorted(set(observed)))}')
    if failed:
        print('Retry failures: python3 check_breach.py --case', *failed)
    return int(bool(failed))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, OSError) as exc:
        sys.exit(f'Stopped: {exc}')
