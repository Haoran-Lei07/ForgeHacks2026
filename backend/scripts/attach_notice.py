"""Operator review of an independent public notice for a specific HIBP revision."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from forge.db import SOURCE, db, digest
from forge.jobs import reconcile


def attach(name, revision, url, text, *, apply=False):
    if SOURCE != "hibp":
        raise ValueError("Requires a public catalog")
    source = urlsplit(url)
    text = " ".join(text.split())
    if (not 1 <= len(text) <= 1500 or source.scheme != "https" or not source.hostname
            or source.netloc != source.hostname or source.query or source.fragment
            or not source.path.strip("/") or len(url) > 500 or "\\" in url):
        raise ValueError("Expected a complete public notice and a direct HTTPS article URL")
    with db() as c:
        c.execute("SELECT pg_advisory_xact_lock(92175)")
        row = c.execute("""SELECT i.id,i.digest,e.observed_domain host,e.excerpt
            FROM incidents i JOIN evidence e ON e.incident_id=i.id AND e.digest=i.digest
            AND e.source=i.source AND e.external_id=i.external_id
            WHERE i.source='hibp' AND i.external_id=%s AND i.revision=%s AND i.state='active'
            FOR UPDATE OF i""", (name,revision)).fetchone()
        if (not row or not row["host"] or source.hostname not in
                {row["host"], "www."+row["host"], "security."+row["host"]}
                or row["host"].endswith("haveibeenpwned.com")
                or text.casefold() == " ".join(row["excerpt"].split()).casefold()):
            raise ValueError("Check revision, service host and independent origin")
        fingerprint = digest([name,url,text])
        if c.execute("SELECT 1 FROM evidence WHERE source='vendor' AND external_id=%s AND digest=%s",
                     (fingerprint,row["digest"])).fetchone():
            raise ValueError("This notice was already attached")
        if not apply:
            return
        c.execute("""INSERT INTO evidence(incident_id,source,external_id,source_url,excerpt,
            updated_at,digest,original_length,notice_revision)
            VALUES(%s,'vendor',%s,%s,%s,now(),%s,%s,%s)""",
            (row["id"],fingerprint,url,text,row["digest"],len(text),revision+1))
        c.execute("UPDATE incidents SET revision=revision+1 WHERE id=%s", (row["id"],))
        c.execute("""UPDATE analysis_jobs j SET state='obsolete' FROM matches m
                    WHERE m.id=j.match_id AND m.incident_id=%s""", (row["id"],))
    reconcile()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hibp_id")
    parser.add_argument("revision", type=int)
    parser.add_argument("url")
    parser.add_argument("file", type=Path)
    parser.add_argument("--confirm-independent", action="store_true",
                        help="I checked the complete public text, incident, publisher and provenance.")
    parser.add_argument("--apply", action="store_true", help="Replace prior supplement and requeue eligible matches.")
    args = parser.parse_args()
    if args.apply and not args.confirm_independent:
        parser.error("Review the complete notice and confirm independence first.")
    attach(args.hibp_id, args.revision, args.url, args.file.read_text(encoding="utf-8-sig"), apply=args.apply)
    print("New revision saved." if args.apply else "Preview passed. No changes made.")
