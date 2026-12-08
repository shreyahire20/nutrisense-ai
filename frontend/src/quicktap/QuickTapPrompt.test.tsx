/** WP6-T08 – verifies AC-10 of specs/NUTRI-14.md (FR-25, FR-26, NFR-09): one tap-only question
 * after a meal is logged, asked once, linked to that meal. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { QuickTapQuestion } from "../api/client";
import QuickTapPrompt from "./QuickTapPrompt";

const QUESTION: QuickTapQuestion = {
  id: "hunger_after_meal",
  trigger: "meal_logged",
  prompt: "How full do you feel now?",
  options: [
    { value: "still_hungry", label: "Still hungry" },
    { value: "just_right", label: "Just right" },
    { value: "too_full", label: "Too full" },
  ],
};

function renderPrompt(overrides: Partial<Parameters<typeof QuickTapPrompt>[0]> = {}) {
  const props = {
    mealId: "meal-1",
    load: vi.fn().mockResolvedValue({ question: QUESTION }),
    submit: vi.fn().mockResolvedValue({}),
    ...overrides,
  };
  render(<QuickTapPrompt {...props} />);
  return props;
}

test("WP6-T08 / AC-10, NFR-09: the question renders as buttons with no text input", async () => {
  renderPrompt();

  expect(await screen.findByText(QUESTION.prompt)).toBeInTheDocument();
  for (const option of QUESTION.options) {
    expect(screen.getByRole("button", { name: option.label })).toBeInTheDocument();
  }
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
});

test("WP6-T08 / AC-10, FR-26: tapping an option stores it against the meal", async () => {
  const { submit } = renderPrompt();

  await userEvent.click(await screen.findByRole("button", { name: "Just right" }));

  await waitFor(() =>
    expect(submit).toHaveBeenCalledWith({
      question_id: "hunger_after_meal",
      option_value: "just_right",
      linked_entity_type: "meal_log",
      linked_entity_id: "meal-1",
    }),
  );
});

test("WP6-T08 / AC-10, FR-25: the prompt disappears once answered and is not asked again", async () => {
  const { submit } = renderPrompt();

  await userEvent.click(await screen.findByRole("button", { name: "Too full" }));

  await waitFor(() => expect(screen.queryByText(QUESTION.prompt)).not.toBeInTheDocument());
  expect(screen.getByText(/thanks/i)).toBeInTheDocument();
  expect(submit).toHaveBeenCalledTimes(1);
});

test("WP6-T08 / FR-25: nothing is shown when this meal has no question left", async () => {
  renderPrompt({ load: vi.fn().mockResolvedValue({ question: null }) });

  await waitFor(() => expect(screen.queryByRole("button")).not.toBeInTheDocument());
});

test("WP6-T08 / NFR-10: a failed save keeps the options tappable and says what happened", async () => {
  renderPrompt({ submit: vi.fn().mockRejectedValue(new Error("offline")) });

  await userEvent.click(await screen.findByRole("button", { name: "Just right" }));

  expect(await screen.findByRole("alert")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Just right" })).toBeInTheDocument();
});
