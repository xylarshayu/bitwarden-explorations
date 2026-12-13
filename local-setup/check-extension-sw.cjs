// Loads the unpacked dev extension build in Playwright's Chromium (headless) and fetches from its MV3
// service worker, to see whether the worker accepts the self-signed dev-server certificate.
// Usage: CLIENTS_DIR=/path/to/clients node check-extension-sw.cjs <empty-profile-dir>
const path = require("path");
const CLIENTS = path.resolve(process.env.CLIENTS_DIR ?? path.join(__dirname, "../../clients"));
const { chromium } = require(require.resolve("@playwright/test", { paths: [CLIENTS] }));
const EXT = path.join(CLIENTS, "apps/browser/build");
(async () => {
  const ctx = await chromium.launchPersistentContext(process.argv[2], {
    channel: "chromium", headless: true, ignoreHTTPSErrors: true,
    args: [`--disable-extensions-except=${EXT}`, `--load-extension=${EXT}`],
  });
  ctx.on("requestfailed", (r) => console.log("  requestfailed:", r.url(), r.failure()?.errorText));
  const sw = ctx.serviceWorkers()[0] ?? (await ctx.waitForEvent("serviceworker", { timeout: 30000 }));
  console.log("service worker:", sw.url());
  for (const u of ["https://localhost:8080/api/alive", "http://localhost:8088/api/alive"]) {
    const r = await sw.evaluate(async (url) => {
      try { const res = await fetch(url); return `HTTP ${res.status} ${await res.text()}`; } catch (e) { return `FETCH FAILED: ${e}`; }
    }, u);
    console.log("fetch from SW", u, "->", r);
  }
  await ctx.close();
})().catch((e) => { console.error(e); process.exit(1); });
