"""Offline M7 rehearsal with local HTTP, the team fixture and scripted choices."""
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import queue
import socket
import tempfile
import threading
import time
from unittest.mock import patch
import httpx
import uvicorn
import service
from ai.model import tool_call
from bridge import ROOT, REPORT


def main():
    job = json.loads((ROOT/'job.json').read_text())
    calls = [tool_call(0,'read_report',{'id':job['evidence'][0]['id']}),
             tool_call(1,'finish',dict(report_1=dict(
                       p1_email_addresses='exposed',additional_claims=[])))]
    delivered = queue.Queue()

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path!='/internal/v1/analysis-results' or self.headers.get('Authorization')!=service.AUTH:
                self.send_error(403)
                return
            delivered.put(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(dict(job_id=job["job_id"],accepted=True)).encode())

        def log_message(self,*args):
            pass

    with ExitStack() as stack:
        tmp = stack.enter_context(tempfile.TemporaryDirectory())
        stack.enter_context(patch.object(service,'DB',Path(tmp)/'rehearsal.sqlite'))
        stack.enter_context(patch.dict('os.environ',OPENAI_API_KEY='offline'))
        stack.enter_context(patch('ai.model.urlopen',side_effect=AssertionError('offline')))
        choices = stack.enter_context(patch('ai.model.choose_action',side_effect=calls))
        sink = stack.enter_context(HTTPServer(('127.0.0.1',0),Receiver))
        threading.Thread(target=sink.serve_forever,daemon=True).start()
        stack.callback(sink.shutdown)
        callback = f'http://127.0.0.1:{sink.server_port}/internal/v1/analysis-results'
        stack.enter_context(patch.object(service,'CALLBACK',callback))
        sock = stack.enter_context(socket.socket())
        sock.bind(('127.0.0.1',0))
        url = f'http://127.0.0.1:{sock.getsockname()[1]}/internal/v1/analysis-jobs'
        server = uvicorn.Server(uvicorn.Config(service.app,log_level='error'))
        thread = threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        stack.callback(thread.join,5)
        stack.callback(setattr,server,'should_exit',True)
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        headers = {'Authorization':service.AUTH,'Idempotency-Key':job['job_id']}
        with httpx.Client(trust_env=False,headers=headers) as c:
            first = c.post(url,json=job)
            assert first.status_code==202 and first.json()=={'job_id':job['job_id']}
            report = delivered.get(timeout=6)
            REPORT.validate(report)
            assert report['status']=='verified' and report['job_id']==job['job_id']
            retry = c.post(url,json=job)
            assert retry.status_code==200 and retry.json()==report and choices.call_count==2
            print(json.dumps(report,indent=2))
            print('PASS | local HTTP 202, callback and duplicate 200 | simulated model and backend')


if __name__=='__main__':
    main()
