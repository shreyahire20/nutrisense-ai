/** WP2-T05 – verifies AC-5, AC-8 of NUTRI-10 (FR-02, NFR-09): tap-only survey, no text input. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import OnboardingScreen from "./OnboardingScreen";

const OPTIONS = {
  restrictions: [
    { value: "vegan", label: "Vegan" },
    { value: "nut_allergy", label: "Nut allergy" },
  ],
  goals: [
    { value: "lose_weight", label: "Lose weight" },
    { value: "more_protein", label: "More protein" },
  ],
};

test("WP2-T05 / AC-8, NFR-09: renders one tappable chip per option and no text inputs", async () => {
  render(<OnboardingScreen loadOptions={() => Promise.resolve(OPTIONS)} onSubmit={vi.fn()} />);

  await waitFor(() => expect(screen.getByRole("button", { name: "Vegan" })).toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Nut allergy" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Lose weight" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "More protein" })).toBeInTheDocument();
  expect(document.querySelectorAll("input, textarea")).toHaveLength(0);
});

test("WP2-T05 / AC-5, FR-02: submits the tapped values; tapping again deselects", async () => {
  const onSubmit = vi.fn().mockResolvedValue(undefined);
  render(<OnboardingScreen loadOptions={() => Promise.resolve(OPTIONS)} onSubmit={onSubmit} />);
  await waitFor(() => screen.getByRole("button", { name: "Vegan" }));

  await userEvent.click(screen.getByRole("button", { name: "Vegan" }));
  await userEvent.click(screen.getByRole("button", { name: "Nut allergy" }));
  await userEvent.click(screen.getByRole("button", { name: "Nut allergy" }));
  await userEvent.click(screen.getByRole("button", { name: "Lose weight" }));
  expect(screen.getByRole("button", { name: "Vegan" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("button", { name: "Nut allergy" })).toHaveAttribute(
    "aria-pressed",
    "false",
  );

  await userEvent.click(screen.getByRole("button", { name: /continue/i }));

  expect(onSubmit).toHaveBeenCalledWith({ restrictions: ["vegan"], goals: ["lose_weight"] });
});

test("WP2-T05 / AC-8: an empty selection is a valid submission (no restrictions)", async () => {
  const onSubmit = vi.fn().mockResolvedValue(undefined);
  render(<OnboardingScreen loadOptions={() => Promise.resolve(OPTIONS)} onSubmit={onSubmit} />);
  await waitFor(() => screen.getByRole("button", { name: "Vegan" }));

  await userEvent.click(screen.getByRole("button", { name: /continue/i }));

  expect(onSubmit).toHaveBeenCalledWith({ restrictions: [], goals: [] });
});
