import { test } from "node:test";
import assert from "node:assert/strict";
import { createForgeClient, ForgeError } from "./client";
test("retries preserve batch identity and get a fresh token", async () => {
  let n = 0;
  const api = createForgeClient(
    "http://127.0.0.1:8000",
    async () => "token" + ++n,
    async (url, options) => {
      assert.equal(url, "http://127.0.0.1:8000/v1/watchlist/batch");
      assert.equal(options?.redirect, "error");
      const headers = new Headers(options?.headers);
      assert.equal(headers.get("Authorization"), "Bearer token" + n);
      assert.equal(headers.get("Idempotency-Key"), "one-confirmation");
      assert.deepEqual(JSON.parse(String(options?.body)), {
        domains: ["notes.example"],
        origin: "csv",
      });
      return n === 1
        ? new Response("internal detail", { status: 429 })
        : Response.json({ status: "queued" });
    },
  );
  const add = () => api.add(["notes.example"], "csv", "one-confirmation");
  await assert.rejects(
    add(),
    (e) =>
      e instanceof ForgeError &&
      e.status === 429 &&
      !e.message.includes("detail"),
  );
  assert.equal((await add()).status, "queued");
});
test("reject insecure hosts and omit credentials on missing sessions", async () => {
  assert.throws(() => createForgeClient("http://example.com", () => "a"));
  const api = createForgeClient(
    "https://example.com",
    () => "",
    async () => {
      throw Error("Unexpected network call");
    },
  );
  await assert.rejects(api.watchlist(), ForgeError);
});
test("cursor continuation and empty deletion response", async () => {
  const api = createForgeClient(
    "https://example.com",
    () => "demo",
    async (url, options) => {
      if (options?.method === "DELETE")
        return new Response(null, { status: 204 });
      assert.equal(url, "https://example.com/v1/alerts?limit=10&cursor=next");
      return Response.json({ items: [], next_cursor: null });
    },
  );
  assert.equal((await api.alerts("next", 10)).next_cursor, null);
  assert.equal(await api.remove("watch"), undefined);
});
