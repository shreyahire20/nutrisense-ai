/**
 * WP1-T08 – verifies AC-9 of NUTRI-9 (the app renders).
 * WP2-T06 – verifies AC-6, AC-7 of NUTRI-10 (FR-01–FR-04): screen chosen from auth state.
 */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import App from "./App";
import * as client from "./api/client";

const USER: client.User = {
  id: "u1",
  email: "ana@example.com",
  name: "Ana",
  restrictions: [],
  goals: [],
  onboarding_completed: false,
};

beforeEach(() => {
  client.clearToken();
  // Anything a test does not mock must not reach a real API that happens to be running locally.
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("no network in tests")));
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test("WP1-T08 / AC-9 + WP2-T06 / AC-6: without a token the login screen renders", async () => {
  render(<App />);
  expect(await screen.findByRole("heading", { name: /NutriSense AI/i })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /log in/i })).toBeInTheDocument();
});

test("WP2-T06 / AC-6, FR-02: a token for a user who has not onboarded shows the survey", async () => {
  client.setToken("tok");
  vi.spyOn(client, "getMe").mockResolvedValue(USER);
  vi.spyOn(client, "getPreferenceOptions").mockResolvedValue({
    restrictions: [{ value: "vegan", label: "Vegan" }],
    goals: [{ value: "lose_weight", label: "Lose weight" }],
  });

  render(<App />);

  expect(await screen.findByRole("heading", { name: /tell us about you/i })).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "Vegan" })).toBeInTheDocument();
});

test("WP2-T06 / AC-6, FR-01: an onboarded user lands on home and can log out", async () => {
  client.setToken("tok");
  vi.spyOn(client, "getMe").mockResolvedValue({ ...USER, onboarding_completed: true });

  render(<App />);

  expect(await screen.findByText(/ana@example.com/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /log out/i }));

  expect(client.getToken()).toBeNull();
  expect(await screen.findByRole("button", { name: /log in/i })).toBeInTheDocument();
});

test("WP2-T06 / AC-7, FR-04: a rejected token returns the app to the login screen", async () => {
  client.setToken("stale");
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Invalid or expired token" }), { status: 401 }),
    ),
  );

  render(<App />);

  expect(await screen.findByRole("button", { name: /log in/i })).toBeInTheDocument();
  expect(client.getToken()).toBeNull();
  vi.unstubAllGlobals();
});

test("WP2-T06 / AC-6, FR-01: successful login with onboarding done goes to home", async () => {
  vi.spyOn(client, "login").mockResolvedValue({
    access_token: "tok",
    token_type: "bearer",
    user: { ...USER, onboarding_completed: true },
  });

  render(<App />);
  await screen.findByRole("button", { name: /log in/i });
  await userEvent.type(screen.getByLabelText(/email/i), "ana@example.com");
  await userEvent.type(screen.getByLabelText(/password/i), "correct horse");
  await userEvent.click(screen.getByRole("button", { name: /log in/i }));

  await waitFor(() => expect(screen.getByText(/ana@example.com/)).toBeInTheDocument());
});

test("WP3-T06 / AC-10, FR-05: home offers the photo flow; cancelling returns home", async () => {
  client.setToken("tok");
  vi.spyOn(client, "getMe").mockResolvedValue({ ...USER, onboarding_completed: true });

  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: /log a meal from a photo/i }));

  expect(screen.getByLabelText(/take or choose a photo/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /cancel/i }));
  expect(await screen.findByRole("button", { name: /log a meal from a photo/i })).toBeInTheDocument();
});

test("WP5-T05 / AC-12, FR-18: home offers the diet-plan flow and shows the active plan; cancelling returns home", async () => {
  client.setToken("tok");
  vi.spyOn(client, "getMe").mockResolvedValue({ ...USER, onboarding_completed: true });
  vi.spyOn(client, "getActiveDietPlan").mockResolvedValue({
    id: "p1",
    source_file: "plans/u/p.pdf",
    confirmed: true,
    confirmed_at: "2026-09-22T08:00:00Z",
    restrictions: [],
    daily_targets: null,
    checklist_template: { slots: [{ id: "a", name: "Breakfast", time_hint: null, items: [] }, { id: "b", name: "Lunch", time_hint: null, items: [] }] },
  });

  render(<App />);
  expect(await screen.findByText(/active plan: 2 daily slots/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /upload a diet plan/i }));

  expect(screen.getByLabelText(/choose your diet plan/i)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /cancel/i }));
  expect(await screen.findByRole("button", { name: /upload a diet plan/i })).toBeInTheDocument();
});

test("WP5-T05 / AC-9: home stays quiet when there is no active plan yet", async () => {
  client.setToken("tok");
  vi.spyOn(client, "getMe").mockResolvedValue({ ...USER, onboarding_completed: true });
  vi.spyOn(client, "getActiveDietPlan").mockRejectedValue(new client.ApiError(404, "No active diet plan yet."));

  render(<App />);
  expect(await screen.findByRole("button", { name: /upload a diet plan/i })).toBeInTheDocument();
  await waitFor(() => expect(client.getActiveDietPlan).toHaveBeenCalled());
  expect(screen.queryByText(/active plan/i)).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});
