/**
 * WP1-T08 – verifies AC-9 of NUTRI-9 (health client).
 * WP2-T03 – verifies AC-7 of NUTRI-10 (FR-03, FR-04): bearer header attached, 401 clears the token.
 */
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import {
  ApiError,
  analyzeMealPhoto,
  clearToken,
  confirmDietPlan,
  confirmMeal,
  extractDietPlan,
  getActiveDietPlan,
  getHealth,
  getMe,
  getToken,
  login,
  onUnauthorized,
  setToken,
  signup,
  updatePreferences,
} from "./client";

const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

function okJson(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status });
}

beforeEach(() => clearToken());
afterEach(() => vi.unstubAllGlobals());

test("WP1-T08 / AC-9: getHealth() requests /health on the configured API base URL", async () => {
  const fetchMock = vi.fn().mockResolvedValue(okJson({ status: "ok" }));
  vi.stubGlobal("fetch", fetchMock);

  const result = await getHealth();

  expect(result).toEqual({ status: "ok" });
  expect(fetchMock.mock.calls[0][0]).toBe(`${BASE}/health`);
});

test("WP1-T08 / AC-9: getHealth() rejects when the API answers with an error status", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("boom", { status: 503 })));

  await expect(getHealth()).rejects.toThrow(/503/);
});

test("US-02 / NFR-10: an unreachable API gives a readable message, not the browser's own", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

  await expect(getHealth()).rejects.toThrow(
    "We couldn't reach the server. Check your connection and try again.",
  );
});
test("WP2-T03 / AC-7, FR-03: requests carry Authorization: Bearer <token> when a token is stored", async () => {
  setToken("abc.def.ghi");
  const fetchMock = vi.fn().mockResolvedValue(okJson({ id: "1" }));
  vi.stubGlobal("fetch", fetchMock);

  await getMe();

  const init = fetchMock.mock.calls[0][1] as RequestInit;
  expect(new Headers(init.headers).get("Authorization")).toBe("Bearer abc.def.ghi");
  expect(fetchMock.mock.calls[0][0]).toBe(`${BASE}/api/v1/auth/me`);
});

test("WP2-T03 / AC-7: no Authorization header is sent without a stored token", async () => {
  const fetchMock = vi.fn().mockResolvedValue(okJson({ status: "ok" }));
  vi.stubGlobal("fetch", fetchMock);

  await getHealth();

  const init = fetchMock.mock.calls[0][1] as RequestInit | undefined;
  expect(new Headers(init?.headers).has("Authorization")).toBe(false);
});

test("WP2-T03 / AC-7, FR-04: a 401 clears the stored token and notifies onUnauthorized", async () => {
  setToken("stale");
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(okJson({ detail: "Invalid or expired token" }, 401)),
  );
  const listener = vi.fn();
  const unsubscribe = onUnauthorized(listener);

  await expect(getMe()).rejects.toMatchObject({ status: 401, message: "Invalid or expired token" });

  expect(getToken()).toBeNull();
  expect(listener).toHaveBeenCalledTimes(1);
  unsubscribe();
});

test("WP2-T03 / AC-6, FR-01: API error detail becomes ApiError.message", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(okJson({ detail: "Invalid email or password" }, 401)),
  );

  const error = await login({ email: "a@b.co", password: "x" }).catch((e: unknown) => e);

  expect(error).toBeInstanceOf(ApiError);
  expect((error as ApiError).message).toBe("Invalid email or password");
  expect((error as ApiError).status).toBe(401);
});

test("WP2-T03 / AC-1: signup() posts JSON and stores the returned token", async () => {
  const fetchMock = vi.fn().mockResolvedValue(
    okJson({ access_token: "tok", token_type: "bearer", user: { id: "1" } }, 201),
  );
  vi.stubGlobal("fetch", fetchMock);

  const result = await signup({ email: "a@b.co", password: "longenough", name: null });

  expect(result.access_token).toBe("tok");
  expect(getToken()).toBe("tok");
  const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
  expect(url).toBe(`${BASE}/api/v1/auth/signup`);
  expect(init.method).toBe("POST");
  expect(JSON.parse(init.body as string)).toEqual({
    email: "a@b.co",
    password: "longenough",
    name: null,
  });
});

test("WP2-T03 / AC-5: updatePreferences() PUTs the tapped values", async () => {
  setToken("tok");
  const fetchMock = vi.fn().mockResolvedValue(okJson({ id: "1", onboarding_completed: true }));
  vi.stubGlobal("fetch", fetchMock);

  await updatePreferences({ restrictions: ["vegan"], goals: [] });

  const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
  expect(url).toBe(`${BASE}/api/v1/auth/preferences`);
  expect(init.method).toBe("PUT");
  expect(JSON.parse(init.body as string)).toEqual({ restrictions: ["vegan"], goals: [] });
});

