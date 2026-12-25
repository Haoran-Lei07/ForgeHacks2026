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
ENDPOINT = "https://api.openai.com/v1/chat/completions"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(NoRedirect()).open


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
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise ValueError("Missing OPENAI_API_KEY")
        headers["Authorization"] = "Bearer " + key
        finishing = tools[0]["function"]["name"] == "finish"
        body.update(model=MODEL, tool_choice="required", parallel_tool_calls=False,
                    store=False, max_completion_tokens=8192 if finishing else 256)
    elif mode == "ollama":
        url = "http://127.0.0.1:11434/v1/chat/completions"
        body.update(model="qwen3:4b", temperature=0)
    else:
        raise ValueError("Unknown model mode")
    request = Request(url, data=json.dumps(body).encode(), headers=headers)
    try:
        with urlopen(request, timeout=120) as response:
            data = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Model request failed (HTTP {exc.code}). Check access and setup.") from None
    if not isinstance(data, dict):
        raise RuntimeError("Invalid model response")
    if mode == "openai":
        name = data.get('model')
        if not isinstance(name, str) or not re.fullmatch(
                re.escape(MODEL) + r'(?:-\d{4}-\d{2}-\d{2})?', name):
            raise RuntimeError("Missing or unexpected model in OpenAI response")
        if _observed.get() is not None:
            _observed.get().append(name)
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
