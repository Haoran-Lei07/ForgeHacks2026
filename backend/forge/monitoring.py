"""AI Monitoring Agent for public incident evidence.

A configured classifier may review ambiguous services. Only structured domain
evidence can confirm a match. No user identifiers enter the classifier.
"""

import os
import re

import httpx

from shared.notice_guard import unsafe
from . import terra
from .db import LOCAL, SOURCE, db


PUBLIC_NAMES = {"att.com": "AT&T", "experian.co.za": "Experian"}


def model_mode():
    if LOCAL and SOURCE=="demo_fixture" and (
        os.getenv("FORGE_REVIEW_DEMO") != "1" or os.getenv("FORGE_ENGINE") != "demo"
    ):
        return "rules_only"
    if os.getenv("FORGE_MONITOR_PROVIDER") == "openai":
        try:
            return "openai" if terra.configured_key() else "configuration_error"
        except (OSError, UnicodeError):
            return "configuration_error"
    return (
        "restricted_model"
        if os.getenv("MATCH_URL", "").startswith("https://")
        and os.getenv("MATCH_TOKEN")
        else "rules_only"
    )


def classifier():
    return {"openai": terra.predict, "restricted_model": predict}.get(model_mode())


def predict(payload):
    r = httpx.post(
        os.environ["MATCH_URL"],
        json=payload,
        headers={"Authorization": "Bearer " + os.environ["MATCH_TOKEN"]},
        timeout=5,
        follow_redirects=False,
        trust_env=False,
    )
    r.raise_for_status()
    return r.json()


def assess(evidence, candidates, model, accepted_quotes=None):
    # Structured confirmation is exclusively performed by SQL.
    candidates = candidates[:5]
    reasons = {p["id"]: "ambiguous_product" for p in candidates}
    if not model or not candidates or unsafe((evidence, candidates)):
        return reasons
    try:
        answer = model({"evidence": evidence, "candidates": candidates})
        if not isinstance(answer, dict) or not all(
            isinstance(v, str) for v in answer.values()
        ):
            return reasons
        if set(answer) != {"id", "decision", "reason", "evidence_id", "quote"}:
            return reasons
        chosen = next(p for p in candidates if p["id"] == answer["id"])
        fragment = answer["quote"]
        if (
            answer["evidence_id"] != evidence["id"]
            or not fragment
            or fragment not in evidence["excerpt"]
            or chosen["name"].casefold() not in fragment.casefold()
        ):
            return reasons
        decision = answer["decision"], answer["reason"]
        if decision == ("review", "product_mentioned"):
            reasons[chosen["id"]] = "product_mentioned"
        elif decision == ("unrelated", "explicit_exclusion"):
            # A mere name in a quote cannot support a negative assertion.
            pattern = (
                r"(?<!\w)"
                + re.escape(chosen["name"])
                + r"\s+(?:is|was|were|are)\s+(?:not affected|unaffected)\b"
            )
            if fragment.strip() == evidence["excerpt"].strip() and re.fullmatch(
                pattern + r"\.?", fragment.strip(), re.IGNORECASE
            ):
                reasons[chosen["id"]] = "explicit_exclusion"
        if accepted_quotes is not None and reasons[chosen["id"]] != "ambiguous_product":
            accepted_quotes.append(fragment)
    except (
        TypeError,
        ValueError,
        AttributeError,
        KeyError,
        StopIteration,
        httpx.HTTPError,
        TimeoutError,
        OSError,
    ):
        pass
    return reasons


def queue_candidates(c):
    """Collect public candidates, including services mapped after ingestion."""
    if SOURCE == "hibp":
        # Names can nominate a candidate, never establish exposure or an alias.
        for domain, name in PUBLIC_NAMES.items():
            c.execute("""INSERT INTO services(canonical_domain,display_name,coverage)
                VALUES(%s,%s,'mapped') ON CONFLICT(canonical_domain) DO UPDATE
                SET display_name=excluded.display_name, coverage='mapped'
                WHERE services.coverage='exact_only'""", (domain,name))
    c.execute("""INSERT INTO matches(incident_id,service_id,revision,decision,method,reason_code,evidence_ids)
        SELECT i.id,s.id,i.revision,'review','candidate','ambiguous_product',ARRAY[e.id]
        FROM incidents i JOIN evidence e ON e.incident_id=i.id AND e.digest=i.digest
        CROSS JOIN LATERAL (
          SELECT id FROM services WHERE coverage='mapped' AND length(display_name)>1
          AND strpos(lower(i.title || ' ' || e.excerpt),lower(display_name))>0
          ORDER BY canonical_domain LIMIT 5
        ) s
        WHERE i.state='active' AND e.observed_domain IS NULL AND e.source=i.source
        ON CONFLICT DO NOTHING""")


def retry_reviews(ids):
    if ids:
        review_pending(classifier(), limit=len(ids), retry_ids=ids)


