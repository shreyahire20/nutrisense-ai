/**
 * Screenshot and layout audit of every screen (specs/NUTRI-18.md AC-3, AC-6, AC-9).
 *
 * Not part of the default E2E run: the suite in ./tests proves behaviour, this walks the same
 * journeys to record what each screen *looks* like, because the two defects that started
 * NUTRI-18 were invisible to the behavioural tests. At every screen it saves a 375 px and a
 * 1280 px full-page screenshot and checks two things the eye would otherwise have to:
 *   - no horizontal scroll at 375 px (AC-3);
 *   - every visible interactive element is at least 44×44 px (AC-6).
 *
 * Run:  SCREENSHOTS=after npx playwright test --project=chromium
 * SCREENSHOTS=before records the old UI and reports violations without failing on them.
 * SCREENSHOT_THEME=dark switches to the dark colour scheme (after-only, 375 px).
 */
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const PHASE = process.env.SCREENSHOTS ?? "after";
const THEME = process.env.SCREENSHOT_THEME === "dark" ? "dark" : "light";
const OUT = path.join(
  __dirname,
  "..",
  "..",
  "docs",
  "screenshots",
  "nutri-18",
  THEME === "dark" ? `${PHASE}-dark` : PHASE,
);
const FIXTURES = path.join(__dirname, "..", "fixtures");
const PHONE = { width: 375, height: 812 };
const DESKTOP = { width: 1280, height: 800 };
const MIN_TARGET = 44;

interface Violation {
  screen: string;
  kind: "horizontal-scroll" | "small-target";
  detail: string;
}
const violations: Violation[] = [];

/** Selector for what a finger lands on. Checkbox/radio inputs are measured by their label. */
const TARGETS = [
  "button",
  "a[href]",
  "select",
  'input:not([type="checkbox"]):not([type="radio"]):not([type="file"])',
  "label:has(> input[type=checkbox])",
  "label:has(> input[type=radio])",
  "label[for]",
].join(",");

async function audit(page: Page, screen: string) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  if (overflow > 0) {
    violations.push({ screen, kind: "horizontal-scroll", detail: `${overflow}px too wide` });
  }
  // The root clips horizontal overflow (so entrance slides never show a scrollbar), which would
  // also hide a real layout overflow from the check above – so check every element's box too.
  const offscreen = await page.$$eval("body *", (elements) =>
    elements
      .filter((el) => {
        const box = el.getBoundingClientRect();
        const style = getComputedStyle(el);
        return box.width > 0 && style.visibility !== "hidden" && box.right > window.innerWidth + 1;
      })
      .filter((el) => !el.closest("[aria-hidden=true], .visually-hidden"))
      .slice(0, 5)
      .map((el) => `${el.tagName.toLowerCase()}.${el.className} right=${Math.round(el.getBoundingClientRect().right)}`),
  );
  for (const detail of offscreen) violations.push({ screen, kind: "horizontal-scroll", detail });
  const small = await page.$$eval(
    TARGETS,
    (elements, min) =>
      elements
        .filter((el) => {
          const box = el.getBoundingClientRect();
          const style = getComputedStyle(el);
          const visible =
            box.width > 1 && box.height > 1 && style.visibility !== "hidden" && style.display !== "none";
          return visible && (box.width < min || box.height < min);
        })
        .map((el) => {
          const box = el.getBoundingClientRect();
          const name = (el.getAttribute("aria-label") ?? el.textContent ?? "").trim().slice(0, 40);
          return `${el.tagName.toLowerCase()} "${name}" ${Math.round(box.width)}×${Math.round(box.height)}`;
        }),
    MIN_TARGET,
  );
  for (const detail of small) violations.push({ screen, kind: "small-target", detail });
}

let counter = 0;

/** Record one screen: audit at phone width, then a phone and a desktop screenshot. */
async function shot(page: Page, name: string) {
  counter += 1;
  const file = `${String(counter).padStart(2, "0")}-${name}`;
  // Let entrance transitions settle so the picture is the resting state.
  await page.waitForTimeout(450);
  await audit(page, name);
  // A full-page capture keeps sticky elements at their viewport position, which paints the
  // bottom action bar over the middle of the page. For the picture only, let them sit in flow
  // (where they are when scrolled to the end); the audit above ran on the real layout.
  const flat = await page.addStyleTag({
    content: "header.navbar, footer.action-bar { position: static !important; }",
  });
  await page.screenshot({ path: path.join(OUT, `${file}-375.png`), fullPage: true });
  if (THEME === "light") {
    await page.setViewportSize(DESKTOP);
    await page.waitForTimeout(150);
    await page.screenshot({ path: path.join(OUT, `${file}-1280.png`), fullPage: true });
    await page.setViewportSize(PHONE);
  }
  await flat.evaluate((node) => node.remove());
}

test.use({ viewport: PHONE, colorScheme: THEME });

