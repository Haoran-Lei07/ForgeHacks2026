/** Framework-independent client. Supply a fresh access token for each request. */
export type Decision = {
  review_reason?: string | null; watch_id: string; title: string; revision: number; state: string
  method: string; bulletin_id?: string | null; reviewer?: string | null; reason: string; source: string
  quote: string | null; engine: string | null; error: string | null; feedback: string | null
  detected: string; matched: string; reviewed: string | null; queued: string | null
  started: string | null; finished: string | null; delivered: string | null
}
export type Monitoring = {
  advisories?: {source:string;state:string;success_at:string|null;title:string|null;url:string|null}[]
  engine: string; classifier: string; scheduler: string; risk: string
  last_beat: string | null; decisions: Decision[]; truncated: boolean
  pending: number; held: number; failed: number
}
type Health = {
  source_health: "ok" | "failed" | "partial" | "stale" | "unavailable";
  last_success_at: string | null;
};
type Watch = { id: string; domain: string; coverage: "mapped" | "exact_only" };
type Feedback = "resolved" | "not_relevant";
export type Origin = "manual" | "csv" | "discovery";
export type BatchResult = {
  items: (Watch & { result: "added" | "existing" })[];
  rejected: { index: number; code: "invalid_domain" }[];
  status: "done" | "queued";
  check_id: string | null;
};
export type Check = Health & {
  id: string;
  status: "queued" | "running" | "done" | "failed" | "partial";
  matched_count: number;
  pending_reports: number;
  held_reports: number;
  failed_reports?: number;
};
export type Alert = {
  id: string;
  watch_id: string;
  created_at: string;
  status: "unread" | Feedback;
  demo: boolean;
  engine?: string;
  service: { id: string; name: string; domain: string };
  incident: {
    id: string;
    revision: number;
    kind: "breach";
    title: string;
    occurred_on: string;
    published_at: string;
    data_classes: string[];
  };
  sources: {
    id: string;
    source: "demo_fixture" | "hibp" | "vendor";
    url: string;
    excerpt: string;
    retrieved_at: string;
  }[];
  report: {
    schema_version: "1.0" | "2.0";
    review_reason?: string | null
    scope_notes?: string[]
    plan?: {id:string; priority:string; title:string; steps:string[]; reason:string; done_when:string; remaining_risk:string}[]
    citations?: {offset_unit:'unicode_code_point'; claim_index:number; field:string; verdict:'exposed'; source_id:string; passage:number; start:number; end:number; form:string}[]
    job_id: string;
    revision: number;
    status: "verified" | "partial" | "unclear" | "rejected";
    personal_exposure: "unknown";
    severity: "unknown" | "low" | "medium" | "high" | "critical";
    confidence: "limited" | "moderate" | "high";
    claims: { text: string; evidence_ids: string[] }[];
    actions: string[];
    notification_title: string;
  };
};
export class ForgeError extends Error {
  constructor(public readonly status: number) {
    super("Forge HTTP " + status);
  }
}
export function createForgeClient(
  origin: string,
  accessToken: () => string | Promise<string>,
  send: typeof fetch = fetch,
) {
  const url = new URL(origin);
  if (
    url.username ||
    url.password ||
    url.pathname !== "/" ||
    url.search ||
    url.hash ||
    !(
      url.protocol === "https:" ||
      (url.protocol === "http:" &&
        ["127.0.0.1", "localhost", "[::1]"].includes(url.hostname))
    )
  )
    throw Error("Use an HTTPS API origin or local loopback");
  async function request<T>(
    path: string,
    method = "GET",
    body?: unknown,
    key?: string,
  ): Promise<T> {
    const token = await accessToken();
    if (!token) throw new ForgeError(401);
    const result = await send(url.origin + "/v1/" + path, {
      method,
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      referrerPolicy: "no-referrer",
      signal: AbortSignal.timeout(10000),
      headers: {
        Authorization: "Bearer " + token,
        ...(body ? { "Content-Type": "application/json" } : {}),
        ...(key ? { "Idempotency-Key": key } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (result.status===422 && path==="watchlist/batch") {
      const value=await result.json().catch(()=>null)
      if (value?.items?.length===0 && Array.isArray(value.rejected)) return value as T
    }
    if (!result.ok) throw new ForgeError(result.status);
    return result.status === 204 ? (undefined as T) : result.json();
  }
  return {
    aliases: () => request<Record<string, string>>("services/aliases"),
    watchlist: () =>
      request<Health & { monitoring?: Monitoring; items: (Watch & { created_at: string })[] }>(
        "watchlist",
      ),
    add: (domains: string[], origin: Origin, key: string) =>
      request<BatchResult>("watchlist/batch", "POST", { domains, origin }, key),
    remove: (id: string) =>
      request<void>("watchlist/" + encodeURIComponent(id), "DELETE"),
    preferences: () => request<{available:boolean;minimum:string}>("notifications"),
    setMinimum: (level:string) => request<{minimum:string}>("notifications?minimum="+encodeURIComponent(level),"POST"),
    scan: (id?:string, retry=false) => {
      const params = new URLSearchParams()
      if (id) params.set("watch_id",id)
      if (retry) params.set("retry_failed","true")
      return request<{check_id:string; watch_count:number}>("checks?"+params,"POST")
    },
    check: (id: string) => request<Check>("checks/" + encodeURIComponent(id)),
    alerts: (cursor?: string | null, limit = 20) =>
      request<{ items: Alert[]; next_cursor: string | null }>(
        "alerts?" +
          new URLSearchParams({
            limit: String(limit), detailed: "true",
            ...(cursor ? { cursor } : {}),
          }),
      ),
    feedback: (id: string, status: Feedback) =>
      request<{ id: string; status: Feedback }>(
        "alerts/" + encodeURIComponent(id),
        "PATCH",
        { status },
      ),
  };
}