// ---- NUTRI-11 / WP3-T07 – verifies AC-10 of specs/NUTRI-11.md (FR-05) ----

test("WP3-T07 / AC-10, FR-05: analyzeMealPhoto posts FormData with the bearer header and no JSON content type", async () => {
  setToken("tok");
  const fetchMock = vi
    .fn()
    .mockResolvedValue(okJson({ image_ref: "meals/u/p.jpg", analysis_ms: 12, items: [] }));
  vi.stubGlobal("fetch", fetchMock);
  const file = new File([new Uint8Array([0xff, 0xd8, 0xff])], "plate.jpg", { type: "image/jpeg" });

  const result = await analyzeMealPhoto(file);

  expect(result.image_ref).toBe("meals/u/p.jpg");
  expect(fetchMock.mock.calls[0][0]).toBe(`${BASE}/api/v1/meal_photo/analyze`);
  const init = fetchMock.mock.calls[0][1] as RequestInit;
  expect(init.method).toBe("POST");
  expect(init.body).toBeInstanceOf(FormData);
  expect((init.body as FormData).get("file")).toBe(file);
  const headers = new Headers(init.headers);
  expect(headers.get("Authorization")).toBe("Bearer tok");
  expect(headers.get("Content-Type")).toBeNull();
});

test("WP3-T07 / AC-12, FR-11: confirmMeal posts the reviewed items as JSON", async () => {
  const fetchMock = vi.fn().mockResolvedValue(okJson({ id: "m1", items: [] }, 201));
  vi.stubGlobal("fetch", fetchMock);
  const payload = {
    image_ref: "meals/u/p.jpg",
    items: [{ label: "rice", confidence: 0.9, portion_size: "large" as const }],
  };

  await confirmMeal(payload);

  expect(fetchMock.mock.calls[0][0]).toBe(`${BASE}/api/v1/meal_photo/confirm`);
  const init = fetchMock.mock.calls[0][1] as RequestInit;
  expect(new Headers(init.headers).get("Content-Type")).toBe("application/json");
  expect(JSON.parse(init.body as string)).toEqual(payload);
});

test("WP5-T08 / AC-12, FR-18: extractDietPlan posts FormData with the bearer header and no JSON content type", async () => {
  setToken("tok");
  const fetchMock = vi.fn().mockResolvedValue(
    okJson({
      file_ref: "plans/u/p.pdf",
      source: "text",
      extraction_ms: 12,
      meal_slots: [],
      targets: [],
      restrictions: [],
      warnings: [],
    }),
  );
  vi.stubGlobal("fetch", fetchMock);
  const file = new File(["%PDF-1.4"], "plan.pdf", { type: "application/pdf" });

  const result = await extractDietPlan(file);

  expect(result.file_ref).toBe("plans/u/p.pdf");
  expect(fetchMock.mock.calls[0][0]).toBe(`${BASE}/api/v1/diet_plan/extract`);
  const init = fetchMock.mock.calls[0][1] as RequestInit;
  expect(init.method).toBe("POST");
  expect((init.body as FormData).get("file")).toBe(file);
  const headers = new Headers(init.headers);
  expect(headers.get("Authorization")).toBe("Bearer tok");
  expect(headers.get("Content-Type")).toBeNull();
});

test("WP5-T08 / AC-14: confirmDietPlan posts the edited rules as JSON", async () => {
  const fetchMock = vi.fn().mockResolvedValue(okJson({ id: "p1", confirmed: true }, 201));
  vi.stubGlobal("fetch", fetchMock);
  const payload = {
    file_ref: "plans/u/p.pdf",
    meal_slots: [{ name: "Breakfast", time_hint: null, items: ["oats"] }],
    targets: [],
    restrictions: [],
  };

  const result = await confirmDietPlan(payload);

  expect(result.id).toBe("p1");
  expect(fetchMock.mock.calls[0][0]).toBe(`${BASE}/api/v1/diet_plan/confirm`);
  const init = fetchMock.mock.calls[0][1] as RequestInit;
  expect(init.method).toBe("POST");
  expect(JSON.parse(init.body as string)).toEqual(payload);
});

test("WP5-T08 / AC-9: getActiveDietPlan requests the active plan", async () => {
  const fetchMock = vi.fn().mockResolvedValue(okJson({ id: "p1", confirmed: true }));
  vi.stubGlobal("fetch", fetchMock);
  expect((await getActiveDietPlan()).id).toBe("p1");
  expect(fetchMock.mock.calls[0][0]).toBe(`${BASE}/api/v1/diet_plan/active`);
});
