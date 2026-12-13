// Logs in to the source-built web vault (headless), optionally adds one login item, reloads and lists item names.
// Usage: BW_EMAIL=... BW_PASSWORD=... CLIENTS_DIR=/path/to/clients node vault-check.cjs [add "Item name"]
const path = require("path");
const CLIENTS = path.resolve(process.env.CLIENTS_DIR ?? path.join(__dirname, "../../clients"));
const { chromium } = require(require.resolve("@playwright/test", { paths: [CLIENTS] }));
const BASE = process.env.SEED_WEB ?? "https://localhost:8080";
const SHOTS = process.env.SHOTS_DIR;
const [mode, itemName] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ ignoreHTTPSErrors: true });
  page.on("response", (r) => r.status() >= 400 && console.log(`  HTTP ${r.status()} ${r.request().method()} ${r.url().split("?")[0]}`));
  try {
    await page.goto(`${BASE}/#/login`);
    await page.getByTestId("login-email-input").fill(process.env.BW_EMAIL);
    await page.getByTestId("login-continue-button").click();
    await page.getByTestId("login-master-password-input").fill(process.env.BW_PASSWORD);
    await page.getByTestId("login-submit-button").click();
    await page.waitForURL(/#\/(vault|setup-extension)/, { timeout: 60000 });
    console.log("logged in, landed on:", page.url());
    if (page.url().includes("setup-extension")) {
      await page.getByRole("button", { name: "Add it later" }).click();
      await page.getByRole("link", { name: "Skip to web app" }).or(page.getByRole("button", { name: "Skip to web app" })).click();
      await page.waitForURL(/#\/vault/, { timeout: 30000 });
      console.log("skipped setup-extension guard, now:", page.url());
    }
    // New accounts get a "You're in! Welcome to Bitwarden" tour dialog on the vault page.
    const skipTour = page.getByRole("button", { name: "Skip", exact: true });
    if (await skipTour.isVisible({ timeout: 8000 }).catch(() => false)) {
      await skipTour.click();
      console.log("dismissed welcome tour dialog (Skip)");
    }
    if (mode === "add") {
      await page.getByRole("button", { name: /^\s*(New|Add)\s*$/ }).first().click();
      await page.getByRole("menuitem", { name: /^Login$/ }).first().click();
      await page.locator('input[formcontrolname="name"]').fill(itemName);
      await page.locator('input[formcontrolname="username"]').fill("bwx-user@example.test");
      const save = page.waitForResponse((r) => /\/api\/ciphers/.test(r.url()) && r.request().method() === "POST");
      await page.getByRole("button", { name: "Save", exact: true }).click();
      const r = await save;
      console.log("POST", r.url().split("?")[0], r.status());
      await page.waitForTimeout(1500);
      await page.reload();
      await page.waitForURL(/#\/vault/, { timeout: 30000 });
    }
    await page.waitForTimeout(4000);
    const want = itemName ?? process.env.EXPECT_ITEM;
    if (want) await page.getByText(want).first().waitFor({ timeout: 30000 });
    // Close any item dialog that a reload reopened, then read the vault list itself.
    if (await page.getByRole("dialog").isVisible().catch(() => false)) await page.keyboard.press("Escape");
    await page.waitForTimeout(1000);
    const listText = await page.locator("main").innerText();
    console.log("vault list:", (listText.match(/\d+ items?/) ?? ["?"])[0], "|", want ? (listText.includes(want) ? `"${want}" is listed` : `"${want}" is NOT listed`) : "");
    if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `vault-${mode ?? "list"}.png`) });
  } catch (e) {
    if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `vault-fail-${Date.now()}.png`) });
    throw e;
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
