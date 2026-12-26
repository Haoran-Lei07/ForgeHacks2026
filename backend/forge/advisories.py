"""Fixed public sources. This feed cannot confirm a service breach."""
import json
import os
import re
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser

import httpx

from psycopg import DataError, IntegrityError

from .db import db

KEV = "https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json"
NVD = "https://services.nvd.nist.gov/rest/json/cves/2.0"
MOZILLA = "https://www.mozilla.org/en-US/security/advisories/"
CVE = re.compile(r"CVE-[0-9]{4}-[0-9]{4,10}")


def read(url, params=None):
    with httpx.stream("GET", url, params=params, timeout=12, follow_redirects=False,
                      headers={"User-Agent": "SiteWatch/7.0"}) as res:
        res.raise_for_status()
        raw = bytearray()
        for part in res.iter_bytes():
            if len(raw) + len(part) > 8_000_000:
                raise ValueError("Oversized advisory feed")
            raw.extend(part)
        return raw.decode("utf-8-sig")


def kev():
    items = json.loads(read(KEV))["vulnerabilities"]
    for row in sorted(items, key=lambda r: r["dateAdded"], reverse=True)[:20]:
        key = row["cveID"]
        if CVE.fullmatch(key):
            yield key, str(row["vendorProject"])[:90] + " · " + key, (
                "https://www.cisa.gov/known-exploited-vulnerabilities-catalog?search_api_fulltext=" + key
            ), row["dateAdded"], [key]


def nvd():
    end = datetime.now(UTC)
    data = json.loads(read(NVD, dict(
        pubStartDate=(end-timedelta(days=2)).isoformat(timespec="milliseconds"),
        pubEndDate=end.isoformat(timespec="milliseconds"), resultsPerPage=20,
    )))
    for item in data["vulnerabilities"]:
        row = item["cve"]
        key = row["id"]
        if CVE.fullmatch(key) and row["vulnStatus"] != "Rejected":
            yield key, key, "https://nvd.nist.gov/vuln/detail/" + key, row["published"][:10], [key]


class MozillaIndex(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = {}

    def handle_starttag(self, tag, attrs):
        path = dict(attrs).get("href") or ""
        match = re.fullmatch(r"(?:https://www\.mozilla\.org)?/(?:en-US/)?security/advisories/(mfsa[0-9]{4}-[0-9]+)/?", path)
        if tag == "a" and match:
            self.ids[match[1]] = None


def mozilla():
    parser = MozillaIndex()
    parser.feed(read(MOZILLA))
    parser.close()
    for key in list(parser.ids)[:20]:
        yield key, "Mozilla · " + key.upper(), MOZILLA + key + "/", None, []


def refresh():
    for name, adapter in [("CISA KEV", kev), ("NVD", nvd), ("Mozilla", mozilla)]:
        try:
            rows = list(adapter())
            if not rows:
                raise ValueError("No usable metadata")
            with db() as c:
                c.execute("DELETE FROM advisories WHERE source=%s", (name,))
                with c.cursor() as cur:
                    cur.executemany("""INSERT INTO advisories(source,external_id,title,url,published,cves)
                        VALUES(%s,%s,%s,%s,%s,%s)""", [(name, *row) for row in rows])
                c.execute("""INSERT INTO feed_health(source,state,success_at) VALUES(%s,'ok',now())
                    ON CONFLICT(source) DO UPDATE SET state='ok',success_at=now(),checked_at=now()""", (name,))
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, DataError, IntegrityError):
            with db() as c:
                c.execute("""INSERT INTO feed_health(source,state) VALUES(%s,'failed')
                    ON CONFLICT(source) DO UPDATE SET state='failed',checked_at=now()""", (name,))


def summary(c):
    if os.getenv("FORGE_ADVISORIES") != "1":
        return []
    return c.execute("""SELECT h.source,h.success_at,
        CASE WHEN state='ok' AND success_at < now()-interval '2 hours' THEN 'stale' ELSE state END state,
        a.title, a.url FROM feed_health h LEFT JOIN LATERAL (
            SELECT title,url FROM advisories WHERE source=h.source
            ORDER BY published DESC,external_id DESC LIMIT 1
        ) a ON true ORDER BY h.source""").fetchall()
