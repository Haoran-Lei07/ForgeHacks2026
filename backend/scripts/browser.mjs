// Run after build. This harness uses forge_test only.
import { chromium } from "../.tools/node_modules/playwright-core/index.mjs";
import { resolve } from "node:path";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { spawn } from "node:child_process";
import assert from "node:assert/strict";
import { setTimeout as delay } from "node:timers/promises";
const path = resolve(".local", "extension-test");
const web = process.argv.includes("--web");
if (!web) {
  // Keep the real demo at 8000 intact. Only rewrite the loopback port in this test copy.
  await mkdir(path, { recursive: true });
  for (const file of ["manifest.json", "page.js", "index.html", "open.js"]) {
    const source = await readFile(resolve("extension", file), "utf8");
    await writeFile(
      resolve(path, file),
      source.replaceAll("127.0.0.1:8000", "127.0.0.1:8002"),
    );
  }
}
const python = resolve(".venv/Scripts/python.exe");
const start = (args, extra = {}) =>
  spawn(python, ["-m", ...args], {
    windowsHide: true,
    env: { ...process.env, FORGE_MODE: "test", ...extra },
    stdio: "inherit",
  });
const api = start([
  "uvicorn",
  "forge.api:app",
  "--host",
  "127.0.0.1",
  "--port",
  web ? "8001" : "8002",
  "--no-proxy-headers",
  "--no-access-log",
]);
const agent = start(
  [
    "uvicorn",
    "scripts.mock_agent:app",
    "--host",
    "127.0.0.1",
    "--port",
    "8100",
    "--no-access-log",
    "--no-proxy-headers",
  ],
  { FORGE_MOCK_ASYNC: web ? "0" : "1" },
);
const worker = start(["forge.worker", "run"], { FORGE_DEMO_C_PORT: "8100" });
let ctx;
try {
  ctx = await chromium.launchPersistentContext(
    "", // Let Playwright remove the temporary profile when the context closes.
    {
      channel: "msedge",
      headless: true,
      args: web
        ? ["--disable-background-networking"]
        : [
            "--disable-extensions-except=" + path,
            "--load-extension=" + path,
            "--no-first-run",
            "--disable-background-networking",
          ],
    },
  );
  const sw = web
    ? null
    : (ctx.serviceWorkers()[0] ??
      (await ctx.waitForEvent("serviceworker", { timeout: 8000 })));
  const page = await ctx.newPage();
  const sent = [];
  page.on("request", (r) => {
    if (r.method() === "POST") sent.push(r.postDataJSON());
  });
  page.on("pageerror", (e) => console.log(e.message));
  page.setDefaultTimeout(12000);
  await delay(1000);
  if (
    api.exitCode !== null ||
    worker.exitCode !== null ||
    agent.exitCode !== null
  )
    throw Error("Server startup failed");
  await page.goto(
    web
      ? "http://127.0.0.1:8001/"
      : "chrome-extension://" + new URL(sw.url()).host + "/index.html",
  );
  if (web) assert.equal(await page.locator("#scan").count(), 0);
  await page
    .locator("#watched")
    .getByText(/mail.example/)
    .waitFor();
  assert.equal(await page.locator("html").getAttribute("lang"), "en-CA");
  assert.equal(await page.locator("#model").count(), 0);
  await page
    .locator("#decisions")
    .getByText(/Example Holdings.*Under review/)
    .waitFor();
  await page
    .locator("#decisions")
    .getByText(/Notes Example.*Confirmed/)
    .waitFor();
  await page.getByRole("button", { name: "Use sample history" }).click();
  await page
    .locator("#items")
    .getByText(/notes.example.*65/)
    .waitFor();
  assert.equal(sent.length, 0);
  await page
    .locator("#items")
    .getByText(/Add recommended sites/)
    .click();
  await page
    .locator("#inbox")
    .getByText(/notes.example/)
    .waitFor();
  assert.deepEqual(sent, [{ domains: ["notes.example"], origin: "discovery" }]);
  await page.selectOption("#user", "demo-b");
  await page.waitForURL("**/index.html?user=demo-b");
  await page.locator("#inbox").getByText("No alerts yet.").waitFor();
  await page.fill("#domain", "notes.example");
  await page.click("#manual");
  await page
    .locator("#inbox")
    .getByText(/notes.example/)
    .waitFor();
  console.log(
    web ? "PASS web" : "PASS MV3",
    "synthetic discovery, confirmation, HTTP mock C",
    web ? "200" : "202 + callback",
    "second user",
  );
} finally {
  if (ctx) await ctx.close();
  api.kill();
  worker.kill();
  agent.kill();
}
