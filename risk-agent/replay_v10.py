"""Replay private V10 tool decisions without calling a provider or writing to any queue."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
from unittest.mock import patch

import bridge
from ai.model import tool_call


@contextmanager
def scripted(responses):
    pending = dict(responses)
    calls = []

    def answer(mode, history, tools, step):
        name = tools[0]["function"]["name"]
        if name not in pending:
            raise ValueError("Unexpected offline call")
        calls.append(name)
        return tool_call(step, name, pending.pop(name))

    with patch("ai.model.choose_action", side_effect=answer), \
            patch("ai.model.urlopen", side_effect=AssertionError("Offline only")):
        yield calls
        if pending:
            raise ValueError("Unused scripted response")


def replay(job, responses):
    diagnostics = {}
    with scripted(responses) as calls:
        report, reason = bridge.assess(job, diagnostics=diagnostics, policy="v10")
    bridge.REPORT2.validate(report)
    return dict(mode="offline", reason=reason, calls=calls, diagnostics=diagnostics, report=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        result = replay(**json.loads(args.fixture.read_text(encoding="utf-8-sig")))
    except Exception as exc:
        parser.exit(1, f"Invalid replay ({type(exc).__name__}). Check the job and tool decisions.\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
