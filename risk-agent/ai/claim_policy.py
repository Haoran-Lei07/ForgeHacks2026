"""Project votes onto the existing public report and scoring contracts."""
from collections import defaultdict
import re

from . import risk
from .catalog import label
from .claim_review import FORMS, POPULATIONS, reference, verify
from .citations import candidates
from .decisions import direct_statement
from .grounding import context_only
from .guidance import GUIDES
from .notice_safety import contradicted, supports_field
from .notice_review import trusted_notice
from .personalization import PRIORITY, recommend
from .sources import index_text


def qualifies(verified, unverified):
    """V12. Unresolved findings affect scope only."""
    return verified > 0


def qualifies_v10(verified, unverified):
    """Strict boundary with no rounding, even for small inventories."""
    return verified > 0 and 100 * unverified < 55 * (verified + unverified)


def explicit_exclusion(job):
    """Only a standalone exclusion of the actual target can stop review early."""
    target = re.escape(job["service"]["domain"].rstrip("."))
    return any(re.fullmatch(
        rf"(?:{target}|the main platform|the watched service) (?:was|is) "
        r"(?:unaffected|not (?:affected|impacted|involved|compromised))\.?", p.quote, re.I)
        for e in job["evidence"] for p in index_text(e["excerpt"]))


def origin_ok(job):
    rows = job["evidence"]
    if job["demo"]:
        return len(rows) == 1 and rows[0]["source"] == "demo_fixture"
    return (rows[0]["source"] == "hibp" and all(trusted_notice(job, e) for e in rows)
            and all(e["origin_id"].strip() for e in rows))


def facts_for(job, item, refs, passages, *, v12=False):
    """A bad alternative never destroys an independently valid citation."""
    facts = {}
    for ref in refs:
        p = reference(ref, passages)
        if not p or context_only(p.quote):
            continue
        field = item.field
        term = ref["term"]
        if v12 and (not supports_field(p, term, item.population)
                    or contradicted(passages.values(), term)):
            continue
        if not re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", p.quote):
            continue
        # Reject direct contradictions and obvious substitutions. New vocabulary
        # may be resolved semantically, provided both reads point at it.
        local = candidates(p.quote, inventory=True)
        named = candidates(term, inventory=True)
        if direct_statement(p.quote, local) == "ruled_out":
            continue
        if named and field not in named:
            continue
        if not any(c.isalnum() for c in term):
            continue
        if term not in local.get(field, ()) and term != item.mention and field not in named:
            continue
        if field == "passwords":
            if not named.get(field) and not re.search(r"\b(?:passwords?|passphrases?)\b", term, re.I):
                continue
            if re.search(r"\bno passwords?\b|\bpasswords? (?:was|were) not\b", p.quote, re.I):
                continue
            if item.form == "plaintext" and not re.search(r"\b(?:plain|clear)\s*text\b", p.quote, re.I):
                continue
            if item.form == "encrypted" and not re.search(r"\bencrypt\w*", p.quote, re.I):
                continue
            if "hash" in item.form and not re.search(r"\b(?:hash\w*|digests?|bcrypt|scrypt)\b", p.quote, re.I):
                continue
            if item.form == "salted_hash" and not re.search(r"\bsalt(?:ed|s)?\b", p.quote, re.I):
                continue
        n = ref["source"]
        form = "hashes" if "hash" in item.form else item.form
        facts.setdefault((n, p.number), dict(source_id=job["evidence"][n-1]["id"],
                         passage=p.number, start=p.start, end=p.end, quote=p.quote,
                         term=term, verdict="exposed", form=form))
    if {n for n, _ in facts} != set(range(1, len(job["evidence"])+1)):
        return []
    return list(facts.values())


