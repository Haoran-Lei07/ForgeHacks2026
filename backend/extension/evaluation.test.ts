import { test } from "node:test";
import assert from "node:assert/strict";
import { discover } from "./discovery";

test("synthetic top five separate unjudged suggestions from negatives", async () => {
  const labels = new Map<string, boolean | null>([
    ["notes.example", true],
    ["mail.example", true],
    ["shared.example", false],
    ["unknown.example", null],
    ["music.example", true],
    ["news.example", false],
  ]);
  const signals = [...labels.keys()].map((domain) => ({
    domain,
    activeDays: 4,
    lastSeenDaysAgo: 2,
    loginDays: 0,
    accountSettingsDays: domain === "news.example" ? 0 : 1,
    personalAreaDays: 0,
  }));
  const { items } = await discover(signals, [], [], {});
  const top = items.slice(0, 5).map((s) => labels.get(s.domain));
  const judged = top.filter((label) => typeof label === "boolean");
  const confirmed = judged.filter(Boolean).length;
  assert.deepEqual(
    { confirmed, judged: judged.length, unjudged: top.length - judged.length },
    { confirmed: 3, judged: 4, unjudged: 1 },
  );
});
