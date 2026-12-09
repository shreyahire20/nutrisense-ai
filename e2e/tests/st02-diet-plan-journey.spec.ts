/**
 * ST-02 (CONTEXT.md §9) – verifies AC-9 of specs/NUTRI-15.md (FR-18–FR-24, NFR-15):
 * the complete diet-plan journey in a real browser. Upload a PDF, review it side by side,
 * edit a rule, confirm, tick today's slot, reload, and see the tick persist.
 *
 * Runs on Chromium, Firefox and WebKit (NFR-15).
 */
import { expect, test } from "@playwright/test";
import path from "node:path";

const PLAN_PDF = path.join(__dirname, "..", "fixtures", "plan.pdf");

async function signUp(page, email: string) {
  await page.goto("/");
  await page.getByRole("button", { name: /new here\? create an account/i }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("correct horse battery");
  await page.getByRole("button", { name: "Sign up", exact: true }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: "NutriSense AI" })).toBeVisible();
}

test("ST-02: upload a plan, edit a rule, confirm, tick a slot, and the tick persists", async ({
  page,
  browserName,
}) => {
  await signUp(page, `st02-${browserName}-${Date.now()}@example.com`);

  // --- Upload the plan (FR-18) ---
  await page.getByRole("button", { name: /upload a diet plan/i }).click();
  await expect(page.getByText(/choose the pdf your nutritionist gave you/i)).toBeVisible();
  await page.setInputFiles('input[type="file"]:not([capture])', PLAN_PDF);

  // --- Side-by-side review before anything is activated (FR-21, NFR-04) ---
  await expect(page.getByRole("heading", { name: /check your plan/i })).toBeVisible();
  await expect(page.getByRole("heading", { name: /meal slots/i })).toBeVisible();
  // The allergy is surfaced for review as an editable rule — the safety-critical case
  // (TR-02, AI-03). It is an input, so its value is what carries the text.
  // (`getByLabel` would also match the "Restrictions" section, so target the input itself.)
  await expect(page.locator('input[aria-label="Restriction"]').first()).toHaveValue(
    /no peanuts/i,
  );

  // --- Edit an extracted rule; the edit, not the extraction, is what gets saved (FR-22) ---
  const mealName = page.getByLabel("Meal name").first();
  await expect(mealName).toHaveValue(/breakfast/i);
  await mealName.fill("Morning meal");

  // --- Confirm, which activates the plan as the daily checklist (FR-23) ---
  await page.getByRole("button", { name: /confirm plan/i }).click();
  await expect(page.getByRole("heading", { name: /your plan is active/i })).toBeVisible();
  await page.getByRole("button", { name: "Done" }).click();

  // --- Today's checklist is built from the confirmed (edited) rules ---
  await page.getByRole("button", { name: /today's checklist/i }).click();
  await expect(page.getByRole("heading", { name: /today's checklist/i })).toBeVisible();
  const slot = page.getByRole("button", { name: /morning meal/i });
  await expect(slot).toBeVisible();
  await expect(slot).toHaveAttribute("aria-pressed", "false");

  // --- Tap to mark it done (FR-24) ---
  await slot.click();
  await expect(page.getByRole("button", { name: /morning meal/i })).toHaveAttribute(
    "aria-pressed",
    "true",
  );

  // --- The tick persists across a reload, i.e. it was stored, not held in the page ---
  await page.reload();
  await page.getByRole("button", { name: /today's checklist/i }).click();
  await expect(page.getByRole("button", { name: /morning meal/i })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
});

test("ST-02b: nothing is active until the plan is confirmed (NFR-04)", async ({
  page,
  browserName,
}) => {
  await signUp(page, `st02b-${browserName}-${Date.now()}@example.com`);

  // With no confirmed plan there is no checklist yet.
  await page.getByRole("button", { name: /today's checklist/i }).click();
  await expect(page.getByText(/no active diet plan yet/i)).toBeVisible();
  await page.getByRole("button", { name: "Back" }).click();

  // Upload and reach review, then leave without confirming.
  await page.getByRole("button", { name: /upload a diet plan/i }).click();
  await page.setInputFiles('input[type="file"]:not([capture])', PLAN_PDF);
  await expect(page.getByRole("heading", { name: /check your plan/i })).toBeVisible();
  // Back returns to the upload step; Cancel from there returns home.
  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: "Cancel" }).click();

  // Still nothing active: the extraction alone changed nothing (FR-21, NFR-04).
  await page.getByRole("button", { name: /today's checklist/i }).click();
  await expect(page.getByText(/no active diet plan yet/i)).toBeVisible();
});
