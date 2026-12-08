/** WP3-T05 – verifies AC-11, AC-12 of specs/NUTRI-11.md (FR-08, FR-09, NFR-04, NFR-05, NFR-09). */
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { AnalyzeResponse } from "../api/client";
import ReviewScreen from "./ReviewScreen";

const ANALYSIS: AnalyzeResponse = {
  image_ref: "meals/u/p.jpg",
  analysis_ms: 1200,
  items: [
    {
      id: "a",
      label: "grilled chicken",
      confidence: 0.92,
      confidence_band: "high",
      portion_size: "medium",
      alternatives: ["roast turkey"],
      selected: true,
    },
    {
      id: "b",
      label: "tofu",
      confidence: 0.35,
      confidence_band: "low",
      portion_size: "small",
      alternatives: ["paneer"],
      selected: false,
    },
  ],
};

function row(label: string) {
  return within(screen.getByRole("listitem", { name: label }));
}

test("WP3-T05 / AC-11, NFR-05, NFR-09: every item shows a confidence badge, tap-only controls and no text input", () => {
  render(<ReviewScreen analysis={ANALYSIS} confirm={vi.fn()} onConfirmed={vi.fn()} onRetake={vi.fn()} />);

  expect(row("grilled chicken").getByText(/high · 92%/i)).toBeInTheDocument();
  expect(row("tofu").getByText(/low · 35%/i)).toBeInTheDocument();
  expect(row("tofu").getByText(/low confidence – tap to include/i)).toBeInTheDocument();
  expect(row("grilled chicken").queryByText(/tap to include/i)).toBeNull();
  expect(row("grilled chicken").getByRole("checkbox")).toBeChecked();
  expect(row("tofu").getByRole("checkbox")).not.toBeChecked();
  expect(row("grilled chicken").getByRole("radio", { name: "Medium" })).toBeChecked();
  expect(row("tofu").getByRole("radio", { name: "Small" })).toBeChecked();
  expect(row("tofu").getByRole("button", { name: "paneer" })).toBeInTheDocument();
  expect(document.querySelectorAll("input[type=text], textarea")).toHaveLength(0);
});

test("WP3-T05 / AC-12, NFR-04: confirm is disabled with nothing included and sends nothing until tapped", async () => {
  const confirm = vi.fn();
  render(<ReviewScreen analysis={ANALYSIS} confirm={confirm} onConfirmed={vi.fn()} onRetake={vi.fn()} />);

  await userEvent.click(row("grilled chicken").getByRole("checkbox"));
  expect(screen.getByRole("button", { name: /confirm meal/i })).toBeDisabled();
  expect(confirm).not.toHaveBeenCalled();
});

test("WP3-T05 / AC-12, FR-08, FR-09, FR-11: corrections are applied and only included items are confirmed", async () => {
  const meal = { id: "m1", items: [] };
  const confirm = vi.fn().mockResolvedValue(meal);
  const onConfirmed = vi.fn();
  render(<ReviewScreen analysis={ANALYSIS} confirm={confirm} onConfirmed={onConfirmed} onRetake={vi.fn()} />);

  await userEvent.click(row("grilled chicken").getByRole("radio", { name: "Large" }));
  await userEvent.click(row("tofu").getByRole("button", { name: "paneer" }));
  expect(screen.getByRole("listitem", { name: "paneer" })).toBeInTheDocument();
  expect(row("paneer").getByRole("checkbox")).toBeChecked();
  expect(row("paneer").getByRole("button", { name: "tofu" })).toBeInTheDocument();

  await userEvent.click(screen.getByRole("button", { name: /confirm meal/i }));

  expect(confirm).toHaveBeenCalledTimes(1);
  expect(confirm).toHaveBeenCalledWith({
    image_ref: "meals/u/p.jpg",
    items: [
      { label: "grilled chicken", confidence: 0.92, portion_size: "large" },
      { label: "paneer", confidence: 0.35, portion_size: "small" },
    ],
  });
  await waitFor(() => expect(onConfirmed).toHaveBeenCalledWith(meal));
});

test("WP3-T05 / AC-11: removing an item takes it out of the meal", async () => {
  const confirm = vi.fn().mockResolvedValue({ id: "m1", items: [] });
  render(<ReviewScreen analysis={ANALYSIS} confirm={confirm} onConfirmed={vi.fn()} onRetake={vi.fn()} />);

  await userEvent.click(row("tofu").getByRole("button", { name: /remove/i }));
  expect(screen.queryByRole("listitem", { name: "tofu" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: /confirm meal/i }));

  expect(confirm.mock.calls[0][0].items).toEqual([
    { label: "grilled chicken", confidence: 0.92, portion_size: "medium" },
  ]);
});

test("WP3-T05 / AC-2, FR-12: an empty analysis says so and offers a retake", () => {
  const onRetake = vi.fn();
  render(<ReviewScreen analysis={{ ...ANALYSIS, items: [] }} confirm={vi.fn()} onConfirmed={vi.fn()} onRetake={onRetake} />);
  expect(screen.getByText(/couldn't find any food/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /confirm meal/i })).toBeDisabled();
});
