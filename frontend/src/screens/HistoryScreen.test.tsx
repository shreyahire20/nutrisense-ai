/** WP6-T06 – verifies AC-10 of specs/NUTRI-14.md (FR-27): meal history filtered by date. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { MealHistoryOut } from "../api/client";
import HistoryScreen from "./HistoryScreen";

const day = (date: string, labels: string[]): MealHistoryOut => ({
  date,
  meals: labels.map((label, index) => ({
    id: `m${index}`,
    source: "photo",
    status: "confirmed",
    image_ref: null,
    logged_at: `${date}T12:0${index}:00Z`,
    confirmed_at: `${date}T12:0${index}:00Z`,
    total_nutrition: {
      calories: 320,
      protein_g: 12.5,
      carbs_g: 48,
      fat_g: 7.5,
    },
    items: [
      {
        id: `i${index}`,
        label,
        confidence: 0.9,
        portion: { size: "medium", multiplier: 1, serving_g: 100, grams: 100 },
        nutrition: null,
        food_db_ref: "fdc:1",
        // NUTRI-12: a meal read back derives this from whether a record was stored
        nutrition_status: "found" as const,
      },
    ],
    lookup_ms: 0,
    message: null,
  })),
});

test("WP6-T06 / AC-10, FR-27: the chosen date's meals are listed with their items", async () => {
  render(
    <HistoryScreen
      load={vi.fn().mockResolvedValue(day("2026-09-22", ["oats", "salad"]))}
      onBack={vi.fn()}
    />,
  );

  expect(await screen.findByText(/oats/)).toBeInTheDocument();
  expect(screen.getByText(/salad/)).toBeInTheDocument();
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
});

test("WP6-T06 / AC-10, FR-27: changing the date reloads history for that date", async () => {
  const load = vi
    .fn()
    .mockResolvedValueOnce(day("2026-09-22", ["oats"]))
    .mockResolvedValueOnce(day("2026-09-21", ["soup"]));
  render(<HistoryScreen load={load} onBack={vi.fn()} />);
  await screen.findByText(/oats/);

  const input = screen.getByLabelText(/show meals from/i);
  await userEvent.clear(input);
  await userEvent.type(input, "2026-09-21");

  await waitFor(() => expect(load).toHaveBeenLastCalledWith("2026-09-21"));
  expect(await screen.findByText(/soup/)).toBeInTheDocument();
});

test("WP6-T06 / NFR-10: a day with no meals says so instead of showing an empty page", async () => {
  render(
    <HistoryScreen load={vi.fn().mockResolvedValue(day("2026-09-22", []))} onBack={vi.fn()} />,
  );

  expect(await screen.findByText(/no meals logged/i)).toBeInTheDocument();
});