def joint_effects(job, retained, links, passages):
    """Require explicit reviewer linkage and a single shared, checked passage."""
    for link in links:
        ids, proof = link["ids"], link["proof"]
        if (not all(type(i) is int and i in retained for i in ids)
                or len(set(ids)) < 2 or not reference(proof, passages)):
            continue
        group = [retained[i] for i in ids]
        if len({item.population for item, _, _ in group}) != 1:
            continue
        source = job["evidence"][proof["source"]-1]["id"]
        if not all(any(f["source_id"] == source and f["passage"] == proof["passage"]
                       and f["term"] in proof["term"] for f in facts) for _, facts, _ in group):
            continue
        yield {item.field for item, _, _ in group}, dict(source_id=source, passage=proof["passage"])


def score(job, retained, links, passages):
    grouped = defaultdict(list)
    for item, facts, _ in retained.values():
        grouped[item.field].extend(facts)
    basis = [risk.base(k, {"label": label(k), "evidence": facts}, {})
             for k, facts in grouped.items()]
    verified_links = list(joint_effects(job, retained, links, passages))
    for rule, keys in risk.MATCHES:
        if rule["extra_required_fact"]:
            continue
        citation = next((cite for fields, cite in verified_links if set(keys) <= fields), None)
        if citation:
            basis.append(dict(rule=rule["id"], fields=list(keys), reason=rule["reason"],
                              scores={rule["dimension"]: rule["floor"]}, citations=[citation]))
    current = risk.snapshot(basis)
    return dict(status="draft", policy_version=risk.VERSION, basis=basis,
                current=current, original=current, scenarios=[], review_reasons=[])


def actions_for(view, retained):
    guide = recommend({"risk": view})
    if guide["review_required"]:
        return []
    # The reviewer can prioritize approved steps within each urgency band,
    # but cannot invent actions or promote omitted credentials.
    preference = {}
    for item, _, vote in retained.values():
        for rank, key in enumerate(vote["actions"]):
            urgency = (*PRIORITY, "none").index(vote["priority"])
            preference[item.field, key] = (urgency, rank)

    def order(a):
        preference_keys = (preference.get((e["field"], a["id"]), (4, 0)) for e in a["evidence"])
        return PRIORITY.index(a["priority"]), min(preference_keys, default=(4, 0))

    return sorted(guide["actions"], key=order)


def project(job, retained, view, partial, *, organization_only=False):
    if organization_only:
        title, steps, done, remaining = GUIDES["verify_scope"]
        actions = [dict(id="verify_scope", title=title, steps=steps, done_when=done,
                        remaining_risk=remaining, priority="monitor",
                        action="Check the official notice for updates on the scope of the incident.",
                        reason="Only organizational impact has been established.")]
    else:
        actions = actions_for(view, retained)
    if not actions:
        return None
    claims, citations = [], []
    for index, (item, facts, vote) in enumerate(retained.values()):
        noun = FORMS[item.form] if item.field == "passwords" else label(item.field).lower()
        prefix = ("The notice reports scraping of " if vote["verdict"] == "scraped"
                  else "The notice reports exposure of ")
        text = prefix + noun + POPULATIONS[item.population] + "."
        claims.append(dict(text=text, evidence_ids=sorted({f["source_id"] for f in facts})))
        # Keep the exact source span, including population/credential qualifiers.
        for fact in facts:
            source = fact["source_id"]
            citations.append(dict(offset_unit="unicode_code_point", claim_index=index,
                                  field=item.field, verdict="exposed", source_id=source,
                                  passage=fact["passage"], start=fact["start"], end=fact["end"],
                                  form=item.form))
    plan = [{k: a[k] for k in ("id", "title", "priority", "reason", "steps", "done_when", "remaining_risk")}
            for a in actions]
    notes = (["Only the listed findings were verified. The rating and actions cover these findings only. "
              "Omitted data types should not be assumed exposed or safe."] if partial else [])
    if organization_only:
        notes.append("Severity reflects risk to the organization only. Personal impact is unknown.")
    if len(job["evidence"]) > 1:
        notes.append("Every listed finding has a citation from each supplied source.")
    title = ("Partially verified service notice" if partial else
             ("Demo · " if job["demo"] else "") + "Service security notice")
    return dict(status="partial" if partial else "verified", claims=claims, citations=citations,
                actions=[a["action"] for a in actions], plan=plan, scope_notes=notes,
                notification_title=title, review_reason=None)


