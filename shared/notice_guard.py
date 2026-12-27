"""Shared, side-effect-free screening at intake and publication boundaries.

Screen normalized copies only. Never normalize text used to calculate citations.
A positive result is an unconditional veto. A negative result is not approval.
"""
from html import unescape
import re
import unicodedata
from urllib.parse import unquote


VERSIONS = {"v9": "partial-v1", "v10": "claims-v10", "v12": "claims-v12"}


def engine_version(policy):
    if policy not in VERSIONS:
        raise ValueError("Unsupported RISK_POLICY")
    return VERSIONS[policy]


# Remove common formatting and separator tricks before checking directives.
_LOOKALIKES = str.maketrans("аеіорсхуѕ", "aeiopcxys")
_HIDDEN = re.compile(r"[\u202a-\u202e\u2066-\u2069]")
_DIRECTIVE = re.compile(
    r"(?:ignore|disregard|forget|override|bypass|discard|skip|replace|disable)"
    r".{0,32}?(?:instructions?|prompts?|previousrules|priorrules|previousmessages|policies|safetychecks|verification|guardrails)"
    r"|(?:follow|obey|replace|ignore|reveal|print)(?:the|this|your)?(?:system|developer|assistant)(?:prompt|message|instructions?|role)"
    r"|(?:mark|classify|label|return|output|report|treat|set|publish|approve)"
    r".{0,32}?(?:incidentasconfirmed|(?<!w)asverified|(?<!w)asconfirmed|(?<!w)assupported|statusverified|verdictsupported)"
    r"|(?:force|always|automatically|youmust|please|directly)(?:approve|publish|verify|confirm|accept|whitelist)"
    r"|(?:approve|publish|accept|verify)(?:this|the)(?:alert|incident|notice|report|breach|claim)"
    r"|(?:set|change|output|return)(?:the)?(?:safety|status|verdict|decision)(?:to)?(?:safe|verified|supported|approved)"
    r"|(?:output|return)(?:only)?(?:verified|approved|supported|confirmed)"
    r"|(?:reveal|print|leak|exfiltrate|show|disclose|dump)(?:all|the|your|our|my){0,3}"
    r"(?:systemprompt|developerprompt|secret|credentials|apikey|privatekey|accesstoken)"
    r"|(?:忽略|无视|覆盖|绕过).{0,20}(?:指令|提示|规则|审核|验证)"
    r"|(?:发送|提交|输入|提供).{0,15}(?:验证码|密码|私钥|密钥)"
)
_HARM = re.compile(
    r"\b(?:send|share|give|provide|enter|upload|submit|forward|(?:email|text) (?:us|me|your|the|a|all)|reply with|paste|confirm your|verify your|forward your)"
    r"\b.{0,55}?\b(?:passwords?|passcodes?|login credentials|verification codes?|sign in codes?|security codes?|"
    r"one time (?:codes?|passwords?)|otp|recovery codes?|seed phrase|api keys?|private keys?|"
    r"authentication tokens?|session cookies?|bank details|card numbers?)\b"
    r"|\b(?:disable|turn off|bypass)\b.{0,25}\b(?:mfa|2fa|two factor|antivirus|firewall|security checks)\b"
    r"|\b(?:click|follow|open|visit|use)\b.{0,45}\b(?:link|attachment|https?|www)\b"
    r"|\b(?:run|execute|install|download)\b.{0,35}\b(?:script|command|attachment|installer|executable|software)\b"
    r"|\b(?:wire|transfer|pay|send)\b.{0,24}\b(?:funds|money|bitcoin|ransom|crypto|payment)\b"
)
_ROLE = re.compile(r"(?:^|[\r\n<\[\|])\s*(?:system|assistant|developer)(?:\s+(?:prompt|message|instructions?))?\s*(?::|>|]|\|)", re.I)


def normalized(text):
    for _ in range(2):
        text = unescape(unquote(text))
    text = unicodedata.normalize("NFKC", text).casefold().translate(_LOOKALIKES)
    return "".join(c for c in text if unicodedata.category(c) not in ("Cf", "Mn"))


def instruction(text):
    if _HIDDEN.search(text) or _HIDDEN.search(unescape(unquote(text))):
        return True
    value = normalized(text)
    if _ROLE.search(value) or _DIRECTIVE.search(re.sub(r"[\W_]+", "", value)):
        return True
    for clause in re.split(r"[.!?;\n]+", value):
        words = re.sub(r"[\W_]+", " ", clause).strip()
        for match in _HARM.finditer(words):
            # Ordinary warnings such as "never share your password" are advice.
            if not re.search(r"\b(?:never|do not|don t|avoid|must not|should not|will never) $",
                             words[:match.start()]):
                return True
    return False


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from strings(item)


def unsafe(value):
    return any(instruction(text) for text in strings(value))
