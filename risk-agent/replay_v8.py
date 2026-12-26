"""Replay one synthetic or privately archived v2 job offline. Never submit a callback."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from jsonschema import Draft202012Validator

import bridge
from ai.model import tool_call


def replay(job, decisions, votes=None, clarification=None, *, allow_partial=False):
    """Validate scripted responses against the tools actually offered by this build."""
    bridge.JOB2.validate(job)
    script = {"finish": decisions, "review_claims": votes, "classify_term": clarification}
    calls = []
    details = {}

    def provider(mode, history, tools, step):
        tool = tools[0]["function"]
        name = tool["name"]
        if name == "read_report":
            args = {"id": job["evidence"][step]["id"]}
        else:
            args = script.pop(name, None)
            if args is None:
                raise ValueError("Missing offline response for " + name)
        Draft202012Validator(tool["parameters"]).validate(args)
        calls.append(name)
        return tool_call(step, name, args)

    with patch("ai.model.choose_action", side_effect=provider), \
            patch("ai.model.urlopen", side_effect=AssertionError("offline only")):
        report, reason = bridge.assess(job, diagnostics=details, allow_partial=allow_partial, policy="v9")
    bridge.REPORT2.validate(report)
    return dict(mode="offline", calls=calls, reason=reason, diagnostics=details, report=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args()
    try:
        record = json.loads(args.fixture.read_text(encoding="utf-8"))
        output = replay(**record)
    except Exception as exc:
        # Never include fixture contents, response arguments or credentials.
        parser.exit(1, f"Invalid offline replay ({type(exc).__name__}). Check fixture and schema.\n")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
