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


def parse(records, demo):
    if not isinstance(records, list) or not records:
        raise ValueError("empty")
    results = {}
    for r in records:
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
        name = r["Name"]
        if (
            not isinstance(name, str)
            or not name
            or not isinstance(r["DataClasses"], list)
        ):
            raise ValueError("invalid")
        url = (
            "https://notes.example/security/" + quote(name, safe="")
            if demo
            else "https://haveibeenpwned.com/Breach/" + quote(name, safe="")
        )
        item = {
            "title": clean(r["Title"])[:200],
            "domain": normalize(r["Domain"] or "", demo),
            "occurred": date.fromisoformat(r["BreachDate"]),
            "published": datetime.fromisoformat(r["AddedDate"]),
            "excerpt": clean(r["Description"])[:1500],
            "classes": sorted(set(r["DataClasses"])),
            "state": "active" if active else "withdrawn",
        }
        if not item["published"].tzinfo:
            raise ValueError("invalid_date")
        # Catalog timestamps and test clock changes alone do not change scope.
        material = {
            k: v
            for k, v in item.items()
            if k not in ("published", "title") and not (demo and k == "occurred")
        }
        item.update(
            name=name,
            url=url,
            updated=datetime.fromisoformat(r["ModifiedDate"]),
            digest=digest(material),
        )
        if name in results and results[name]["digest"] != item["digest"]:
            raise ValueError("conflict")
        results[name] = item
    if not any(i["state"] == "active" for i in results.values()):
        raise ValueError("empty")
    return list(results.values())


def save(c, r, *, source=SOURCE):
    old = c.execute(
        "SELECT * FROM incidents WHERE source=%s AND external_id=%s",
        (source, r["name"]),
    ).fetchone()
    if (old and old["digest"] == r["digest"]) or (not old and r["state"] != "active"):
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
            """DELETE FROM alerts a USING analysis_jobs j,matches m WHERE a.job_id=j.id AND j.match_id=m.id AND m.incident_id=%s""",
            (inc["id"],),
        )
    c.execute(
        """INSERT INTO evidence(incident_id,source,external_id,source_url,excerpt,observed_domain,updated_at,digest)
    VALUES(%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(source,external_id,digest) DO UPDATE SET updated_at=excluded.updated_at""",
        (
            inc["id"],
            source,
            r["name"],
            r["url"],
            r["excerpt"],
            r["domain"],
            r["updated"],
            r["digest"],
        ),
    )


def sync(loader=None):
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(92174)")
        if c.execute(
            "SELECT id FROM source_runs WHERE source=%s AND retry_at>now() LIMIT 1",
            (SOURCE,),
        ).fetchone():
            return False
        run = c.execute(
            "INSERT INTO source_runs(source) VALUES(%s) RETURNING id", (SOURCE,)
        ).fetchone()["id"]
        try:
            records = parse((loader or (fixtures if LOCAL else fetch))(), LOCAL)
            with c.transaction():
                c.execute("SELECT pg_advisory_xact_lock(92175)")
                for record in records:
                    save(c, record)
            c.execute(
                "UPDATE source_runs SET status='ok',finished_at=clock_timestamp(),item_count=%s WHERE id=%s",
                (len(records), run),
            )
        except Exception as exc:  # noqa: BLE001 - Roll back any adapter failure and persist only its class.
            c.execute(
                "UPDATE source_runs SET status='failed',finished_at=clock_timestamp(),error_code=%s,retry_at=%s WHERE id=%s",
                (type(exc).__name__, getattr(exc, "until", None), run),
            )
            return False
    reconcile()
    review_pending(classifier())
    return True
