/**
 * Typed client for the NutriSense API (CONTEXT.md §7: the SPA talks only to the API Application).
 * Base URL comes from VITE_API_URL. Every request carries the stored JWT as a bearer token
 * (FR-03); a 401 drops the token and notifies subscribers so the app returns to login (FR-04).
 */

import { shrinkImage } from "./shrinkImage";

export const API_BASE_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

const TOKEN_KEY = "nutrisense.token";

// ---- Types mirrored from backend/app/auth/schemas.py ----

export interface HealthResponse {
  status: "ok";
}

export interface User {
  id: string;
  email: string;
  name: string | null;
  restrictions: string[];
  goals: string[];
  onboarding_completed: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  user: User;
}

export interface SignupRequest {
  email: string;
  password: string;
  name: string | null;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface PreferenceOption {
  value: string;
  label: string;
}

export interface PreferenceOptions {
  restrictions: PreferenceOption[];
  goals: PreferenceOption[];
}

export interface PreferencesRequest {
  restrictions: string[];
  goals: string[];
}

// ---- Types mirrored from backend/app/meal_photo/schemas.py (specs/NUTRI-11.md) ----

export type PortionSize = "small" | "medium" | "large";
export type ConfidenceBand = "high" | "medium" | "low";

export interface AnalyzedItem {
  id: string;
  label: string;
  confidence: number;
  confidence_band: ConfidenceBand;
  portion_size: PortionSize;
  alternatives: string[];
  selected: boolean;
}

export interface AnalyzeResponse {
  image_ref: string;
  analysis_ms: number;
  items: AnalyzedItem[];
}

export interface Nutrition {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
}

export interface ConfirmItem {
  label: string;
  confidence: number | null;
  portion_size: PortionSize;
}

export interface ConfirmRequest {
  image_ref: string;
  items: ConfirmItem[];
  logged_at?: string;
}

export interface FoodItemOut {
  id: string;
  label: string;
  confidence: number | null;
  portion: {
    size: PortionSize;
    multiplier: number;
    serving_g: number | null;
    grams: number | null;
  };
  nutrition: Nutrition | null;
  food_db_ref: string | null;
  /** FR-10: whether `nutrition` traces to `food_db_ref`, the database had no such food, or
   * the database could not be reached when the meal was confirmed. */
  nutrition_status: "found" | "not_found" | "unavailable";
}

export interface MealLogOut {
  id: string;
  source: string;
  status: string;
  image_ref: string | null;
  logged_at: string;
  confirmed_at: string | null;
  total_nutrition: Nutrition | null;
  items: FoodItemOut[];
  /** Time spent in nutrition lookups (PF-02). */
  lookup_ms: number;
  /** Human-readable note when some items could not be looked up (NFR-10). */
  message: string | null;
}

// ---- Types mirrored from backend/app/diet_plan/schemas.py (specs/NUTRI-13.md) ----

export type RestrictionKind = "avoid" | "limit" | "allergy" | "other";
export type ExtractionSource = "text" | "scanned";

export interface ExtractedItem {
  id: string;
  text: string;
  confidence: number;
  confidence_band: ConfidenceBand;
}

export interface ExtractedSlot {
  id: string;
  name: string;
  time_hint: string | null;
  items: ExtractedItem[];
  confidence: number;
  confidence_band: ConfidenceBand;
}

export interface ExtractedTarget {
  id: string;
  name: string;
  value: number;
  unit: string;
  confidence: number;
  confidence_band: ConfidenceBand;
}

export interface ExtractedRestriction {
  id: string;
  text: string;
  kind: RestrictionKind;
  confidence: number;
  confidence_band: ConfidenceBand;
}

export interface ExtractResponse {
  file_ref: string;
  source: ExtractionSource;
  extraction_ms: number;
  meal_slots: ExtractedSlot[];
  targets: ExtractedTarget[];
  restrictions: ExtractedRestriction[];
  warnings: string[];
}

export interface ConfirmSlot {
  name: string;
  time_hint: string | null;
  items: string[];
}

export interface ConfirmTarget {
  name: string;
  value: number;
  unit: string;
}

export interface ConfirmRestriction {
  text: string;
  kind: RestrictionKind;
}

export interface PlanConfirmRequest {
  file_ref: string;
  meal_slots: ConfirmSlot[];
  targets: ConfirmTarget[];
  restrictions: ConfirmRestriction[];
}

export interface ChecklistTemplateSlot {
  id: string;
  name: string;
  time_hint: string | null;
  items: string[];
}

export interface DietPlanOut {
  id: string;
  source_file: string | null;
  confirmed: boolean;
  confirmed_at: string | null;
  restrictions: ConfirmRestriction[];
  daily_targets: { targets: ConfirmTarget[] } | null;
  checklist_template: { slots: ChecklistTemplateSlot[] } | null;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// ---- Token storage (localStorage; see specs/NUTRI-10.md open question 3) ----

let memoryToken: string | null = null;

function storage(): Storage | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  return storage()?.getItem(TOKEN_KEY) ?? memoryToken;
}

export function setToken(token: string): void {
  memoryToken = token;
  storage()?.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  memoryToken = null;
  storage()?.removeItem(TOKEN_KEY);
}

const unauthorizedListeners = new Set<() => void>();

/** Subscribe to "the API rejected our token" events. Returns an unsubscribe function. */
export function onUnauthorized(listener: () => void): () => void {
  unauthorizedListeners.add(listener);
  return () => unauthorizedListeners.delete(listener);
}

// ---- Core request ----

async function errorMessage(response: Response, path: string): Promise<string> {
  const fallback = `API request to ${path} failed with status ${response.status}`;
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      // FastAPI validation errors: [{loc, msg, ...}]
      const msgs = body.detail
        .map((d: { msg?: unknown }) => (typeof d.msg === "string" ? d.msg : null))
        .filter((m): m is string => m !== null);
      if (msgs.length) return msgs.join("; ");
    }
  } catch {
    /* non-JSON body */
  }
  return fallback;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  // FormData bodies must let the browser set the multipart boundary itself.
  if (init.body !== undefined && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  } catch {
    // The browser's own wording ("Failed to fetch", "Load failed") means nothing to a user (NFR-10).
    throw new ApiError(0, "We couldn't reach the server. Check your connection and try again.");
  }
  if (response.status === 401) {
    clearToken();
    unauthorizedListeners.forEach((listener) => listener());
  }
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response, path));
  }
  return (await response.json()) as T;
}

