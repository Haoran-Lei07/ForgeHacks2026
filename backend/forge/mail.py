"""Optional production notifications. Only verified account mailboxes are eligible."""

import os
import smtplib
import ssl
from email.message import EmailMessage

from .db import LOCAL, db


def available():
    return not LOCAL and all(
        os.getenv(k) for k in ("SMTP_HOST", "SMTP_FROM", "SMTP_USER", "SMTP_PASSWORD")
    )


def send(address):
    note = EmailMessage()
    note["From"] = os.environ["SMTP_FROM"]
    note["To"] = address
    note["Subject"] = "SiteWatch security notice"
    note.set_content(
        "A monitored service has a new verified security notice. "
        "Open SiteWatch directly to review its sources and recommended steps. "
        "Personal exposure is unknown. Disable email in your notification preferences."
    )
    with smtplib.SMTP_SSL(
        os.environ["SMTP_HOST"], 465, context=ssl.create_default_context(), timeout=8
    ) as client:
        client.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        client.send_message(note)


def deliver():
    if not available():
        return
    # Claim before sending. Ambiguous SMTP failures require operator review.
    with db() as c:
        row = c.execute("""WITH picked AS (
            SELECT a.id,u.email FROM alerts a JOIN watchlist w ON w.id=a.watch_id
            JOIN analysis_jobs j ON j.id=a.job_id JOIN mail_settings s ON s.user_id=w.user_id
            JOIN auth.users u ON u.id=w.user_id
            WHERE u.email_confirmed_at IS NOT NULL AND u.email IS NOT NULL
            AND a.created_at>=s.enabled_at AND a.status='unread' AND j.state='completed'
            AND j.report_json->>'status'='verified'
            AND a.delivery_state='in_app_only' AND j.payload_json->>'demo'='false'
            AND array_position(ARRAY['medium','high','critical'],j.report_json->>'severity') >=
                array_position(ARRAY['medium','high','critical'],s.minimum)
            ORDER BY a.created_at LIMIT 1 FOR UPDATE OF a SKIP LOCKED)
            UPDATE alerts a SET delivery_state='sending' FROM picked p WHERE p.id=a.id
            RETURNING a.id,p.email""").fetchone()
    if row:
        try:
            send(row["email"])
            state = "sent"
        except (OSError, smtplib.SMTPException, ValueError):
            state = "email_failed"
        with db() as c:
            c.execute(
                "UPDATE alerts SET delivery_state=%s WHERE id=%s", (state, row["id"])
            )
