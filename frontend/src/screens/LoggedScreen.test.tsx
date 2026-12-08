/** WP4-T07 – verifies AC-10 of specs/NUTRI-12.md (FR-10, FR-11, NFR-10): the logged screen
 * shows database-backed macros per item, says plainly when a value is missing and credits
 * the food database. */
import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import type { FoodItemOut, MealLogOut } from "../api/client";
import LoggedScreen from "./LoggedScreen";

const chicken: FoodItemOut = {
  id: "i1",
  label: "grilled chicken",
  confidence: 0.92,
  portion: { size: "large", multiplier: 1.5, serving_g: 118, grams: 177 },
  nutrition: { calories: 279.6, protein_g: 56.2, carbs_g: 0, fat_g: 5.8 },
  food_db_ref: "fdc:2646170",
  nutrition_status: "found",
};
const rice: FoodItemOut = {
  id: "i2",
  label: "white rice",
  confidence: 0.6,
  portion: { size: "medium", multiplier: 1, serving_g: null, grams: null },
  nutrition: null,
  food_db_ref: null,
  nutrition_status: "not_found",
};

function meal(items: FoodItemOut[], message: string | null = null): MealLogOut {
  return {
    id: "m1",
    source: "photo",
    status: "confirmed",
    image_ref: "meals/u/p.jpg",
    logged_at: "2026-09-22T12:30:00Z",
    confirmed_at: "2026-09-22T12:30:00Z",
    total_nutrition: items[0].nutrition,
    items,
    lookup_ms: 12,
    message,
  };
}

test("WP4-T07 / AC-10, FR-10: items with a record show their four macros and the database is credited", () => {
  render(<LoggedScreen meal={meal([chicken])} onLogAnother={vi.fn()} onDone={vi.fn()} />);

  // once on the item row, once as the meal total
  expect(screen.getAllByText(/280 kcal · 56.2 g protein · 0 g carbs · 5.8 g fat/)).toHaveLength(2);
  expect(screen.getByText(/values from usda fooddata central/i)).toBeInTheDocument();
  expect(screen.queryByText(/once the food database is connected/i)).not.toBeInTheDocument();
});

test("WP4-T07 / AC-10, NFR-10: an item without a record says so; the outage message is shown", () => {
  const note = "We couldn't look up nutrition for 1 item. The meal is saved without those values.";
  render(<LoggedScreen meal={meal([chicken, rice], note)} onLogAnother={vi.fn()} onDone={vi.fn()} />);

  expect(screen.getByText("No nutrition data found for white rice")).toBeInTheDocument();
  expect(screen.getByText(note)).toBeInTheDocument();
});

test("WP4-T07 / AC-10: no attribution when nothing came from the database", () => {
  render(<LoggedScreen meal={meal([rice])} onLogAnother={vi.fn()} onDone={vi.fn()} />);

  expect(screen.queryByText(/usda/i)).not.toBeInTheDocument();
  expect(screen.queryByText(/once the food database is connected/i)).not.toBeInTheDocument();
});
