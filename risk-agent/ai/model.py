"""One action at a time. Live requests never fall back to another provider."""
from contextlib import contextmanager
from contextvars import ContextVar
import getpass
import json
import os
import re
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

MODEL = "gpt-5.4-mini"
REVIEW_TOOLS = ("inventory_risks", "verify_risks", "resolve_risks")
ENDPOINT = "https://api.openai.com/v1/chat/completions"


class ProviderError(RuntimeError):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Model request failed (HTTP {status}). Check access and setup.")


def responses_body(history, tools, finishing):
    inputs = []
    for msg in history:
        role = msg["role"]
        if role in ("system", "user"):
            inputs.append(dict(role=role, content=msg["content"]))
        elif role=="assistant":
            for call in msg["tool_calls"]:
                inputs.append(dict(type="function_call", call_id=call["id"], **call["function"]))
        elif role=="tool":
            inputs.append(dict(type="function_call_output", call_id=msg["tool_call_id"], output=msg["content"]))
        else:
            raise ValueError("Unexpected tool history")
    detailed = tools[0]["function"]["name"] in REVIEW_TOOLS
    return dict(model=MODEL, input=inputs, tools=[dict(type="function", **t["function"]) for t in tools],
                store=False, reasoning={"effort":"none"}, tool_choice="required",
                parallel_tool_calls=False, max_output_tokens=12288 if detailed else (2048 if finishing else 350))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(NoRedirect()).open


_attempts = ContextVar("request_counters", default=None)


@contextmanager
def count_requests():
    """Count attempted OpenAI calls per tool, including failed requests."""
    counters = {}
    token = _attempts.set(counters)
    try:
        yield counters
    finally:
        _attempts.reset(token)


_observed = ContextVar('observed_response_models', default=None)


@contextmanager
def verified_models():
    """Capture model IDs for one test run, without storing keys, content or usage."""
    names = []
    token = _observed.set(names)
    try:
        yield names
    finally:
        _observed.reset(token)


def prompt_for_key():
    """CLI only. Never echo keys or write them to a configuration file."""
    if not os.getenv('OPENAI_API_KEY'):
        if not sys.stdin.isatty():
            raise ValueError('Set OPENAI_API_KEY before using OpenAI.')
        key = getpass.getpass('OpenAI API key (hidden for this run): ').strip()
        if not key:
            raise ValueError('Cancelled.')
        os.environ['OPENAI_API_KEY'] = key


def tool_call(step, name, arguments):
    return {"id": f"call_{step}", "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments)}}


def choose_action(mode, history, tools, step):
    if mode == 'demo':
        from .playback import play
        return play(step)
    headers = {"Content-Type": "application/json"}
    body = {"messages": history, "tools": tools}
    if mode == "openai":
        url = ENDPOINT
        key = os.getenv("RISK_AGENT_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not key:
            raise ValueError("Missing OPENAI_API_KEY")
        headers["Authorization"] = "Bearer " + key
        detailed = tools[0]["function"]["name"] in REVIEW_TOOLS
        finishing = detailed or tools[0]["function"]["name"] in ("finish", "review_claims")
        body.update(model=MODEL, tool_choice="required", parallel_tool_calls=False,
                    store=False, max_completion_tokens=12288 if detailed else (8192 if finishing else 256))
    elif mode == "ollama":
        url = "http://127.0.0.1:11434/v1/chat/completions"
        body.update(model="qwen3:4b", temperature=0)
    else:
        raise ValueError("Unknown model mode")
    responses = mode == "openai" and os.getenv("RISK_API")=="responses"
    if responses:
        url = "https://api.openai.com/v1/responses"
        body = responses_body(history, tools, finishing)
    request = Request(url, data=json.dumps(body).encode(), headers=headers)
    counts = _attempts.get()
    if mode == "openai" and counts is not None:
        stage = tools[0]["function"]["name"]
        if stage not in ("read_report", "finish", "review_claims", "classify_term", *REVIEW_TOOLS):
            stage = "other"
        counts[stage] = counts.get(stage, 0) + 1
    try:
        with urlopen(request, timeout=120) as response:
            data = json.load(response)
    except HTTPError as exc:
        raise ProviderError(exc.code) from None
    if not isinstance(data, dict):
        raise RuntimeError("Invalid model response")
    if mode == "openai":
        name = data.get('model')
        if not isinstance(name, str) or not re.fullmatch(
                re.escape(MODEL) + r'(?:-\d{4}-\d{2}-\d{2})?', name):
            raise RuntimeError("Missing or unexpected model in OpenAI response")
        if _observed.get() is not None:
            _observed.get().append(name)
    if responses:
        if data.get("status")!="completed":
            raise RuntimeError("Incomplete response")
        calls=[item for item in data["output"] if item.get("type")=="function_call"]
        if len(calls)!=1:
            return None
        call=calls[0]
        return dict(type="function",id=call["call_id"],function=dict(name=call["name"],arguments=call["arguments"]))
    choices = data.get('choices')
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return None
    choice = choices[0]
    if choice.get("finish_reason") in ("length", "content_filter"):
        return None
    message = choice.get("message")
    if not isinstance(message, dict) or message.get("refusal"):
        return None
    calls = message.get("tool_calls")
    return calls[0] if isinstance(calls, list) and len(calls) == 1 else None
