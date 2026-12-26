"""Scope of a v2 statement. These rules never establish a positive finding."""
import re

from .catalog import label
from .sources import index_text


# Only whole, independent clauses. A loose removal of "no evidence of"
# would turn an explicit denial of exposure into an affirmative claim.
_BACKGROUND = re.compile(
    r"(?:(?:we (?:have|found)|there (?:is|was)|the (?:company|provider) "
    r"(?:has|found|reported)) no (?:evidence|indication|signs?) of "
    r"(?:(?:any|actual|subsequent|further) )?(?:misuse|fraud|identity theft)"
    r"(?: of (?:the |this )?(?:(?:exposed|affected|stolen) )?(?:data|information))?"
    r"|(?:the )?(?:exact |precise )?(?:date|time|timing)(?: of (?:the )?(?:breach|incident))?"
    r" (?:is|remains) (?:unclear|uncertain|unknown)"
    r"|(?:the )?(?:exact |total )?number of (?:affected |impacted )?"
    r"(?:users|accounts|people|records) (?:is|remains) (?:unclear|uncertain|unknown)"
    r"|(?:affected )?(?:users|customers|members|subscribers|you) "
    r"(?:may|could|might) (?:receive|see) (?:suspicious|fraudulent|phishing) "
    r"(?:messages|emails|attempts|calls)"
    r"|if you have (?:any )?questions,? (?:please )?contact (?:us|support))", re.I
)
_EXCLUSION = r"(?:unaffected|not (?:affected|impacted|involved|compromised)|excluded|outside the scope)"
_MOBILE = re.compile(
    rf"(?:the )?(?:mobile|android|ios) app (?:was|is|remains) {_EXCLUSION}\.?", re.I
)
_SCRAPE = re.compile(
    r"\b(?:were|was|had been) (?:publicly )?scraped (?:from|off)\b"
    r"|\b(?:attackers?|a third party|an intruder|a researcher) scraped\b", re.I
)


def scraped(quote):
    return bool(_SCRAPE.search(quote))


def background(clause):
    return bool(_BACKGROUND.fullmatch(" ".join(clause.split()).rstrip(".!")))


def exposure_clause(quote):
    """Remove only independent non-exposure clauses for the caution scan.

    The reviewer and the citation checker still see the entire unmodified source.
    """
    clauses = re.split(r";\s*|,\s+(?:but|and|although|while)\s+", quote, flags=re.I)
    return " ".join(c for c in clauses if not background(c))


def mobile_exclusion(job, text, quote):
    """An excluded mobile app is distinct only for an explicitly affected web target."""
    if job["schema_version"] != "2.0" or not _MOBILE.fullmatch(quote):
        return False
    if re.search(r"\b(?:mobile|app|ios|android)\b", job["service"]["name"], re.I):
        return False
    domain = re.escape(job["service"]["domain"].rstrip("."))
    # Require an affirmative matching web subject in the same source.
    return any(re.fullmatch(
        rf"(?:the )?(?:website |web service )?(?:at )?{domain} "
        r"(?:suffered a (?:data )?breach|was breached|was affected by the breach)\.?",
        p.quote, re.I) for p in index_text(text))


def scope_excluded(job):
    """An explicit exclusion wins over a domain match, before any model call."""
    domain = re.escape(job["service"]["domain"].rstrip("."))
    subject = rf"(?<![\w.-]){domain}(?![\w-])"
    for row in job["evidence"]:
        text = row["excerpt"]
        for p in index_text(text):
            if mobile_exclusion(job, text, p.quote):
                continue
            if re.search(subject + rf"[^.!?\n]{{0,70}}?\b{_EXCLUSION}\b", p.quote, re.I):
                return True
            if re.search(r"\b(?:excluding|except for|did not affect|did not include|excluded)\b"
                         r"[^.!?\n]{0,55}?" + subject, p.quote, re.I):
                return True
            if re.search(r"\b(?:platform|service|website|product|site|app)\s+"
                         rf"(?:was|is|remains)\s+{_EXCLUSION}\b", p.quote, re.I):
                return True
    return False


def password_form(field, fact):
    if field != "passwords":
        return fact.get("form") or "none"
    if fact.get("form") == "hashes":
        return "hashed"
    if fact.get("form") in ("both", "plaintext"):
        return fact["form"]
    text = fact["quote"]
    if re.search(r"\bpasswords?\b[^.!?]{0,50}\bstored as \w+ hashes\b|"
                 r"\bhashes of (?:the first \d+ characters of )?(?:the )?password\b", text, re.I):
        return "hashed"
    if re.search(r"\bencrypted passwords?\b", text, re.I):
        return "encrypted"
    return fact.get("form") or "unspecified"


def excludes_mobile(job, sources):
    return any(mobile_exclusion(job, text, p.quote)
               for text in sources.values() for p in index_text(text))


def public_statement(field, facts, web_only):
    """The second reviewer sees the same public wording as the recipient."""
    noun = label(field).lower()
    if field == "passwords":
        forms = {password_form(field, f) for f in facts}
        if forms == {"hashed", "plaintext"}:
            noun = "password hashes and plaintext passwords"
        elif len(forms) == 1:
            noun = {"hashed": "password hashes", "encrypted": "encrypted passwords",
                    "plaintext": "plaintext passwords"}.get(next(iter(forms)), noun)
        if all(re.search(r"hashes of the first \d+ characters of", f["quote"], re.I)
               for f in facts) and forms == {"hashed"}:
            noun = "hashes of partial passwords"
        for pattern, qualifier in ((r"social logins?", "social login"),
                                   ("single sign-on", "single sign-on")):
            if all(re.search(r"passwords?[^.!?]{0,120}not using " + pattern, f["quote"], re.I)
                   for f in facts):
                noun += " for accounts without " + qualifier
    prefix = ("The notice reports scraping of " if all(scraped(f["quote"]) for f in facts)
              else "The incident involved exposure of ")
    scope = " on the website, excluding the mobile app" if web_only else ""
    return prefix + noun + scope + "."
