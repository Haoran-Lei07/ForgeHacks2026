"""Command line interface, with JSON output by default."""
import argparse
import json
from pathlib import Path

from ai.agent import analyze_incident
from ai.catalog import catalog
from ai.model import prompt_for_key


def summary(result):
    assessment = result['assessment']
    print(result['incident_id'], '|', result['mode'], '|', assessment['status'])
    print(' -> '.join(result['activity']))
    if assessment.get('reason'):
        print(assessment['reason'])
    if result['unread_ids']:
        print('Unread:', ', '.join(result['unread_ids']))
    risk = result['risk']
    if risk['status'] != 'unavailable':
        print('M5 |',risk['status'])
        for view in ('current','original'):
            for audience in ('individual','organization'):
                rating = risk[view][audience]
                print(view, audience, rating['band'] or rating['reason'])
        for update in risk['updates']:
            print(update['field'],update['reason'])
        for scenario in risk['scenarios']:
            print('Conditional',scenario['assumption'],scenario['contributor']['fields'],
                  scenario['changed_dimensions'])
        for reason in risk['review_reasons']:
            print('Review',reason)
    for group in assessment['categories'].values():
        if not group['types']:
            continue
        print(f"\n{group['label']} | {group['verdict']}")
        for item in group['types'].values():
            flags = ', '.join(item['forms'])
            if item['needs_review']:
                flags += ' [review]'
            print(f"  {item['label']}  {item['verdict']}  {flags}".rstrip())
            for e in item['evidence']:
                print(f"    [{e['source_id']} #{e['passage']}] {e['verdict']} — {e['quote']}")


def main():
    parser = argparse.ArgumentParser(description='Assess short public breach reports')
    parser.add_argument('mode', choices=['demo','openai','ollama'], nargs='?', default='demo')
    parser.add_argument('--file', type=Path, help='Incident JSON file')
    parser.add_argument('--catalog', action='store_true', help='Show the supported types offline')
    parser.add_argument('--summary', action='store_true', help='Show only reported types and evidence')
    args = parser.parse_args()
    if args.catalog:
        print(json.dumps(catalog(), indent=2, ensure_ascii=False))
        return
    path = args.file or Path(__file__).with_name('example.json')
    data = json.loads(path.read_text(encoding='utf-8'))
    if args.mode == 'openai':
        prompt_for_key()
    result = analyze_incident(data, args.mode)
    if args.summary:
        summary(result)
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError) as exc:
        raise SystemExit(f'Run failed: {exc}')
