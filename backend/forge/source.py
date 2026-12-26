"""One trusted catalog. Text is untrusted and never used as an instruction or URL."""

import json
import time
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import quote

import httpx

from .db import LOCAL, ROOT, SOURCE, db, digest
from .domains import normalize
from .jobs import reconcile
from .monitoring import classifier, review_pending

URL = "https://haveibeenpwned.com/api/v3/breaches?IncludeUnverified=false"


class Backoff(Exception):
    def __init__(self, value):
        try:
            self.until = datetime.now(UTC) + timedelta(seconds=max(1, int(value)))
        except (ValueError, TypeError, OverflowError):
            try:
                self.until = parsedate_to_datetime(value)
            except (TypeError, ValueError, OverflowError):
                self.until = datetime.now(UTC) + timedelta(hours=1)


def fetch():
    for attempt in range(3):
        try:
            r = httpx.get(
                URL,
                headers={"User-Agent": "ForgeHacks-Breach-Response/1.0"},
                timeout=20,
                follow_redirects=False,
            )
            if r.status_code == 429:
                raise Backoff(r.headers.get("Retry-After"))
            if r.status_code < 500:
                r.raise_for_status()
                return r.json()
        except httpx.TransportError:
            pass
        if attempt < 2:
            time.sleep(2**attempt)
    raise TimeoutError()


def fixtures():
    records = json.loads((ROOT / "fixtures/source.json").read_text())
    day = datetime.now(UTC).date()
    for r in records:
        r.update(
            BreachDate=str(day - timedelta(days=5)),
            AddedDate=str(day - timedelta(days=1)) + "T14:00:00Z",
            ModifiedDate=str(day) + "T00:00:00Z",
        )
    return records


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def clean(text):
    parser = Text()
    parser.feed(text)
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def parse_one(r, demo):
    if any(
        type(r[k]) is not bool for k in ["IsVerified", "IsFabricated", "IsSpamList"]
    ):
        raise ValueError("flags")
    active = (
        r["IsVerified"]
        and not r["IsFabricated"]
        and not r["IsSpamList"]
        and not r.get("IsRetired")
    )
    if type(r.get("IsRetired", False)) is not bool or "\\u0000" in json.dumps(r):
        raise ValueError("invalid_record")
    name = r["Name"]
    if not isinstance(name, str) or not name or not isinstance(r["DataClasses"], list):
        raise ValueError("invalid")
    url = (
        "https://notes.example/security/" + quote(name, safe="")
        if demo
        else "https://haveibeenpwned.com/Breach/" + quote(name, safe="")
    )
    full_text = clean(r["Description"])
    item = {
        "title": clean(r["Title"])[:200],
        "domain": normalize(r["Domain"] or "", demo),
        "occurred": date.fromisoformat(r["BreachDate"]),
        "published": datetime.fromisoformat(r["AddedDate"]),
        "excerpt": full_text[:1500],
        "classes": sorted(set(r["DataClasses"])),
        "state": "active" if active else "withdrawn",
    }
    if len(name) > 145:
        raise ValueError("invalid_record")
    # A malformed host must not become an unscoped AI candidate.
    if active and r["Domain"] not in (None, "") and not item["domain"]:
        raise ValueError("invalid_domain")
    if (
        not item["title"]
        or not item["excerpt"]
        or not all(isinstance(v, str) and v.strip() for v in item["classes"])
    ):
        raise ValueError("invalid_text")
    if (
        not datetime.fromisoformat(r["ModifiedDate"]).tzinfo
        or not item["published"].tzinfo
    ):
        raise ValueError("invalid_date")
    # Catalog timestamps and test clock changes alone do not change scope.
    material = {
        k: v for k, v in item.items() if not (demo and k in ("published", "occurred"))
    }
    material["excerpt"] = full_text
    item.update(
        original_length=len(full_text),
        name=name,
        url=url,
        updated=datetime.fromisoformat(r["ModifiedDate"]),
        digest=digest(material),
    )
    return item