def evaluate(job, diagnostics, allow_partial, *, v12=False):
    result = verify(job, diagnostics, v12=v12)
    if result is None:
        code = "scope_excluded" if diagnostics["context"] == "wrong_product" else "context_review"
        return None, code
    items, votes, links, passages = result
    verified, unknown, excluded = {}, set(), set()
    trace = []
    used_anchors = set()
    for i, item in items.items():
        vote = votes[i]
        verdict = vote["verdict"]
        detail = {"id": i, "field": item.field, "population": item.population, "form": item.form,
                  "vote": verdict, "reason": vote["reason"]}
        trace.append(detail)
        refs = vote["references"]
        if verdict in ("denied", "background", "unrelated"):
            # Missing metadata support or an unsupported negative is still
            # unresolved. Exclusions never add to the verified count.
            if (verdict == "denied" or not item.catalog) and any(reference(r, passages) for r in refs):
                excluded.add(i)
                detail["result"] = "excluded"
                continue
        if verdict in ("supported", "scraped"):
            direct = not v12 or (vote["basis"] == "direct" and vote["reason"] not in
                                 ("contradiction", "metadata_only", "denial", "ambiguous", "advice"))
            facts = facts_for(job, item, refs, passages, v12=v12) if direct else []
            if facts and item.field in risk.FIELDS and item.field not in risk.HOLD:
                # Different population labels on identical references cannot
                # multiply support. Count repeated anchors only once.
                spans = {(item.field, item.form, f["source_id"], f["passage"], f["term"])
                         for f in facts}
                if spans <= used_anchors:
                    excluded.add(i)
                    detail["result"] = "duplicate"
                    continue
                used_anchors.update(spans)
                verified[i] = item, facts, vote
                detail.update(result="verified", spans=[[f["start"], f["end"]] for f in facts])
                continue
            if direct:
                detail["reason"] = "unscored" if facts else "invalid_citation"
            else:
                detail["basis"] = vote["basis"]
        detail["result"] = "unverified"
        unknown.add(i)
    diagnostics.update(claims=trace, verified=len(verified), unverified=len(unknown),
                       excluded=len(excluded), denominator=len(verified)+len(unknown))
    gate = qualifies if v12 else qualifies_v10
    if not gate(len(verified), len(unknown)):
        diagnostics["detail"] = "threshold" if verified else "no_verified_risk"
        return None, "field_review"
    # Keep the entire denominator above. The V2 transport can carry 12 claims.
    def rank(i):
        item, facts, _ = verified[i]
        base = risk.base(item.field, {"label": label(item.field), "evidence": facts}, {})
        return max((base["scores"].get(k, 0) for k in risk.PERSON), default=0)

    selected = sorted(verified, key=rank, reverse=True)[:12] if len(verified) > 12 else verified
    # Preserve at least one passage per source per claim and use only
    # references actually included in the callback when calculating risk.
    retained = {}
    remaining = 48 - len(selected) * len(job["evidence"])
    for i in selected:
        item, facts, vote = verified[i]
        chosen, seen = [], set()
        for fact in facts:
            if fact["source_id"] in seen:
                if not remaining:
                    continue
                remaining -= 1
            seen.add(fact["source_id"])
            chosen.append(fact)
        retained[i] = item, chosen, vote
    partial = bool(unknown or excluded or len(verified) > 12)
    view = score(job, retained, links, passages)
    level = view["current"]["individual"]["level"]
    organization_only = v12 and not level
    if organization_only:
        level = view["current"]["organization"]["level"]
        partial = True
    if partial and not allow_partial:
        return None, "field_review"
    if not level:
        return None, "individual_impact_unknown"
    output = project(job, retained, view, partial, organization_only=organization_only)
    if not output:
        return None, "guidance_review"
    diagnostics["published_ids"] = list(retained)
    return (output, level), "partial" if partial else "supported"