def review_pending(model, limit=5, retry_ids=None):
    """Lease one public candidate at a time. Never hold DB locks during inference."""
    stats = {"calls": 0, "validated": 0, "fallbacks": 0}
    if not model:
        return stats
    retry_ids = list(retry_ids) if retry_ids is not None else None
    for _ in range(limit):
        with db() as c:
            row = c.execute(
                """SELECT m.id, m.revision, s.id::text sid,s.display_name,
                e.id::text eid,e.excerpt,e.source,i.title
                FROM matches m JOIN services s ON s.id=m.service_id
                JOIN incidents i ON i.id=m.incident_id AND i.revision=m.revision
                JOIN evidence e ON e.id=m.evidence_ids[1] AND e.incident_id=i.id AND e.digest=i.digest
                WHERE m.decision='review' AND m.method='candidate' AND i.state='active'
                  AND s.coverage='mapped' AND e.observed_domain IS NULL AND e.source=%s
                  AND (%s=false OR (e.external_id='ParentDemo' AND s.canonical_domain='notes.example'))
                  AND (%s OR EXISTS(SELECT FROM watchlist w WHERE w.service_id=s.id
                    AND i.published_at>=w.created_at-interval '90 days'))
                  AND ((%s::uuid[] IS NULL AND m.review_attempts<3 AND m.review_after<=now()
                      AND m.review_error IS DISTINCT FROM 'configuration_error')
                    OR (m.id=ANY(%s::uuid[]) AND m.review_error IS NOT NULL))
                ORDER BY i.published_at DESC,m.id LIMIT 1 FOR UPDATE OF m SKIP LOCKED""",
                (SOURCE, SOURCE=="demo_fixture", SOURCE=="demo_fixture", retry_ids, retry_ids),
            ).fetchone()
            if not row:
                break
            lease = c.execute(
                """UPDATE matches SET review_attempts=review_attempts+1,review_error=NULL,
                review_after=now()+interval '15 minutes' WHERE id=%s RETURNING review_attempts""",
                (row["id"],),
            ).fetchone()["review_attempts"]
        if retry_ids is not None:
            retry_ids.remove(row["id"])
        stats["calls"] += 1
        evidence = {
            "id": row["eid"],
            "excerpt": row["excerpt"],
            "source": row["source"],
        }
        if row["display_name"].casefold() not in evidence["excerpt"].casefold():
            evidence["excerpt"] = row["title"] + " — " + evidence["excerpt"]
        candidates = [{"id": row["sid"], "name": row["display_name"]}]
        quotes = []
        error = "model_error"

        def classify(payload):
            nonlocal error
            try:
                return model(payload)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (401, 403, 404):
                    error = "configuration_error"
                elif exc.response.status_code == 429 or exc.response.status_code >= 500:
                    error = "provider_busy"
                raise
            except (httpx.TransportError, TimeoutError, OSError):
                error = "network_error"
                raise

        reason = assess(evidence, candidates, classify, quotes)[row["sid"]]
        accepted = reason != "ambiguous_product"
        with db() as c:
            changed = c.execute(
                """UPDATE matches m SET method=%s,decision=%s,reason_code=%s,reviewed_at=CASE WHEN %s THEN now() END,
              review_error=%s,reviewer=%s,quote=%s
              FROM incidents i WHERE m.id=%s AND m.incident_id=i.id AND m.revision=i.revision
              AND i.state='active' AND m.method='candidate' AND m.review_attempts=%s""",
                (
                    "model_review" if accepted else "candidate",
                    "unrelated" if reason == "explicit_exclusion" else "review",
                    reason,
                    accepted,
                    None if accepted else error,
                    terra.MODEL if model is terra.predict else "external classifier",
                    quotes[0] if quotes else None,
                    row["id"],
                    lease,
                ),
            ).rowcount
            stats["validated" if accepted and changed else "fallbacks"] += 1
    return stats


def confirm_matches(c):
    """Match the current evidence version against exact domains and verified aliases."""
    # Also handles hosts added after a catalog sync.
    c.execute("""INSERT INTO matches(incident_id,service_id,revision,decision,method,reason_code,evidence_ids)
    SELECT i.id,s.id,i.revision,'confirmed',
    CASE WHEN a.host IS NULL THEN 'exact_domain' ELSE 'verified_alias' END,
    'affected_domain_listed',ARRAY[e.id] || ARRAY(
        SELECT v.id FROM evidence v WHERE v.incident_id=i.id AND v.source='vendor'
        AND v.digest=i.digest AND v.notice_revision=i.revision ORDER BY v.id
    ) FROM incidents i
    JOIN evidence e ON e.incident_id=i.id AND e.digest=i.digest
    LEFT JOIN service_aliases a ON a.host=e.observed_domain
    JOIN services s ON (a.service_id=s.id OR (a.host IS NULL AND s.canonical_domain=e.observed_domain))
    WHERE i.state='active' AND e.observed_domain IS NOT NULL
    ON CONFLICT DO NOTHING""")
