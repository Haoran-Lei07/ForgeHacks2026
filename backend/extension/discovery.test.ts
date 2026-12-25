import test from "node:test";
import assert from "node:assert/strict";
import {
  collectSignals,
  discover,
  ignoreStore,
  type LocalSignal,
} from "./discovery";
const day = 86400000,
  now = new Date(2026, 11, 23, 12).getTime();
const base: LocalSignal = {
  domain: "notes.example",
  activeDays: 3,
  lastSeenDaysAgo: 1,
  loginDays: 0,
  accountSettingsDays: 1,
  personalAreaDays: 0,
};
const aliases = { "app.notes.example": "notes.example" };
function fake(urls: string[], allowed = true, fail = false, revoke = false) {
  let listener: (p: { permissions: string[] }) => void;
  let calls = 0,
    peak = 0,
    running = 0;
  const api = {
    permissions: {
      contains: async () => allowed,
      onRemoved: {
        addListener: (fn: typeof listener) => (listener = fn),
        removeListener: () => {},
      },
    },
    history: {
      search: async (q: object) => {
        calls++;
        assert.deepEqual(q, {
          text: "",
          startTime: now - 90 * day,
          endTime: now,
          maxResults: 2000,
        });
        return urls.map((url) => ({
          url,
          title: "secret-title",
          visitCount: 100,
        }));
      },
      getVisits: async () => {
        running++;
        peak = Math.max(peak, running);
        await Promise.resolve();
        running--;
        if (revoke) listener({ permissions: ["history"] });
        if (fail) throw Error();
        return [0, 0, 1, 2, 91, -1].map((i) => ({ visitTime: now - i * day }));
      },
    },
  };
  return {
    api: api as unknown as typeof chrome,
    calls: () => calls,
    peak: () => peak,
  };
}
test("01 denied and revoked", async () => {
  const f = fake([], false);
  assert.equal(
    (await collectSignals({}, undefined, f.api, now)).coverage,
    "permission_denied",
  );
  assert.equal(f.calls(), 0);
  assert.deepEqual(
    await collectSignals(
      {},
      undefined,
      fake(["https://notes.example/"], true, false, true).api,
      now,
    ),
    { signals: [], coverage: "permission_denied" },
  );
});
test("02 local calendar, discard URL secrets, callbacks, private hosts", async () => {
  const f = fake([
    "https://app.notes.example/settings?secret=42#secret",
    "https://notes.example/settings",
    "https://a.example/oauth/callback",
    "http://127.0.0.1/",
    "https://name:pw@b.example/",
    "file:///x",
    "http://intranet/",
    "http://foo.local/",
  ]);
  const result = await collectSignals(aliases, undefined, f.api, now);
  assert.deepEqual(result.signals, [
    { ...base, lastSeenDaysAgo: 0, accountSettingsDays: 3 },
  ]);
});
test("bounds and failures", async () => {
  const f = fake(Array(2000).fill("https://notes.example/"));
  assert.equal(
    (await collectSignals({}, undefined, f.api, now)).coverage,
    "partial",
  );
  assert.equal(f.peak(), 4);
  assert.equal(
    (
      await collectSignals(
        {},
        undefined,
        fake(["https://notes.example/"], true, true).api,
        now,
      )
    ).coverage,
    "partial",
  );
});
test("03 explain 65 and hide 25", async () => {
  const { items } = await discover(
    [base, { ...base, domain: "news.example", accountSettingsDays: 0 }],
    [],
    [],
    {},
  );
  assert.deepEqual(items, [
    {
      domain: base.domain,
      tier: "recommended",
      score: 65,
      reasonCodes: ["settings", "active", "recent"],
      mode: "rules",
    },
  ]);
  assert.equal(
    (
      await discover(
        [{ ...base, accountSettingsDays: 0 }],
        [],
        [],
        {},
        { includeHidden: true },
      )
    ).items[0].score,
    25,
  );
});
test("04 aliases, ignores and tenant boundaries", async () => {
  const signals = [
    "App.Notes.Example.",
    "mail.example",
    "a.github.io",
    "b.github.io",
  ].map((domain) => ({ ...base, domain }));
  assert.deepEqual(
    (
      await discover(signals, ["notes.example"], ["mail.example"], aliases)
    ).items.map((x) => x.domain),
    ["a.github.io", "b.github.io"],
  );
  const values: Record<string, string[]> = {};
  const storage = {
    set: async (x: object) => Object.assign(values, x),
    get: async () => values,
    remove: async (k: string) => delete values[k],
  } as unknown as typeof chrome.storage.local;
  const a = ignoreStore("a", storage),
    b = ignoreStore("b", storage);
  await a.set("notes.example", true);
  assert.deepEqual(await b.read(), []);
  await a.set("notes.example", false);
  assert.deepEqual(await a.read(), []);
  await a.set("notes.example", true);
  await a.clear();
  assert.deepEqual(await a.read(), []);
});
test("05 discovery uses local rules even when a browser model is available", async () => {
  let accessed = false;
  Object.defineProperty(globalThis, "LanguageModel", {
    configurable: true,
    get() {
      accessed = true;
      return {};
    },
  });
  try {
    const sample = { ...base, activeDays: 1 };
    const out = await discover([sample], [], [], {});
    assert.equal(out.items[0].mode, "rules");
    assert.equal(out.items[0].score, 50);
    assert.equal(out.items[0].tier, "review");
    assert.equal(accessed, false);
  } finally {
    Reflect.deleteProperty(globalThis, "LanguageModel");
  }
});
