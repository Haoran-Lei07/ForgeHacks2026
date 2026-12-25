-- Apply after 001.sql, including on existing installations.
ALTER TABLE forge.matches ADD COLUMN IF NOT EXISTS review_attempts integer NOT NULL DEFAULT 0;
ALTER TABLE forge.matches ADD COLUMN IF NOT EXISTS review_after timestamptz NOT NULL DEFAULT now();
CREATE INDEX IF NOT EXISTS pending_reviews ON forge.matches(review_after)
 WHERE method='candidate' AND decision='review' AND review_attempts<3;
