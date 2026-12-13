// Headless check of the source-built web vault dev server: login page renders and /api/config is proxied to lite.
// Usage: CLIENTS_DIR=/path/to/clients node check-web.cjs
const path = require("path");
const CLIENTS = path.resolve(process.env.CLIENTS_DIR ?? path.join(__dirname, "../../clients"));
const { chromium } = require(require.resolve("@playwright/test", { paths: [CLIENTS] }));
const BASE = process.env.SEED_WEB ?? "https://localhost:8080";
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ ignoreHTTPSErrors: true });
  const errors = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text().slice(0, 300)));
  page.on("response", (r) => r.status() >= 400 && errors.push(`HTTP ${r.status()} ${r.request().method()} ${r.url()}`));
  const cfg = page.waitForResponse((r) => r.url().includes("/api/config"), { timeout: 60000 });
  await page.goto(`${BASE}/#/login`);
  const c = await cfg;
  const body = await c.json();
  console.log("api/config via dev server:", c.status(), c.url(), "version", body.version, "featureStates" in body ? "featureStates present" : "no featureStates");
  await page.getByTestId("login-email-input").waitFor({ timeout: 60000 });
  console.log("login page rendered:", await page.title(), page.url());
  console.log("heading:", (await page.locator("h1").first().innerText().catch(() => "")).trim());
  const direct = await page.request.get(`${BASE}/api/alive`);
  console.log("GET /api/alive via dev server:", direct.status(), await direct.text());
  if (errors.length) console.log("errors seen:\n  " + errors.join("\n  "));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
