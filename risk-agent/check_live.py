"""Run the bundled synthetic job once with local field diagnostics."""
import json
from ai.model import prompt_for_key
from ai.agent import analyze_incident
from bridge import ROOT, inputs, project
from ai.notice_review import anchored
from ai.sources import index_text


def main():
    job = json.loads((ROOT/'job.json').read_text())
    inc = inputs(job)
    passages = {(r['id'], p.number):p for r in inc['reports'] for p in index_text(r['text'])}
    print('LIVE | gpt-5.4-mini | bundled job | up to 2 paid requests')
    prompt_for_key()
    result = analyze_incident(inc, mode='openai', service_name=job['service']['name'])
    report, why = project(job,result)
    print(json.dumps(report,indent=2))
    print('Verification:',why)
    if why != 'supported':
        assessment = result['assessment']
        print('Review:',assessment.get('reason'),result['risk'].get('review_reasons',[]))
        for group in assessment['categories'].values():
            for field,item in group['types'].items():
                print(field,item['verdict'], 'citation checks:',
                      [anchored(field,f,passages) for f in item['evidence']])


if __name__ == '__main__':
    main()
