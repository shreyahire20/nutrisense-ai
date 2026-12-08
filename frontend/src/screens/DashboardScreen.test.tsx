/** WP6-T07 – verifies AC-10 of specs/NUTRI-14.md (FR-28): daily and weekly totals. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { SummaryOut } from "../api/client";
import DashboardScreen from "./DashboardScreen";

const DAY: SummaryOut = {
  period: "day",
  start: "2026-09-22",
  end: "2026-09-22",
  totals: { calories: 930, protein_g: 53.5, carbs_g: 103.5, fat_g: 29.5 },
  meal_count: 2,
  days: [
    {
      date: "2026-09-22",
      totals: { calories: 930, protein_g: 53.5, carbs_g: 103.5, fat_g: 29.5 },
      meal_count: 2,
    },
  ],
};

const WEEK: SummaryOut = {
  period: "week",
  start: "2026-09-21",
  end: "2026-09-27",
  totals: { calories: 1250, protein_g: 66, carbs_g: 151.5, fat_g: 37 },
  meal_count: 3,
  days: Array.from({ length: 7 }, (_, index) => ({
    date: `2026-09-${21 + index}`,
    totals: {
      calories: index === 0 ? 1250 : 0,
      protein_g: 0,
      carbs_g: 0,
      fat_g: 0,
    },
    meal_count: index === 0 ? 3 : 0,
  })),
};

test("WP6-T07 / AC-10, FR-28: the day's totals and meal count are shown", async () => {
  render(<DashboardScreen load={vi.fn().mockResolvedValue(DAY)} onBack={vi.fn()} />);

  expect(await screen.findByText(/930/)).toBeInTheDocument();
  expect(screen.getByText(/53.5/)).toBeInTheDocument();
  expect(screen.getByText(/2 meals/i)).toBeInTheDocument();
});

test("WP6-T07 / AC-10, FR-28: switching to the week loads the week and its daily breakdown", async () => {
  const load = vi.fn().mockResolvedValueOnce(DAY).mockResolvedValueOnce(WEEK);
  render(<DashboardScreen load={load} onBack={vi.fn()} />);
  await screen.findByText(/930/);

  await userEvent.click(screen.getByRole("button", { name: /week/i }));

  await waitFor(() => expect(load).toHaveBeenLastCalledWith("week", expect.any(String)));
  expect((await screen.findAllByText(/1250/)).length).toBeGreaterThan(0);
  expect(screen.getAllByRole("listitem")).toHaveLength(7);
});

test("WP6-T07 / NFR-10: an empty period shows zero rather than a blank panel", async () => {
  const empty: SummaryOut = {
    ...DAY,
    totals: { calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 },
    meal_count: 0,
    days: [
      {
        date: "2026-09-22",
        totals: { calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 },
        meal_count: 0,
      },
    ],
  };
  render(<DashboardScreen load={vi.fn().mockResolvedValue(empty)} onBack={vi.fn()} />);

  expect(await screen.findByText(/no meals logged/i)).toBeInTheDocument();
});