function json(method: "POST" | "PUT", body: unknown): RequestInit {
  return { method, body: JSON.stringify(body) };
}

// ---- Endpoints ----

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export async function signup(payload: SignupRequest): Promise<TokenResponse> {
  const result = await request<TokenResponse>("/api/v1/auth/signup", json("POST", payload));
  setToken(result.access_token);
  return result;
}

export async function login(payload: LoginRequest): Promise<TokenResponse> {
  const result = await request<TokenResponse>("/api/v1/auth/login", json("POST", payload));
  setToken(result.access_token);
  return result;
}

export function getMe(): Promise<User> {
  return request<User>("/api/v1/auth/me");
}

export function getPreferenceOptions(): Promise<PreferenceOptions> {
  return request<PreferenceOptions>("/api/v1/auth/preference-options");
}

export function updatePreferences(payload: PreferencesRequest): Promise<User> {
  return request<User>("/api/v1/auth/preferences", json("PUT", payload));
}

/** FR-05: send a meal photo for identification. Nothing is logged until confirmMeal(). */
export async function analyzeMealPhoto(file: File): Promise<AnalyzeResponse> {
  const body = new FormData();
  body.append("file", await shrinkImage(file));
  return request<AnalyzeResponse>("/api/v1/meal_photo/analyze", {
    method: "POST",
    body,
  });
}

/** FR-08, FR-11: persist the reviewed items as one confirmed meal. */
export function confirmMeal(payload: ConfirmRequest): Promise<MealLogOut> {
  return request<MealLogOut>("/api/v1/meal_photo/confirm", json("POST", payload));
}

/** FR-18: send a diet-plan PDF for extraction. Nothing is saved until confirmDietPlan(). */
export function extractDietPlan(file: File): Promise<ExtractResponse> {
  const body = new FormData();
  body.append("file", file);
  return request<ExtractResponse>("/api/v1/diet_plan/extract", {
    method: "POST",
    body,
  });
}

