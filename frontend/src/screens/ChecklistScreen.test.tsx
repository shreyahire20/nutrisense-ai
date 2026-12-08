/** WP6-T05 – verifies AC-10 of specs/NUTRI-14.md (FR-24, NFR-09): today's slots are tappable
 * and the tick is what the API stored, never a local guess. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { ApiError, type ChecklistOut } from "../api/client";
import ChecklistScreen from "./ChecklistScreen";

// Pinned, not today's date: the component falls back to today, so a test that left it
// implicit passed only on the day it was written.
const DAY = "2026-09-22";

const CHECKLIST: ChecklistOut = {
  id: "c1",
  plan_id: "p1",
  date: DAY,
  slots: [
    {
      id: "s1",
      name: "Breakfast",
      time_hint: "7:30",
      items: ["oats 60 g", "skimmed milk"],
      done: false,
      done_at: null,
      done_by: null,
    },
    {
      id: "s2",
      name: "Lunch",
      time_hint: null,
      items: [],
      done: true,
      done_at: "x",
      done_by: "u",
    },
  ],
};

const ticked: ChecklistOut = {
  ...CHECKLIST,
  slots: [{ ...CHECKLIST.slots[0], done: true }, CHECKLIST.slots[1]],
};

test("WP6-T05 / AC-10, FR-24: every slot is rendered with its items and done state", async () => {
  render(
    <ChecklistScreen
      load={vi.fn().mockResolvedValue(CHECKLIST)}
      setSlot={vi.fn()}
      date={DAY}
      onBack={vi.fn()}
    />,
  );

  expect(await screen.findByText(/Breakfast/)).toBeInTheDocument();
  expect(screen.getByText(/oats 60 g/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /breakfast/i })).toHaveAttribute(
    "aria-pressed",
    "false",
  );
  expect(screen.getByRole("button", { name: /lunch/i })).toHaveAttribute("aria-pressed", "true");
});

test("WP6-T05 / AC-10, FR-24: tapping a slot sends the tick and shows what came back", async () => {
  const setSlot = vi.fn().mockResolvedValue(ticked);
  render(
    <ChecklistScreen
      load={vi.fn().mockResolvedValue(CHECKLIST)}
      setSlot={setSlot}
      date={DAY}
      onBack={vi.fn()}
    />,
  );

  await userEvent.click(await screen.findByRole("button", { name: /breakfast/i }));

  await waitFor(() => expect(setSlot).toHaveBeenCalledWith(DAY, "s1", true));
  await waitFor(() =>
    expect(screen.getByRole("button", { name: /breakfast/i })).toHaveAttribute(
      "aria-pressed",
      "true",
    ),
  );
});

test("WP6-T05 / AC-10, FR-24: tapping a done slot unticks it", async () => {
  const setSlot = vi.fn().mockResolvedValue(CHECKLIST);
  render(
    <ChecklistScreen
      load={vi.fn().mockResolvedValue(CHECKLIST)}
      setSlot={setSlot}
      date={DAY}
      onBack={vi.fn()}
    />,
  );

  await userEvent.click(await screen.findByRole("button", { name: /lunch/i }));

  await waitFor(() => expect(setSlot).toHaveBeenCalledWith(DAY, "s2", false));
});

test("WP6-T05 / AC-10, NFR-10: no active plan reads as a plain explanation, not an error", async () => {
  render(
    <ChecklistScreen
      load={vi.fn().mockRejectedValue(new ApiError(404, "No active diet plan yet."))}
      setSlot={vi.fn()}
      date={DAY}
      onBack={vi.fn()}
    />,
  );

  expect(await screen.findByText(/no active diet plan yet/i)).toBeInTheDocument();
});

test("WP6-T05 / NFR-10: a failed tick is reported and the slot stays as the server has it", async () => {
  const setSlot = vi.fn().mockRejectedValue(new ApiError(503, "Could not save that just now."));
  render(
    <ChecklistScreen
      load={vi.fn().mockResolvedValue(CHECKLIST)}
      setSlot={setSlot}
      date={DAY}
      onBack={vi.fn()}
    />,
  );

  await userEvent.click(await screen.findByRole("button", { name: /breakfast/i }));

  expect(await screen.findByRole("alert")).toHaveTextContent(/could not save that/i);
  expect(screen.getByRole("button", { name: /breakfast/i })).toHaveAttribute(
    "aria-pressed",
    "false",
  );
});
