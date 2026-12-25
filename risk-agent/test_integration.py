"""Exercise CLI + HTTP response parsing with simulated tool calls, never live API calls."""
from contextlib import redirect_stdout
import io
import json
import os
import sys
import unittest
from unittest.mock import patch

from ai.catalog import OWNER, GROUPS
from ai.model import tool_call
from cases import scenarios
from check_breach import main
from test_agent import response
from test_support import wire_playback, ANSWERS


def normalized_fixture(case):
    rows = {r['id']: [] for r in case.incident['reports']}
    for key, field, verdict, form, n, term in case.evidence:
        rows[key].append(dict(field=field,term=term,verdict=verdict,passage=n,form=form))
    for i, key in enumerate(rows):
        yield tool_call(i, 'read_report', {'id':key})
    yield tool_call(len(rows),'finish',dict(reports=[
        dict(id=k,findings=v) for k,v in rows.items()]))


class Integration(unittest.TestCase):
    @patch.dict(os.environ, {'OPENAI_API_KEY':'simulated'})
    @patch.object(sys, 'argv', ['check_breach.py'])
    @patch('ai.model.urlopen')
    def test_cli(self, http):
        cases = scenarios()
        self.assertEqual(set(GROUPS), {OWNER[x[1]] for case in cases for x in case.evidence})
        self.assertEqual(len(cases),len(ANSWERS))
        replies = [response(call) for i in range(1,len(cases)+1) for call in wire_playback(i)]
        http.side_effect = replies
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(), 0, output.getvalue())
        self.assertIn(f'{len(replies)} requests | gpt-5.4-mini-2026-03-17', output.getvalue())
        self.assertEqual(http.call_count,len(replies))

    @patch.object(sys, 'argv', ['check_breach.py','--list'])
    @patch('ai.model.urlopen')
    def test_preview_is_free(self, http):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(),0)
        http.assert_not_called()

    def test_published_example(self):
        from pathlib import Path
        from ai.agent import analyze_incident
        sample = scenarios()[8]
        path = Path(__file__).with_name("example-m4.expected.json")
        expected = json.loads(path.read_text(encoding="utf-8"))
        with patch('ai.model.choose_action', side_effect=wire_playback(9)):
            observed = analyze_incident(sample.incident, 'openai')
        self.assertEqual(observed['assessment'],expected['assessment'])
