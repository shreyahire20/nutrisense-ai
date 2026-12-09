/**
 * ST-01 (CONTEXT.md §9) – verifies AC-8 of specs/NUTRI-15.md (FR-01–FR-11, NFR-15):
 * the complete meal-photo journey in a real browser. Sign up, complete the survey, upload a
 * photo, correct a misidentified item, confirm, and find the meal in history.
 *
 * Runs on Chromium, Firefox and WebKit (NFR-15).
 */
import { expect, test } from "@playwright/test";
import path from "node:path";

const MEAL_PHOTO = path.join(__dirname, "..", "fixtures", "meal.jpg");

/** Each browser project gets its own account, since the three share one database. */
function account(browserName: string) {
  return {
    email: `st01-${browserName}-${Date.now()}@example.com`,
    password: "correct horse battery",
  };
}

test("ST-01: sign up, survey, upload, correct, confirm, meal appears in history", async ({
  page,
  browserName,
}) => {
  const user = account(browserName);

  // --- Sign up (FR-01) ---
  await page.goto("/");
  await page.getByRole("button", { name: /new here\? create an account/i }).click();
  await page.getByLabel("Email").fill(user.email);
  await page.getByLabel("Password").fill(user.password);
  await page.getByRole("button", { name: "Sign up", exact: true }).click();

  // --- Onboarding survey, tap-only (FR-02, NFR-09) ---
  await expect(page.getByRole("heading", { name: /tell us about you/i })).toBeVisible();
  const firstOption = page.locator("button[aria-pressed]").first();
  await firstOption.click();
  await expect(firstOption).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Continue" }).click();

  // --- Home (FR-03: the token from signup carries the session) ---
  await expect(page.getByRole("heading", { name: "NutriSense AI" })).toBeVisible();
  await page.getByRole("button", { name: /log a meal from a photo/i }).click();

  // --- Upload (FR-05) ---
  await expect(page.getByRole("heading", { name: /log a meal/i })).toBeVisible();
  await page.setInputFiles('input[type="file"]:not([capture])', MEAL_PHOTO);

  // --- Review: detections with confidence, nothing saved yet (FR-06, FR-08, NFR-05) ---
  await expect(page.getByRole("heading", { name: /check your meal/i })).toBeVisible();
  await expect(page.getByText("grilled chicken")).toBeVisible();
  await expect(page.getByText("white rice")).toBeVisible();
  // The low-confidence item is surfaced rather than silently accepted (UT-04, NFR-05).
  await expect(page.getByText(/low confidence/i)).toBeVisible();

  // --- Correct the misidentified item via a tap (FR-09) ---
  await page.getByRole("button", { name: "quinoa", exact: true }).click();
  // The item now reads "quinoa"; "white rice" moves into the alternatives so the tap is
  // reversible, which is why it is still on the page.
  await expect(page.locator(".item-label", { hasText: "quinoa" })).toBeVisible();
  await expect(page.locator(".item-label", { hasText: "white rice" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "white rice", exact: true })).toBeVisible();

  // --- Confirm (FR-08, FR-11) ---
  await page.getByRole("button", { name: /confirm meal/i }).click();
  await expect(page.getByRole("heading", { name: /meal logged/i })).toBeVisible();
  // Nutrition came from the food database, not from the model (FR-10): 165 kcal for the
  // chicken plus 90 for a small quinoa portion, totalled by the API. WP4 renders the label
  // and the macros as separate lines, so they are asserted separately.
  const chickenRow = page.getByRole("listitem").filter({ hasText: "grilled chicken" });
  await expect(chickenRow).toContainText("medium");
  await expect(chickenRow).toContainText("165 kcal");
  await expect(page.locator("p").filter({ hasText: "Total:" })).toContainText("255 kcal");
  // FR-10 made visible: the values are attributed to the food database.
  await expect(page.getByText(/USDA FoodData Central/i)).toBeVisible();

  // --- One tap-only question for this event (FR-25, NFR-09) ---
  const prompt = page.locator("section.card").filter({ hasText: /\?/ });
  if (await prompt.count()) {
    await expect(prompt.locator("input")).toHaveCount(0);
    await prompt.locator("button.chip").first().click();
    await expect(page.getByText(/thanks/i)).toBeVisible();
  }

  // --- History shows the meal (FR-11, FR-27) ---
  await page.getByRole("button", { name: "Done" }).click();
  await page.getByRole("button", { name: /meal history/i }).click();
  await expect(page.getByRole("heading", { name: /meal history/i })).toBeVisible();
  await expect(page.getByText(/grilled chicken/)).toBeVisible();
  await expect(page.getByText(/quinoa/)).toBeVisible();
});

test("ST-01b: the logged meal survives a reload and the dashboard totals it", async ({
  page,
  browserName,
}) => {
  const user = account(`${browserName}-b`);

  await page.goto("/");
  await page.getByRole("button", { name: /new here\? create an account/i }).click();
  await page.getByLabel("Email").fill(user.email);
  await page.getByLabel("Password").fill(user.password);
  await page.getByRole("button", { name: "Sign up", exact: true }).click();
  await page.getByRole("button", { name: "Continue" }).click();

  await page.getByRole("button", { name: /log a meal from a photo/i }).click();
  await page.setInputFiles('input[type="file"]:not([capture])', MEAL_PHOTO);
  await expect(page.getByRole("heading", { name: /check your meal/i })).toBeVisible();
  await page.getByRole("button", { name: /confirm meal/i }).click();
  await expect(page.getByRole("heading", { name: /meal logged/i })).toBeVisible();

  // The session persists across a reload (FR-03: the token is stored, not in memory only).
  await page.reload();
  await expect(page.getByRole("heading", { name: "NutriSense AI" })).toBeVisible();

  // FR-28: the dashboard totals what was logged.
  await page.getByRole("button", { name: /nutrition dashboard/i }).click();
  await expect(page.getByRole("heading", { name: /nutrition/i })).toBeVisible();
  await expect(page.getByText(/1 meal/)).toBeVisible();
});
