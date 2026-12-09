/**
 * Screenshot tour of the whole app, for the report.
 *
 * Unlike e2e/screenshots/screens.spec.ts — which records NUTRI-18's before/after evidence
 * against the stubbed E2E server — this one drives the *running dev stack*, so the food the
 * model names and the nutrition figures shown are real output from Gemini and USDA rather
 * than fixtures. That matters for a report: the pictures should show what the app actually
 * does, not what a stub was told to say.
 *
 * Start the stack first:  docker compose up -d
 * Then:                   node e2e/screenshots/app-tour.mjs
 *
 * Writes docs/screenshots/app/{light,dark}/NN-name-{375,1280}.png plus a README index.
 */
import { chromium } from "../node_modules/playwright/index.mjs";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, "..", "..");
const FIXTURES = path.join(HERE, "..", "fixtures");
const BASE = process.env.APP_URL ?? "http://localhost:5174";
const OUT = path.join(ROOT, "docs", "screenshots", "app");
const PHONE = { width: 375, height: 812 };
const DESKTOP = { width: 1280, height: 800 };

/**
 * Upload a file and wait for the screen that should follow, retrying when the model is
 * unavailable. Gemini returns 503 "high demand" in bursts (WP8 measured the same thing), and
 * a report screenshot of a transient outage would misrepresent the app.
 */
async function uploadUntil(page, file, heading, { attempts = 8, waitMs = 20000 } = {}) {
  for (let i = 1; i <= attempts; i += 1) {
    await page.setInputFiles('input[type="file"]:not([capture])', file);
    const arrived = await page
      .getByRole("heading", { name: heading })
      .waitFor({ timeout: waitMs })
      .then(() => true)
      .catch(() => false);
    if (arrived) return;
    const alert = await page.getByRole("alert").textContent().catch(() => null);
    process.stdout.write(`    attempt ${i}/${attempts} failed${alert ? `: ${alert.trim()}` : ""}\n`);
    await page.waitForTimeout(5000);
  }
  throw new Error(`the model never returned for ${path.basename(file)} — try again later`);
}

/** What each screen shows, for the index. Filled as the tour runs. */
const captured = [];

async function makeShot(page, theme) {
  let n = 0;
  return async function shot(name, caption) {
    n += 1;
    const file = `${String(n).padStart(2, "0")}-${name}`;
    await page.waitForTimeout(500); // let entrance transitions settle
    // Sticky chrome would otherwise paint over the middle of a full-page capture.
    const flat = await page.addStyleTag({
      content: "header.navbar, footer.action-bar { position: static !important; }",
    });
    await page.screenshot({ path: path.join(OUT, theme, `${file}-375.png`), fullPage: true });
    await page.setViewportSize(DESKTOP);
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(OUT, theme, `${file}-1280.png`), fullPage: true });
    await page.setViewportSize(PHONE);
    await flat.evaluate((node) => node.remove());
    if (theme === "light") captured.push({ file, name, caption });
    process.stdout.write(`  ${file}\n`);
  };
}

