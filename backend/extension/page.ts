import {
  collectSignals,
  discover,
  ignoreStore,
  reasons,
  type LocalSignal,
  type Suggestion,
} from "./discovery";
import { createForgeClient, type Origin } from "./client";
const el = (id: string) => document.getElementById(id)!;
const input = (id: string) => el(id) as HTMLInputElement;
const user = location.search === "?user=demo-b" ? "demo-b" : "demo-a";
const inExtension = location.protocol === "chrome-extension:";
const key = "forge-demo-ignored:" + user;
const store = inExtension
  ? ignoreStore(user)
  : {
      async read(): Promise<string[]> {
        return JSON.parse(localStorage.getItem(key) || "[]");
      },
      async set(domain: string, ignored: boolean) {
        const domains = new Set(await this.read());
        if (ignored) domains.add(domain);
        else domains.delete(domain);
        localStorage.setItem(key, JSON.stringify([...domains]));
      },
      async clear() {
        localStorage.removeItem(key);
      },
    };
let watched: string[] = [],
  suggestions: Suggestion[] = [],
  aliases: Record<string, string> = {};
let epoch = 0;
const show = (s: string) => (el("notice").textContent = s);
function line(parent: string, text: string) {
  const node = document.createElement("article");
  node.textContent = text;
  el(parent).append(node);
  return node;
}
function button(parent: HTMLElement, label: string, task: () => Promise<void>) {
  const b = document.createElement("button");
  b.textContent = label;
  b.onclick = () => void task();
  parent.append(b);
}
const base = inExtension ? "http://127.0.0.1:8000" : location.origin;
const api = createForgeClient(base, () => user);
async function demoDecisions() {
  const r = await fetch(base + "/v1/demo/decisions", {
    headers: { Authorization: "Bearer " + user },
    redirect: "error",
    cache: "no-store",
  });
  if (r.status === 404) return [];
  if (!r.ok) throw Error("Demo unavailable");
  return r.json() as Promise<
    { title: string; method: string; decision: string; reason_code: string }[]
  >;
}
async function refresh() {
  const [list, alerts, map, decisions] = await Promise.all([
    api.watchlist(),
    api.alerts(),
    api.aliases(),
    demoDecisions(),
  ]);
  el("decisions").replaceChildren();
  if (!decisions.length)
    line("decisions", "Restart the demo server to load monitoring decisions.");
  for (const d of decisions) {
    const source =
      d.method === "model_review" ? "Validated model response" : "Local rules";
    line(
      "decisions",
      [
        d.title,
        source,
        d.decision === "review"
          ? "Under review"
          : d.decision === "confirmed"
            ? "Confirmed"
            : "Unrelated",
        d.reason_code.replaceAll("_", " "),
      ].join(" · "),
    );
  }
  aliases = map;
  watched = list.items.map((w: { domain: string }) => w.domain);
  const when = list.last_success_at
    ? new Date(list.last_success_at).toLocaleString("en-CA")
    : "Never";
  el("watched").textContent =
    `Source health: ${list.source_health} · Last successful check: ${when}`;
  for (const w of list.items) {
    const row = line(
      "watched",
      w.domain +
        " · " +
        (w.coverage === "mapped" ? "Verified service" : "Exact domain only"),
    );
    button(row, "Stop monitoring", async () => {
      if (
        confirm(
          "Stop monitoring this service and remove its alerts and pending notifications?",
        )
      ) {
        await api.remove(w.id);
        await refresh();
      }
    });
  }
  el("inbox").textContent = alerts.items.length ? "" : "No alerts yet.";
  for (const a of alerts.items) {
    const row = line(
      "inbox",
      a.service.domain +
        " · " +
        a.report.notification_title +
        " · " +
        a.status.replaceAll("_", " ") +
        " · " +
        a.report.severity +
        " / " +
        a.report.confidence +
        " · Personal exposure unknown · " +
        a.report.claims.map((c: { text: string }) => c.text).join(" ") +
        " " +
        a.report.actions.join(" ") +
        " · " +
        a.sources.map((s: { url: string }) => s.url).join(" "),
    );
    for (const status of ["resolved", "not_relevant"] as const)
      button(
        row,
        status === "resolved" ? "Mark resolved" : "Not relevant",
        async () => {
          await api.feedback(a.id, status);
          await refresh();
        },
      );
  }
  await render();
}
async function add(domains: string[], origin: Origin = "discovery") {
  const result = await api.add(domains, origin, crypto.randomUUID());
  input("domain").value = "";
  await refresh();
  if (!result.check_id) {
    show("Already on your watchlist.");
    return;
  }
  for (let n = 0; n < 15; n++) {
    const c = await api.check(result.check_id);
    show(
      c.source_health !== "ok"
        ? "Added. Monitoring data is temporarily unavailable. · " +
            c.source_health
        : "Added · Check " +
            c.status +
            " · Matches: " +
            c.matched_count +
            " · Reports pending: " +
            c.pending_reports,
    );
    if (c.status === "done" && !c.pending_reports) break;
    await new Promise((r) => setTimeout(r, 1000));
  }
  await refresh();
}
async function render() {
  const ignored = await store.read();
  el("ignored").replaceChildren();
  for (const d of ignored)
    button(el("ignored"), "Restore " + d, async () => {
      await store.set(d, false);
      await render();
    });
  el("items").replaceChildren();
  const visible = suggestions.filter(
    (s) => !watched.includes(s.domain) && !ignored.includes(s.domain),
  );
  const recommended = visible
    .filter((s) => s.tier === "recommended")
    .slice(0, 100)
    .map((s) => s.domain);
  if (recommended.length)
    button(el("items"), `Add recommended sites (${recommended.length})`, () =>
      add(recommended),
    );
  for (const s of visible) {
    const row = line(
      "items",
      "You may have used " +
        s.domain +
        " · " +
        s.score +
        " · " +
        s.tier +
        " · " +
        "Local rules" +
        " · " +
        s.reasonCodes.map((k) => reasons[k]).join(", "),
    );
    button(row, "Add", () => add([s.domain]));
    button(row, "Ignore", async () => {
      await store.set(s.domain, true);
      await render();
    });
  }
}
function clearScan() {
  epoch++;
  suggestions = [];
  el("items").replaceChildren();
  el("coverage").textContent = "";
}
if (inExtension)
  chrome.permissions.onRemoved.addListener((p) => {
    if (p.permissions?.includes("history")) clearScan();
  });
