/** WP5-T06 – verifies AC-13, AC-14 of specs/NUTRI-13.md (FR-21, FR-22, FR-23, NFR-04, NFR-05). */
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { DietPlanOut, ExtractResponse } from "../api/client";
import PlanReviewScreen from "./PlanReviewScreen";

const EXTRACTION: ExtractResponse = {
  file_ref: "plans/u/p.pdf",
  source: "text",
  extraction_ms: 800,
  meal_slots: [
    {
      id: "s1",
      name: "Breakfast",
      time_hint: "7:30",
      confidence: 0.95,
      confidence_band: "high",
      items: [
        { id: "i1", text: "oats 60 g", confidence: 0.9, confidence_band: "high" },
        { id: "i2", text: "1 banana", confidence: 0.5, confidence_band: "low" },
      ],
    },
  ],
  targets: [{ id: "t1", name: "calories", value: 1800, unit: "kcal", confidence: 0.9, confidence_band: "high" }],
  restrictions: [{ id: "r1", text: "no peanuts", kind: "allergy", confidence: 0.55, confidence_band: "low" }],
  warnings: [],
};

const PLAN: DietPlanOut = {
  id: "p1",
  source_file: "plans/u/p.pdf",
  confirmed: true,
  confirmed_at: "2026-09-22T08:00:00Z",
  restrictions: [],
  daily_targets: null,
  checklist_template: { slots: [] },
};

function renderScreen(overrides: Partial<ExtractResponse> = {}, confirm = vi.fn()) {
  const onConfirmed = vi.fn();
  render(
    <PlanReviewScreen
      extraction={{ ...EXTRACTION, ...overrides }}
      previewUrl="blob:plan"
      confirm={confirm}
      onConfirmed={onConfirmed}
      onBack={vi.fn()}
    />,
  );
  return { confirm, onConfirmed };
}

function section(name: RegExp) {
  return within(screen.getByRole("region", { name }));
}

test("WP5-T06 / AC-13, FR-21: the PDF preview and the three editable sections render side by side", () => {
  renderScreen();
  expect(screen.getByTitle("Your diet plan")).toHaveAttribute("src", "blob:plan");
  expect(section(/meal slots/i).getByDisplayValue("Breakfast")).toBeInTheDocument();
  expect(section(/meal slots/i).getByDisplayValue("7:30")).toBeInTheDocument();
  expect(section(/meal slots/i).getByDisplayValue("oats 60 g")).toBeInTheDocument();
  expect(section(/daily targets/i).getByDisplayValue("calories")).toBeInTheDocument();
  expect(section(/daily targets/i).getByDisplayValue("1800")).toBeInTheDocument();
  expect(section(/restrictions/i).getByDisplayValue("no peanuts")).toBeInTheDocument();
  expect(section(/restrictions/i).getByLabelText("Kind")).toHaveValue("allergy");
});

test("WP5-T06 / AC-13, NFR-05: every extracted entry shows its confidence band and percentage", () => {
  renderScreen();
  expect(section(/meal slots/i).getByText(/high · 95%/i)).toBeInTheDocument();
  expect(section(/meal slots/i).getByText(/low · 50%/i)).toBeInTheDocument();
  expect(section(/daily targets/i).getByText(/high · 90%/i)).toBeInTheDocument();
  expect(section(/restrictions/i).getByText(/low · 55%/i)).toBeInTheDocument();
  expect(screen.queryByText(/scanned document/i)).toBeNull();
});

test("WP5-T06 / AC-13, FR-20: a scanned extraction shows the warning banner", () => {
  renderScreen({ source: "scanned", warnings: ["Read from a scanned document – please check every rule carefully."] });
  expect(screen.getByRole("alert")).toHaveTextContent(/scanned document/i);
});

test("WP5-T06 / AC-13: rows the user adds say 'Added by you' and can be removed", async () => {
  renderScreen();
  await userEvent.click(section(/restrictions/i).getByRole("button", { name: /add restriction/i }));
  expect(section(/restrictions/i).getByText(/added by you/i)).toBeInTheDocument();
  await userEvent.click(section(/restrictions/i).getAllByRole("button", { name: /^remove restriction/i })[1]);
  expect(section(/restrictions/i).queryByText(/added by you/i)).toBeNull();
});

test("WP5-T06 / AC-14: Confirm is disabled while a slot has a blank name or there are no slots", async () => {
  renderScreen();
  const confirmButton = screen.getByRole("button", { name: /confirm plan/i });
  expect(confirmButton).toBeEnabled();
  await userEvent.clear(section(/meal slots/i).getByDisplayValue("Breakfast"));
  expect(confirmButton).toBeDisabled();
  await userEvent.click(section(/meal slots/i).getByRole("button", { name: /remove slot/i }));
  expect(confirmButton).toBeDisabled();
});

test("WP5-T06 / AC-14, FR-22, NFR-04: nothing is sent until Confirm; then the edited values go out", async () => {
  const confirm = vi.fn().mockResolvedValue(PLAN);
  const { onConfirmed } = renderScreen({}, confirm);
  const slots = section(/meal slots/i);

  const name = slots.getByDisplayValue("Breakfast");
  await userEvent.clear(name);
  await userEvent.type(name, "Morning meal");
  await userEvent.click(slots.getAllByRole("button", { name: /^remove item/i })[1]); // drop banana
  await userEvent.click(slots.getByRole("button", { name: /add item/i }));
  await userEvent.type(slots.getByLabelText(/new item/i), "green tea");
  const value = section(/daily targets/i).getByDisplayValue("1800");
  await userEvent.clear(value);
  await userEvent.type(value, "1900");
  await userEvent.selectOptions(section(/restrictions/i).getByLabelText("Kind"), "avoid");
  expect(confirm).not.toHaveBeenCalled();

  await userEvent.click(screen.getByRole("button", { name: /confirm plan/i }));

  await waitFor(() => expect(onConfirmed).toHaveBeenCalledWith(PLAN));
  expect(confirm).toHaveBeenCalledTimes(1);
  expect(confirm).toHaveBeenCalledWith({
    file_ref: "plans/u/p.pdf",
    meal_slots: [{ name: "Morning meal", time_hint: "7:30", items: ["oats 60 g", "green tea"] }],
    targets: [{ name: "calories", value: 1900, unit: "kcal" }],
    restrictions: [{ text: "no peanuts", kind: "avoid" }],
  });
});

test("WP5-T06 / NFR-10: a failed confirm shows the error and keeps the edits", async () => {
  const confirm = vi.fn().mockRejectedValue(new Error("Diet plan file not found."));
  renderScreen({}, confirm);
  await userEvent.click(screen.getByRole("button", { name: /confirm plan/i }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/file not found/i);
  expect(section(/meal slots/i).getByDisplayValue("Breakfast")).toBeInTheDocument();
});
