import { parse } from "tldts";

export type LocalSignal = {
  domain: string;
  activeDays: number;
  lastSeenDaysAgo: number;
  loginDays: number;
  accountSettingsDays: number;
  personalAreaDays: number;
};
export type Suggestion = {
  domain: string;
  score: number;
  reasonCodes: string[];
  tier: "recommended" | "review";
  mode: "rules";
};
export type DiscoveryResult = {
  items: Suggestion[];
  coverage: "complete_for_query" | "partial" | "permission_denied";
};
type Aliases = Record<string, string>;
type Coverage = DiscoveryResult["coverage"];
const day = 86400000;
function hostOf(host: string) {
  if (/[:/@?#\\\s%]/.test(host)) return null;
  try {
    const value = new URL("https://" + host).hostname.replace(/\.$/, "");
    const info = parse(value, { allowPrivateDomains: true });
    if (
      !info.domain ||
      info.isIp ||
      value.endsWith(".home.arpa") ||
      !(info.isIcann || info.isPrivate || value.endsWith(".example"))
    )
      return null;
    return value;
  } catch {
    return null;
  }
}
function canonical(input: string, aliases: Aliases) {
  const host = hostOf(input);
  return host && (Object.hasOwn(aliases, host) ? hostOf(aliases[host]) : host);
}
type Tag = "login" | "settings" | "personal" | "active";
export type PathRules = Record<
  string,
  Partial<Record<Exclude<Tag, "active">, RegExp>>
>;
export const paths: PathRules = {
  "notes.example": {
    settings: /^\/settings(\/|$)/,
    personal: /^\/workspace(\/|$)/,
    login: /^\/login\/?$/,
  },
  "github.com": {
    settings: /^\/settings\/(profile|account)\/?$/,
    personal: /^\/notifications\/?$/,
    login: /^\/login\/?$/,
  },
};
function classify(
  url: string,
  aliases: Aliases,
  rules: PathRules,
): { domain: string; tag: Tag } | undefined {
  try {
    const u = new URL(url);
    if (
      !["http:", "https:"].includes(u.protocol) ||
      u.username ||
      u.password ||
      u.port
    )
      return;
    const path = u.pathname;
    if (
      /(?:^|\/)(oauth2?|callback|authorize|redirect|sso|embed|assets|static)(?:\/|$)|\.(js|css|png|svg|jpg|ico|woff2?)$/i.test(
        path,
      )
    )
      return;
    const domain = canonical(u.hostname, aliases);
    if (!domain) return;
    const tag =
      (["settings", "personal", "login"] as const).find((k) =>
        rules[domain]?.[k]?.test(path),
      ) ?? "active";
    return { domain, tag };
  } catch {
    return;
  }
}
function dateIndex(ms: number) {
  const d = new Date(ms);
  return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / day;
}
export async function collectSignals(
  aliases: Aliases = {},
  signal?: AbortSignal,
  api = chrome,
  now = Date.now(),
  rules = paths,
): Promise<{ signals: LocalSignal[]; coverage: Coverage }> {
  const denied = () => ({
    signals: [],
    coverage: "permission_denied" as const,
  });
  const permitted = () =>
    api.permissions.contains({ permissions: ["history"] }).catch(() => false);
  if (!(await permitted())) return denied();
  const startTime = now - 90 * day;
  const buckets = new Map<string, Record<Tag, Set<number>>>();
  let revoked = false,
    partial = false,
    index = 0;
  const removed = (p: chrome.permissions.Permissions) => {
    if (p.permissions?.includes("history")) {
      revoked = true;
      buckets.clear();
    }
  };
  api.permissions.onRemoved.addListener(removed);
  try {
    const pages = await api.history.search({
      text: "",
      startTime,
      endTime: now,
      maxResults: 2000,
    });
    partial = pages.length >= 2000;
    async function worker() {
      while (
        !revoked &&
        !signal?.aborted &&
        index < Math.min(pages.length, 2000)
      ) {
        const url = pages[index++].url;
        if (!url) continue;
        const info = classify(url, aliases, rules);
        if (!info) continue;
        try {
          // Chrome requires the original URL as the local lookup key only.
          const visits = await api.history.getVisits({ url });
          if (revoked || signal?.aborted) return;
          for (const { visitTime: t } of visits) {
            if (!t || t < startTime || t > now) continue;
            if (!buckets.has(info.domain))
              buckets.set(info.domain, {
                active: new Set(),
                settings: new Set(),
                personal: new Set(),
                login: new Set(),
              });
            const entry = buckets.get(info.domain)!;
            entry.active.add(dateIndex(t));
            entry[info.tag].add(dateIndex(t));
          }
        } catch {
          partial = true;
          if (!(await permitted())) {
            revoked = true;
            buckets.clear();
            return;
          }
        }
      }
    }
    await Promise.all(Array.from({ length: 4 }, worker));
    if (!(await permitted()) || revoked) return denied();
    const signals = Array.from(buckets, ([domain, v]) => ({
      domain,
      activeDays: v.active.size,
      lastSeenDaysAgo: dateIndex(now) - Math.max(...v.active),
      loginDays: v.login.size,
      accountSettingsDays: v.settings.size,
      personalAreaDays: v.personal.size,
    }));
    return {
      signals,
      coverage: partial || signal?.aborted ? "partial" : "complete_for_query",
    };
  } catch {
    return revoked || !(await permitted())
      ? denied()
      : { signals: [], coverage: "partial" };
  } finally {
    buckets.clear();
    api.permissions.onRemoved.removeListener(removed);
  }
}

export const reasons: Record<string, string> = {
  settings: "Visited account settings",
  personal: "Opened a personal area on at least two days",
  login: "Visited the sign-in page on at least two days",
  active: "Visited on at least three days",
  recent: "Visited in the last 30 days",
};
export async function discover(
  signals: LocalSignal[],
  watched: string[],
  ignored: string[],
  aliases: Aliases,
  opts: {
    coverage?: Coverage;
    includeHidden?: boolean;
  } = {},
): Promise<DiscoveryResult> {
  const coverage = opts.coverage ?? "complete_for_query";
  if (coverage === "permission_denied") return { items: [], coverage };
  const exclude = new Set(
    [...watched, ...ignored].map((x) => canonical(x, aliases)),
  );
  const items = new Map<string, Suggestion>();
  for (const s of signals) {
    const domain = canonical(s.domain, aliases);
    if (
      !domain ||
      exclude.has(domain) ||
      s.lastSeenDaysAgo > 90 ||
      s.activeDays < 1
    )
      continue;
    let score = 0;
    const reasonCodes: string[] = [];
    function add(code: string, value: number) {
      score += value;
      reasonCodes.push(code);
    }
    if (s.accountSettingsDays >= 1) add("settings", 40);
    if (s.personalAreaDays >= 2) add("personal", 25);
    if (s.loginDays >= 2) add("login", 10);
    if (s.activeDays >= 3) add("active", 15);
    if (s.lastSeenDaysAgo <= 30) add("recent", 10);
    if (score < 35 && !opts.includeHidden) continue;
    const strong = s.accountSettingsDays >= 1 || s.personalAreaDays >= 2;
    const item: Suggestion = {
      domain,
      score,
      reasonCodes,
      tier: score >= 60 && strong ? "recommended" : "review",
      mode: "rules",
    };
    if ((items.get(domain)?.score ?? -1) < score) items.set(domain, item);
  }
  const sorted = [...items.values()].sort(
    (a, b) => b.score - a.score || a.domain.localeCompare(b.domain),
  );
  return { items: sorted, coverage };
}

export function ignoreStore(user: string, storage = chrome.storage.local) {
  const key = "ignored:" + user;
  const read = async () => ((await storage.get(key))[key] ?? []) as string[];
  return {
    read,
    async set(domain: string, ignore: boolean) {
      const values = new Set(await read());
      if (ignore) values.add(domain);
      else values.delete(domain);
      await storage.set({ [key]: [...values] });
    },
    clear: () => storage.remove(key),
  };
}