def parse(records, demo, rejected=None):
    if not isinstance(records, list) or not records:
        raise ValueError("empty")
    results, conflicts = {}, set()
    for row in records:
        try:
            item = parse_one(row, demo)
            name = item["name"]
            if name in conflicts or (
                name in results and results[name]["digest"] != item["digest"]
            ):
                conflicts.add(name)
                results.pop(name, None)
                raise ValueError("conflict")
            if name not in results or results[name]["updated"] < item["updated"]:
                results[name] = item
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as exc:
            if rejected is None:
                raise
            rejected.append(type(exc).__name__)
    if not results:
        raise ValueError("empty")
    return list(results.values())


def save(c, r, *, source=SOURCE):
    old = c.execute(
        "SELECT * FROM incidents WHERE source=%s AND external_id=%s",
        (source, r["name"]),
    ).fetchone()
    if old:
        current = c.execute(
            "SELECT updated_at FROM evidence WHERE incident_id=%s AND digest=%s AND source<>'vendor'",
            (old["id"], old["digest"]),
        ).fetchone()
        if current and current["updated_at"] > r["updated"]:
            return
        if old["digest"] == r["digest"]:
            c.execute(
                "UPDATE evidence SET updated_at=%s WHERE incident_id=%s AND digest=%s AND source<>'vendor' AND updated_at<%s",
                (r["updated"], old["id"], old["digest"], r["updated"]),
            )
            return
    if not old and r["state"] != "active":
        return
    inc = c.execute(
        """INSERT INTO incidents(source,external_id,title,occurred_on,published_at,data_classes,state,digest)
    VALUES(%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(source,external_id) DO UPDATE SET
    title=excluded.title, occurred_on=excluded.occurred_on, published_at=excluded.published_at,
    data_classes=excluded.data_classes,state=excluded.state,digest=excluded.digest,revision=incidents.revision+1 RETURNING id,revision""",
        (
            source,
            r["name"],
            r["title"],
            r["occurred"],
            r["published"],
            r["classes"],
            r["state"],
            r["digest"],
        ),
    ).fetchone()
    if old:
        c.execute(
            """UPDATE analysis_jobs j SET state='obsolete' FROM matches m WHERE j.match_id=m.id AND m.incident_id=%s""",
            (inc["id"],),
        )
    c.execute(
        """INSERT INTO evidence(incident_id,source,external_id,source_url,excerpt,observed_domain,updated_at,digest,original_length)
    VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(source,external_id,digest) DO UPDATE SET updated_at=excluded.updated_at,original_length=excluded.original_length""",
        (
            inc["id"],
            source,
            r["name"],
            r["url"],
            r["excerpt"],
            r["domain"],
            r["updated"],
            r["digest"],
            r["original_length"],
        ),
    )


def refresh():
    # Coalesce simultaneous UI scans and respect the upstream retry deadline.
    if not sync(manual=True):
        reconcile()


def sync(loader=None, *, manual=False):
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(92174)")
        if (
            manual
            and c.execute(
                "SELECT id FROM source_runs WHERE source=%s AND started_at>now()-interval '60 seconds'",
                (SOURCE,),
            ).fetchone()
        ):
            return False
        if c.execute(
            "SELECT id FROM source_runs WHERE source=%s AND retry_at>now() LIMIT 1",
            (SOURCE,),
        ).fetchone():
            return False
        run = c.execute(
            "INSERT INTO source_runs(source) VALUES(%s) RETURNING id", (SOURCE,)
        ).fetchone()["id"]
        try:
            rejected = []
            records = parse(
                (loader or (fixtures if SOURCE == "demo_fixture" else fetch))(), SOURCE == "demo_fixture", rejected
            )
            with c.transaction():
                c.execute("SELECT pg_advisory_xact_lock(92175)")
                for record in records:
                    save(c, record)
            c.execute(
                "UPDATE source_runs SET status=%s,finished_at=clock_timestamp(),item_count=%s,error_code=%s WHERE id=%s",
                (
                    "partial" if rejected else "ok",
                    len(records),
                    "invalid_records" if rejected else None,
                    run,
                ),
            )
        except Exception as exc:  # noqa: BLE001 - Roll back any adapter failure and persist only its class.
            c.execute(
                "UPDATE source_runs SET status='failed',finished_at=clock_timestamp(),error_code=%s,retry_at=%s WHERE id=%s",
                (type(exc).__name__, getattr(exc, "until", None), run),
            )
            return False
    reconcile()
    if not manual:
        review_pending(classifier(), limit=1 if LOCAL else 5)
    return True