test("NUTRI-18: every screen, recorded and audited", async ({ page }) => {
  test.setTimeout(240_000);
  fs.mkdirSync(OUT, { recursive: true });
  const email = `shots-${PHASE}-${THEME}-${Date.now()}@example.com`;

  // --- Login and signup ---
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "NutriSense AI" })).toBeVisible();
  await shot(page, "login");
  await page.getByLabel("Email").fill("someone@example.com");
  await page.getByLabel("Password").fill("wrong password");
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await shot(page, "login-error");
  await page.getByRole("button", { name: /new here\? create an account/i }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("correct horse battery");
  await shot(page, "signup");
  await page.getByRole("button", { name: "Sign up", exact: true }).click();

  // --- Onboarding ---
  await expect(page.getByRole("heading", { name: /tell us about you/i })).toBeVisible();
  await page.locator("button[aria-pressed]").first().click();
  await page.locator("button[aria-pressed]").nth(3).click();
  await shot(page, "onboarding");
  await page.getByRole("button", { name: "Continue" }).click();

  // --- Home, no plan yet ---
  await expect(page.getByRole("heading", { name: "NutriSense AI" })).toBeVisible();
  await shot(page, "home-no-plan");

  // --- Empty states reached before any data exists ---
  await page.getByRole("button", { name: /today's checklist/i }).click();
  await expect(page.getByText(/no active diet plan yet/i)).toBeVisible();
  await shot(page, "checklist-no-plan");
  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: /meal history/i }).click();
  await expect(page.getByText(/no meals logged/i)).toBeVisible();
  await shot(page, "history-empty");
  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: /nutrition dashboard/i }).click();
  await expect(page.getByText(/no meals logged/i)).toBeVisible();
  await shot(page, "dashboard-empty");
  await page.getByRole("button", { name: "Back" }).click();

  // --- Meal photo journey ---
  await page.getByRole("button", { name: /log a meal from a photo/i }).click();
  await expect(page.getByRole("heading", { name: /log a meal/i })).toBeVisible();
  await shot(page, "meal-upload");
  await page.setInputFiles('input[type="file"]:not([capture])', path.join(FIXTURES, "meal.jpg"));
  await expect(page.getByRole("heading", { name: /check your meal/i })).toBeVisible();
  await shot(page, "meal-review");
  await page.getByRole("button", { name: /confirm meal/i }).click();
  await expect(page.getByRole("heading", { name: /meal logged/i })).toBeVisible();
  await shot(page, "meal-logged");
  await page.getByRole("button", { name: "Done" }).click();

  // --- Diet plan journey ---
  await page.getByRole("button", { name: /upload a diet plan/i }).click();
  await expect(page.getByText(/choose the pdf your nutritionist gave you/i)).toBeVisible();
  await shot(page, "plan-upload");
  await page.setInputFiles('input[type="file"]:not([capture])', path.join(FIXTURES, "plan.pdf"));
  await expect(page.getByRole("heading", { name: /check your plan/i })).toBeVisible({ timeout: 30_000 });
  await shot(page, "plan-review");
  await page.getByRole("button", { name: /confirm plan/i }).click();
  await expect(page.getByRole("heading", { name: /your plan is active/i })).toBeVisible();
  await shot(page, "plan-activated");
  await page.getByRole("button", { name: "Done" }).click();

  // --- Home with a plan, then the three WP6 screens with data ---
  await expect(page.getByText(/active plan/i)).toBeVisible();
  await shot(page, "home");
  await page.getByRole("button", { name: /today's checklist/i }).click();
  const slot = page.getByRole("button", { name: /breakfast/i });
  await slot.click();
  await expect(slot).toHaveAttribute("aria-pressed", "true");
  await shot(page, "checklist");
  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: /meal history/i }).click();
  await expect(page.getByText(/grilled chicken/)).toBeVisible();
  await shot(page, "history");
  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: /nutrition dashboard/i }).click();
  await expect(page.getByText(/1 meal/)).toBeVisible();
  await shot(page, "dashboard-today");
  await page.getByRole("button", { name: "This week" }).click();
  await expect(page.getByRole("button", { name: "This week" })).toHaveAttribute("aria-pressed", "true");
  await shot(page, "dashboard-week");
  await page.getByRole("button", { name: "Back" }).click();

  // --- Error states, forced by failing the API from the browser side ---
  await page.route("**/checklist_log/meals**", (route) => route.abort());
  await page.getByRole("button", { name: /meal history/i }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await shot(page, "history-error");
  await page.unroute("**/checklist_log/meals**");
  await page.getByRole("button", { name: "Back" }).click();

  await page.getByRole("button", { name: /log a meal from a photo/i }).click();
  await page.route("**/meal_photo/analyze**", (route) => route.abort());
  await page.setInputFiles('input[type="file"]:not([capture])', path.join(FIXTURES, "meal.jpg"));
  await expect(page.getByRole("alert")).toBeVisible();
  await shot(page, "meal-upload-error");
  await page.unroute("**/meal_photo/analyze**");

  fs.writeFileSync(path.join(OUT, "audit.json"), `${JSON.stringify(violations, null, 2)}\n`);
  if (PHASE !== "before") expect(violations).toEqual([]);
});