/** FR-21–FR-23: persist the reviewed, edited rules as one confirmed plan with a checklist. */
export function confirmDietPlan(payload: PlanConfirmRequest): Promise<DietPlanOut> {
  return request<DietPlanOut>("/api/v1/diet_plan/confirm", json("POST", payload));
}

/** The caller's most recently confirmed plan; rejects with a 404 ApiError when there is none. */
export function getActiveDietPlan(): Promise<DietPlanOut> {
  return request<DietPlanOut>("/api/v1/diet_plan/active");
}

// ---- Types mirrored from backend/app/checklist_log/ and app/quick_tap/ (specs/NUTRI-14.md) ----

export interface ChecklistSlot {
  id: string;
  name: string;
  time_hint: string | null;
  items: string[];
  done: boolean;
  done_at: string | null;
  done_by: string | null;
}

export interface ChecklistOut {
  id: string;
  plan_id: string;
  date: string;
  slots: ChecklistSlot[];
}

export interface MealHistoryOut {
  date: string;
  meals: MealLogOut[];
}

export type SummaryPeriod = "day" | "week";

export interface DayTotals {
  date: string;
  totals: Nutrition;
  meal_count: number;
}

export interface SummaryOut {
  period: SummaryPeriod;
  start: string;
  end: string;
  totals: Nutrition;
  meal_count: number;
  days: DayTotals[];
}

export type LinkedEntityType = "meal_log" | "diet_plan" | "day";
export type QuickTapTrigger = "meal_logged" | "day_start";

export interface QuickTapOption {
  value: string;
  label: string;
}

export interface QuickTapQuestion {
  id: string;
  trigger: QuickTapTrigger;
  prompt: string;
  options: QuickTapOption[];
}

export interface QuickTapResponseOut {
  id: string;
  question_id: string;
  response: { value: string; label: string };
  linked_entity_type: LinkedEntityType | null;
  linked_entity_id: string | null;
  created_at: string;
}

/** Today's date as the API expects it (YYYY-MM-DD). */
export function isoDate(when: Date = new Date()): string {
  return when.toISOString().slice(0, 10);
}

/** FR-23, FR-24: the active plan's checklist for a date; rejects with 404 when no plan. */
export function getChecklist(date: string): Promise<ChecklistOut> {
  return request<ChecklistOut>(`/api/v1/checklist_log/checklist?date=${date}`);
}

/** FR-24, NFR-14: mark one slot done (or not) for that date. */
export function setChecklistSlot(
  date: string,
  slotId: string,
  done: boolean,
): Promise<ChecklistOut> {
  return request<ChecklistOut>(
    `/api/v1/checklist_log/checklist/${date}/slots/${encodeURIComponent(slotId)}`,
    json("POST", { done }),
  );
}

/** FR-27: the caller's confirmed meals for one date. */
export function getMealHistory(date: string): Promise<MealHistoryOut> {
  return request<MealHistoryOut>(`/api/v1/checklist_log/meals?date=${date}`);
}

/** FR-28: calorie and macro totals for the day or ISO week containing `date`. */
export function getNutritionSummary(period: SummaryPeriod, date: string): Promise<SummaryOut> {
  return request<SummaryOut>(`/api/v1/checklist_log/summary?period=${period}&date=${date}`);
}

/** FR-25: the single question to ask for this event, or null once it has been answered. */
export function getNextQuickTap(
  trigger: QuickTapTrigger,
  linkedEntityType: LinkedEntityType,
  linkedEntityId: string,
): Promise<{ question: QuickTapQuestion | null }> {
  const query = new URLSearchParams({
    trigger,
    linked_entity_type: linkedEntityType,
    linked_entity_id: linkedEntityId,
  });
  return request<{ question: QuickTapQuestion | null }>(`/api/v1/quick_tap/next?${query}`);
}

/** FR-26, NFR-09: store one tapped answer against the meal or day it relates to. */
export function answerQuickTap(payload: {
  question_id: string;
  option_value: string;
  linked_entity_type: LinkedEntityType;
  linked_entity_id: string;
}): Promise<QuickTapResponseOut> {
  return request<QuickTapResponseOut>("/api/v1/quick_tap/responses", json("POST", payload));
}
