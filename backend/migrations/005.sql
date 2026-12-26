-- Unknown legacy lengths at the old clipping threshold must stay on hold.
ALTER TABLE forge.evidence ADD COLUMN IF NOT EXISTS original_length integer;
CREATE TABLE IF NOT EXISTS forge.failure_receipts (
    job_id uuid PRIMARY KEY, code text NOT NULL, accepted_at timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS forge.advisories (
    source text NOT NULL, external_id text NOT NULL, title text NOT NULL,
    url text NOT NULL, published text, cves text[] NOT NULL, fetched_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(source,external_id)
);
CREATE TABLE IF NOT EXISTS forge.feed_health (
    source text PRIMARY KEY, checked_at timestamptz NOT NULL DEFAULT now(),
    success_at timestamptz, state text NOT NULL
);

ALTER TABLE forge.analysis_jobs ADD COLUMN IF NOT EXISTS accepted_at timestamptz;
ALTER TABLE forge.evidence ADD COLUMN IF NOT EXISTS notice_revision integer;
