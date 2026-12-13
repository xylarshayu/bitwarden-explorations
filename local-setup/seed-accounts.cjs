// Registers throwaway test accounts on the local stack through the web vault UI (headless Chromium).
// Usage: SEED_PASSWORD=... CLIENTS_DIR=/path/to/clients node seed-accounts.cjs a@example.test [b@example.test ...]
const path = require("path");
const CLIENTS = path.resolve(process.env.CLIENTS_DIR ?? path.join(__dirname, "../../clients"));
const { chromium } = require(require.resolve("@playwright/test", { paths: [CLIENTS] }));
const BASE = process.env.SEED_WEB ?? "https://localhost:8080";
const PASSWORD = process.env.SEED_PASSWORD;
const SHOTS = process.env.SHOTS_DIR;
(async () => {
  if (!PASSWORD) throw new Error("Set SEED_PASSWORD");
  const browser = await chromium.launch();
  for (const email of process.argv.slice(2)) {
    const page = await browser.newPage({ ignoreHTTPSErrors: true });
    page.on("response", (r) => r.status() >= 400 && console.log(`  HTTP ${r.status()} ${r.request().method()} ${r.url()}`));
    try {
      await page.goto(`${BASE}/#/signup`);
      await page.locator('input[formcontrolname="email"]').fill(email);
      await page.locator('input[formcontrolname="name"]').fill("E2E Test");
      await page.getByRole("button", { name: "Continue" }).click();
      await page.waitForURL(/finish-signup/, { timeout: 30000 });
      console.log(email, "went straight to finish-signup (no email verification step):", page.url().split("?")[0]);
      await page.locator("#input-password-form_new-password").fill(PASSWORD);
      await page.locator("#input-password-form_new-password-confirm").fill(PASSWORD);
      await page.locator("#input-password-form_check-for-breaches").uncheck();
      const resp = page.waitForResponse((r) => r.url().includes("/identity/accounts/register/finish"));
      await page.getByRole("button", { name: "Create account" }).click();
      const r = await resp;
      console.log(email, "register/finish", r.status());
      await page.waitForTimeout(3000);
      console.log(email, "after create:", page.url());
    } catch (e) {
      if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `seed-fail-${Date.now()}.png`) });
      throw e;
    }
    await page.close();
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