async function tour(page, theme) {
  const shot = await makeShot(page, theme);
  const email = `tour-${theme}-${Date.now()}@example.com`;

  // --- Auth (FR-01) ---
  await page.goto(BASE, { waitUntil: "networkidle" });
  await shot("login", "Log in. FR-01.");

  await page.getByLabel("Email").fill("someone@example.com");
  await page.getByLabel("Password").fill("wrong password");
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.getByRole("alert").waitFor({ timeout: 15000 });
  await shot(
    "login-error",
    "Rejected sign-in. Says the pair is wrong, never which half — FR-01, NFR-10.",
  );

  await page.getByRole("button", { name: /new here\? create an account/i }).click();
  await page.getByLabel("Name (optional)").fill("Sam Taylor").catch(() => {});
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("correct horse battery");
  await shot("signup", "Create an account. FR-01.");
  await page.getByRole("button", { name: "Sign up", exact: true }).click();

  // --- Onboarding (FR-02, NFR-09) ---
  await page.getByRole("heading", { name: /tell us about you/i }).waitFor({ timeout: 25000 });
  await page.locator("button[aria-pressed]").first().click();
  await page.locator("button[aria-pressed]").nth(3).click();
  await shot("onboarding", "Preference survey — every answer is a tap. FR-02, NFR-09.");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("heading", { name: "NutriSense AI" }).waitFor({ timeout: 25000 });
  await shot("home-empty", "Home before any data.");

  // --- Empty states, reachable only before data exists ---
  await page.getByRole("button", { name: /today's checklist/i }).click();
  await page.getByText(/no active diet plan yet/i).waitFor({ timeout: 15000 });
  await shot("checklist-empty", "Checklist with no plan — says how to get one. NFR-10.");
  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: /meal history/i }).click();
  await page.getByText(/no meals logged/i).waitFor({ timeout: 15000 });
  await shot("history-empty", "History with nothing logged yet.");
  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: /nutrition dashboard/i }).click();
  await page.getByText(/no meals logged/i).waitFor({ timeout: 15000 });
  await shot("dashboard-empty", "Dashboard with nothing logged yet.");
  await page.getByRole("button", { name: "Back" }).click();

  // --- Meal photo (FR-05 – FR-11) ---
  await page.getByRole("button", { name: /log a meal from a photo/i }).click();
  await page.getByRole("heading", { name: /log a meal/i }).waitFor({ timeout: 15000 });
  await shot("meal-upload", "Upload a meal photo. FR-05.");

  // Wrong file type, to show the error path before the happy one.
  await page.setInputFiles('input[type="file"]:not([capture])', path.join(FIXTURES, "plan.pdf"));
  await page.getByRole("alert").waitFor({ timeout: 20000 });
  await shot("meal-upload-error", "A non-image upload names the formats that work. NFR-10.");

  // Leave and re-enter so the happy path starts from a clean screen rather than inheriting
  // the rejected file's preview.
  await page.getByRole("button", { name: /cancel/i }).click();
  await page.getByRole("button", { name: /log a meal from a photo/i }).click();
  await page.getByRole("heading", { name: /log a meal/i }).waitFor({ timeout: 15000 });

  await uploadUntil(page, path.join(FIXTURES, "meal-plate.jpg"), /check your meal/i);
  await shot(
    "meal-review",
    "Live Gemini output, confirmation before commit: every item has a confidence, portions are tap-controlled, nothing is saved yet. FR-06, FR-07, FR-08, NFR-05.",
  );

  // Correct an item by tapping an alternative (FR-09).
  const alt = page.locator("button.chip, .chips button").first();
  if (await alt.isVisible().catch(() => false)) {
    await alt.click();
    await shot("meal-review-corrected", "Correcting a misidentified item with one tap. FR-09.");
  }

  await page.getByRole("button", { name: /confirm meal/i }).click();
  await page.getByRole("heading", { name: /meal logged/i }).waitFor({ timeout: 60000 });
  await shot(
    "meal-logged",
    "Logged, with real USDA values and their attribution — the model never supplies the numbers. FR-10, FR-11.",
  );

  const chip = page.locator("button.chip").first();
  if (await chip.isVisible().catch(() => false)) {
    await shot("quick-tap", "One tap-only question per meal. FR-25, FR-26, NFR-09.");
    await chip.click();
    await page.waitForTimeout(600);
    await shot("quick-tap-answered", "Answered, and not asked again for this meal. FR-25.");
  }
  await page.getByRole("button", { name: "Done" }).click();

  // --- Diet plan (FR-18 – FR-23) ---
  await page.getByRole("button", { name: /upload a diet plan/i }).click();
  await page.getByText(/choose the pdf your nutritionist gave you/i).waitFor({ timeout: 15000 });
  await shot("plan-upload", "Upload a nutritionist's PDF. FR-18.");
  await uploadUntil(page, path.join(FIXTURES, "plan.pdf"), /check your plan/i);
  await shot(
    "plan-review",
    "Side-by-side review of the live extraction. Every rule is editable and nothing activates until Confirm — the step that catches a misread restriction. FR-19, FR-21, FR-22, NFR-05.",
  );
  await page.getByRole("button", { name: /confirm plan/i }).click();
  await page.getByRole("heading", { name: /your plan is active/i }).waitFor({ timeout: 30000 });
  await shot("plan-activated", "Confirmed plan becomes a recurring daily checklist. FR-23.");
  await page.getByRole("button", { name: "Done" }).click();

  // --- The screens once there is data ---
  await page.getByRole("heading", { name: "NutriSense AI" }).waitFor({ timeout: 20000 });
  await shot("home", "Home with an active plan.");

  await page.getByRole("button", { name: /today's checklist/i }).click();
  await page.getByRole("heading", { name: /today's checklist/i }).waitFor({ timeout: 15000 });
  const slot = page.locator("button[aria-pressed='false']").first();
  await slot.click();
  await page.waitForTimeout(700);
  await shot("checklist", "Tap to tick a slot; state is per day and records who and when. FR-24, NFR-14.");
  await page.getByRole("button", { name: "Back" }).click();

  await page.getByRole("button", { name: /meal history/i }).click();
  await page.getByRole("heading", { name: /meal history/i }).waitFor({ timeout: 15000 });
  await shot("history", "Meal history for a chosen date. FR-27.");
  await page.getByRole("button", { name: "Back" }).click();

  await page.getByRole("button", { name: /nutrition dashboard/i }).click();
  await page.waitForTimeout(900);
  await shot("dashboard-today", "Daily totals, summed from logged meals only. FR-28.");
  await page.getByRole("button", { name: /this week/i }).click();
  await page.waitForTimeout(900);
  await shot("dashboard-week", "The ISO week with a per-day breakdown. FR-28.");
}

const browser = await chromium.launch();
try {
  for (const theme of ["light", "dark"]) {
    fs.mkdirSync(path.join(OUT, theme), { recursive: true });
    console.log(`\n=== ${theme} ===`);
    const context = await browser.newContext({ viewport: PHONE, colorScheme: theme });
    const page = await context.newPage();
    await tour(page, theme);
    await context.close();
  }
} finally {
  await browser.close();
}

// --- Index ---
const rows = captured
  .map((c) => `| \`${c.file}\` | ${c.caption} |`)
  .join("\n");
fs.writeFileSync(
  path.join(OUT, "README.md"),
  `# App screenshots

Every screen of NutriSense AI, for the Phase 1 report.

Captured against the **running application with its real integrations** — the foods named on
the review screen are live Google Gemini output and the nutrition figures are live USDA
FoodData Central records, not fixtures. Regenerate with:

\`\`\`bash
docker compose up -d
node e2e/screenshots/app-tour.mjs
\`\`\`

Each screen is captured at two widths and in both colour schemes:

| Folder | |
|---|---|
| \`light/…-375.png\` | Phone width, light |
| \`light/…-1280.png\` | Desktop width, light |
| \`dark/…\` | The same two widths, dark |

## Screens

| File | What it shows |
|---|---|
${rows}

## Not shown

**Deleting an upload and its derived data (NFR-12)** has no screen. The API supports it and
IT-05 tests it, but nothing in the SPA calls it yet, so there is nothing to photograph.
`,
);
console.log(`\nwrote ${captured.length} screens x 2 widths x 2 themes to ${OUT}`);