async function scan(real: boolean) {
  clearScan();
  const current = epoch;
  if (
    real &&
    !(await chrome.permissions.request({ permissions: ["history"] }))
  ) {
    el("coverage").textContent =
      "History access denied. You can still add a domain manually.";
    return;
  }
  await refresh();
  const sample: LocalSignal[] = [
    "notes.example",
    "news.example",
    "mail.example",
  ].map((domain, i) => ({
    domain,
    activeDays: 3,
    lastSeenDaysAgo: 1,
    loginDays: 0,
    accountSettingsDays: i === 1 ? 0 : 1,
    personalAreaDays: 0,
  }));
  const data = real
    ? await collectSignals(aliases)
    : { signals: sample, coverage: "complete_for_query" as const };
  const result = await discover(data.signals, watched, [], aliases, {
    coverage: data.coverage,
    includeHidden: input("hidden").checked,
  });
  if (epoch !== current) return;
  suggestions = result.items;
  el("coverage").textContent =
    (real ? "Browser history" : "Sample history") +
    " · " +
    {
      complete_for_query: "Query complete",
      partial: "Partial results",
      permission_denied: "History access denied",
    }[result.coverage] +
    " · Scores rank suggestions. They do not prove you have an account.";
  await render();
}
el("manual").onclick = () => add([input("domain").value], "manual");
el("demo").onclick = () => scan(false);
if (inExtension) {
  el("scan").onclick = () => scan(true);
} else {
  el("scan").remove();
  el("scope").textContent =
    "This demo uses sample history only. Select “Use sample history” to see suggestions based on local rules. Add a site to see its simulated report in the inbox.";
}
el("clear").onclick = async () => {
  await store.clear();
  await render();
};
el("refresh").onclick = refresh;
el("user").onchange = () => {
  const selected = input("user").value;
  clearScan();
  location.replace("index.html?user=" + selected);
};
input("user").value = user;
window.onunhandledrejection = () =>
  show("Request failed. Check the domain, permissions and local server.");
void refresh();
