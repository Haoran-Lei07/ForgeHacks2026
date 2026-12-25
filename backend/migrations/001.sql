CREATE SCHEMA forge;
REVOKE ALL ON SCHEMA forge FROM PUBLIC;
SET search_path = forge, pg_catalog;
CREATE TABLE services(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 canonical_domain text UNIQUE NOT NULL, display_name text NOT NULL,
 coverage text NOT NULL CHECK (coverage IN ('exact_only','mapped'))
);
CREATE TABLE service_aliases(
 host text PRIMARY KEY, service_id uuid NOT NULL REFERENCES services,
 evidence_url text NOT NULL, verified_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE watchlist(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL REFERENCES auth.users ON DELETE CASCADE,
 service_id uuid NOT NULL REFERENCES services, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(user_id, service_id)
);
CREATE INDEX subscribers ON watchlist(service_id,user_id);
CREATE TABLE checks(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), user_id uuid NOT NULL REFERENCES auth.users ON DELETE CASCADE,
 request_key text, request_digest text, response_json jsonb, http_code int,
 status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','done','failed','partial')),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(user_id,request_key)
);
CREATE TABLE check_items(
 check_id uuid REFERENCES checks ON DELETE CASCADE, watch_id uuid REFERENCES watchlist ON DELETE CASCADE,
 PRIMARY KEY(check_id,watch_id)
);
CREATE INDEX by_watch ON check_items(watch_id);
CREATE TABLE source_runs(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), source text NOT NULL, started_at timestamptz NOT NULL DEFAULT now(),
 finished_at timestamptz, status text NOT NULL DEFAULT 'running', item_count int DEFAULT 0, error_code text,
 retry_at timestamptz
);
CREATE INDEX recent_runs ON source_runs(source,started_at DESC);
CREATE TABLE incidents(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), source text NOT NULL, external_id text NOT NULL,
 kind text NOT NULL DEFAULT 'breach', title text NOT NULL, occurred_on date NOT NULL,
 published_at timestamptz NOT NULL, revision int NOT NULL DEFAULT 1, state text NOT NULL DEFAULT 'active',
 data_classes text[] NOT NULL, digest text NOT NULL, UNIQUE(source,external_id)
);
CREATE TABLE evidence(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), incident_id uuid NOT NULL REFERENCES incidents,
 source text NOT NULL, external_id text NOT NULL, source_url text NOT NULL, excerpt text NOT NULL,
 observed_domain text, updated_at timestamptz NOT NULL, retrieved_at timestamptz NOT NULL DEFAULT now(),
 digest text NOT NULL, UNIQUE(source,external_id,digest)
);
CREATE TABLE matches(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), incident_id uuid NOT NULL REFERENCES incidents,
 service_id uuid NOT NULL REFERENCES services ON DELETE CASCADE, revision int NOT NULL,
 decision text NOT NULL CHECK(decision IN ('confirmed','review','unrelated')),
 method text NOT NULL, reason_code text NOT NULL, evidence_ids uuid[] NOT NULL,
 UNIQUE(incident_id,service_id,revision)
);
CREATE INDEX by_service ON matches(service_id,decision);
CREATE TABLE analysis_jobs(
 id uuid PRIMARY KEY, match_id uuid UNIQUE NOT NULL REFERENCES matches ON DELETE CASCADE,
 state text NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','processing','completed','held','failed','obsolete')),
 attempts int NOT NULL DEFAULT 0, next_attempt_at timestamptz NOT NULL DEFAULT now(), lease_until timestamptz,
 payload_json jsonb NOT NULL, report_json jsonb, error_code text
);
CREATE INDEX ready_jobs ON analysis_jobs(state,next_attempt_at);
CREATE TABLE alerts(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), watch_id uuid NOT NULL REFERENCES watchlist ON DELETE CASCADE,
 job_id uuid NOT NULL REFERENCES analysis_jobs ON DELETE CASCADE,
 status text NOT NULL DEFAULT 'unread' CHECK(status IN ('unread','resolved','not_relevant')),
 delivery_state text NOT NULL DEFAULT 'in_app_only', created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(watch_id,job_id)
);
CREATE INDEX inbox ON alerts(created_at DESC,id DESC);
CREATE TABLE audit_log(
 job_id uuid, at timestamptz DEFAULT now(), reason text NOT NULL
);
CREATE FUNCTION clear_snapshot() RETURNS trigger LANGUAGE plpgsql SET search_path=forge,pg_catalog AS $$
BEGIN
 UPDATE checks SET response_json=NULL,request_key=NULL,request_digest=NULL
 WHERE user_id=OLD.user_id AND response_json @> jsonb_build_object('items',jsonb_build_array(jsonb_build_object('id',OLD.id)));
 RETURN OLD;
END $$;
CREATE TRIGGER clear_on_delete BEFORE DELETE ON watchlist FOR EACH ROW EXECUTE FUNCTION clear_snapshot();
