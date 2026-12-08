/** WP2-T04 – verifies AC-6 of NUTRI-10 (FR-01): login/signup form submits and shows API errors. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { ApiError } from "../api/client";
import LoginScreen from "./LoginScreen";

test("WP2-T04 / AC-6, FR-01: submits email and password to onLogin", async () => {
  const onLogin = vi.fn().mockResolvedValue(undefined);
  render(<LoginScreen onLogin={onLogin} onSignup={vi.fn()} />);

  await userEvent.type(screen.getByLabelText(/email/i), "ana@example.com");
  await userEvent.type(screen.getByLabelText(/password/i), "correct horse");
  await userEvent.click(screen.getByRole("button", { name: /log in/i }));

  expect(onLogin).toHaveBeenCalledWith({ email: "ana@example.com", password: "correct horse" });
});

test("WP2-T04 / AC-6, FR-01: invalid login shows the API's error message inline", async () => {
  const onLogin = vi.fn().mockRejectedValue(new ApiError(401, "Invalid email or password"));
  render(<LoginScreen onLogin={onLogin} onSignup={vi.fn()} />);

  await userEvent.type(screen.getByLabelText(/email/i), "ana@example.com");
  await userEvent.type(screen.getByLabelText(/password/i), "wrong");
  await userEvent.click(screen.getByRole("button", { name: /log in/i }));

  await waitFor(() =>
    expect(screen.getByRole("alert")).toHaveTextContent("Invalid email or password"),
  );
});

test("WP2-T04 / AC-1, FR-01: switching to sign up submits to onSignup with the name", async () => {
  const onSignup = vi.fn().mockResolvedValue(undefined);
  render(<LoginScreen onLogin={vi.fn()} onSignup={onSignup} />);

  await userEvent.click(screen.getByRole("button", { name: /create an account/i }));
  await userEvent.type(screen.getByLabelText(/name/i), "Ana");
  await userEvent.type(screen.getByLabelText(/email/i), "ana@example.com");
  await userEvent.type(screen.getByLabelText(/password/i), "correct horse");
  await userEvent.click(screen.getByRole("button", { name: /sign up/i }));

  expect(onSignup).toHaveBeenCalledWith({
    email: "ana@example.com",
    password: "correct horse",
    name: "Ana",
  });
});
