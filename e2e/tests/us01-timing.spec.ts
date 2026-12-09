/**
 * US-01 (CONTEXT.md §9) – verifies AC-8 of specs/NUTRI-16.md (NFR-08): a single-item meal goes
 * from "log a meal" to a confirmed entry in ≤ 15 seconds, with no unnecessary screens.
 *
 * What this measures, and what it does not. The model is stubbed, so the number here is the
 * *interface* cost: how many taps the journey takes and how long the app itself needs. The
 * model's share of the 15 s is measured separately by AI-01's latency figures, and the two are
 * added in the write-up rather than blurred together — which matters, because the evaluation
 * runs recorded a model round trip well above the whole budget on its own.
 *
 * Five runs, median reported, as CONTEXT.md §9 US-01 asks for ("≥ 5 runs").
 */
import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const MEAL_PHOTO = path.join(__dirname, "..", "fixtures", "meal.jpg");
const RUNS = 5;
const BUDGET_S = 15;
const OUT = path.join(__dirname, "..", "..", "evaluation", "results");

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

test("US-01: photo → confirmed single-item meal within 15 s, counted in taps", async ({
  page,
  browserName,
}) => {
  test.setTimeout(180_000);

  await page.goto("/");
  await page.getByRole("button", { name: /new here\? create an account/i }).click();
  await page.getByLabel("Email").fill(`us01-${browserName}-${Date.now()}@example.com`);
  await page.getByLabel("Password").fill("correct horse battery");
  await page.getByRole("button", { name: "Sign up", exact: true }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: "NutriSense AI" })).toBeVisible();

  const timings: number[] = [];
  // Taps counted for one run: "Log a meal from a photo", choose photo, remove the second
  // item so the meal is single-item, "Confirm meal". The file picker counts as one tap.
  let taps = 0;

  for (let run = 0; run < RUNS; run += 1) {
    const started = Date.now();
    let runTaps = 0;

    await page.getByRole("button", { name: /log a meal from a photo/i }).click();
    runTaps += 1;
    await page.setInputFiles('input[type="file"]:not([capture])', MEAL_PHOTO);
    runTaps += 1;
    await expect(page.getByRole("heading", { name: /check your meal/i })).toBeVisible();

    // A single-item meal: drop the second detection.
    const removes = page.getByRole("button", { name: /^remove$/i });
    if (await removes.count()) {
      await removes.last().click();
      runTaps += 1;
    }

    await page.getByRole("button", { name: /confirm meal/i }).click();
    runTaps += 1;
    await expect(page.getByRole("heading", { name: /meal logged/i })).toBeVisible();

    timings.push((Date.now() - started) / 1000);
    taps = runTaps;

    await page.getByRole("button", { name: "Done" }).click();
    await expect(page.getByRole("heading", { name: "NutriSense AI" })).toBeVisible();
  }

  const result = {
    test: "US-01",
    requirement: "NFR-08",
    browser: browserName,
    runs: RUNS,
    taps_per_run: taps,
    timings_s: timings.map((t) => Number(t.toFixed(2))),
    median_s: Number(median(timings).toFixed(2)),
    worst_s: Number(Math.max(...timings).toFixed(2)),
    budget_s: BUDGET_S,
    note:
      "Interface time only; the Gemini round trip is stubbed here and measured by AI-01. " +
      "Add the two to compare against NFR-08's 15 s end to end.",
    recorded_at: new Date().toISOString(),
  };
  fs.mkdirSync(OUT, { recursive: true });
  fs.writeFileSync(
    path.join(OUT, `us01-${browserName}.json`),
    `${JSON.stringify(result, null, 2)}\n`,
  );

  // NFR-08 allows 15 s for the whole journey; the interface alone must leave room for the model.
  expect(result.median_s).toBeLessThan(BUDGET_S);
  // "No unnecessary screens": four taps for a single-item meal.
  expect(taps).toBeLessThanOrEqual(4);
});
