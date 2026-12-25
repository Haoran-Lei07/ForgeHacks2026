-- Preserve decision history. Exactly one current attempt per service/revision.
SET LOCAL search_path=forge,pg_catalog;
ALTER TABLE analysis_jobs DROP CONSTRAINT IF EXISTS analysis_jobs_match_id_key;
ALTER TABLE analysis_jobs ADD COLUMN IF NOT EXISTS engine text NOT NULL DEFAULT 'legacy';
ALTER TABLE analysis_jobs ADD COLUMN IF NOT EXISTS queued_at timestamptz DEFAULT now();
ALTER TABLE analysis_jobs ADD COLUMN IF NOT EXISTS started_at timestamptz;
ALTER TABLE analysis_jobs ADD COLUMN IF NOT EXISTS finished_at timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS one_current ON analysis_jobs(match_id) WHERE state <> 'obsolete';
ALTER TABLE matches ADD COLUMN IF NOT EXISTS matched_at timestamptz DEFAULT now();
ALTER TABLE matches ADD COLUMN IF NOT EXISTS quote text;
ALTER TABLE matches ADD COLUMN IF NOT EXISTS reviewed_at timestamptz;
ALTER TABLE checks ADD COLUMN IF NOT EXISTS manual boolean NOT NULL DEFAULT false;
CREATE TABLE IF NOT EXISTS worker_state (
 name text PRIMARY KEY, beat timestamptz NOT NULL DEFAULT now(), error_code text
);
CREATE OR REPLACE FUNCTION clear_snapshot() RETURNS trigger LANGUAGE plpgsql SET search_path=forge,pg_catalog AS $$
BEGIN
 -- Retain only a one-way hash of the request key until the 24-hour expiry.
 UPDATE checks SET response_json=NULL,request_digest=NULL
 WHERE user_id=OLD.user_id AND response_json @> jsonb_build_object('items',jsonb_build_array(jsonb_build_object('id',OLD.id)));
 RETURN OLD;
END $$;
CREATE TABLE IF NOT EXISTS mail_settings (
 user_id uuid PRIMARY KEY REFERENCES auth.users ON DELETE CASCADE,
 minimum text NOT NULL CHECK(minimum IN ('medium','high','critical')),
 enabled_at timestamptz NOT NULL DEFAULT now()
);
