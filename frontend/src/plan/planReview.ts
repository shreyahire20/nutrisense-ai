/**
 * Review-screen state for the diet-plan flow (FR-21, FR-22, NFR-05). Pure functions so the
 * confirm payload is testable without the DOM: every extracted row keeps the confidence it
 * came with (`origin`), rows the user adds are marked "user", and `toConfirmRequest` sends the
 * edited values only (specs/NUTRI-13.md AC-13, AC-14).
 */
import type {
  ConfidenceBand,
  ExtractResponse,
  PlanConfirmRequest,
  RestrictionKind,
} from "../api/client";

export type Origin = { confidence: number; band: ConfidenceBand } | "user";

export interface ItemRow {
  id: string;
  text: string;
  origin: Origin;
}

export interface SlotRow {
  id: string;
  name: string;
  time_hint: string;
  items: ItemRow[];
  origin: Origin;
}

export interface TargetRow {
  id: string;
  name: string;
  /** Kept as typed so a half-typed number does not snap back while editing. */
  value: string;
  unit: string;
  origin: Origin;
}

export interface RestrictionRow {
  id: string;
  text: string;
  kind: RestrictionKind;
  origin: Origin;
}

export interface PlanReviewState {
  slots: SlotRow[];
  targets: TargetRow[];
  restrictions: RestrictionRow[];
}

let counter = 0;
function newId(): string {
  counter += 1;
  return `new-${counter}`;
}

export function initPlanReview(extraction: ExtractResponse): PlanReviewState {
  return {
    slots: extraction.meal_slots.map((slot) => ({
      id: slot.id,
      name: slot.name,
      time_hint: slot.time_hint ?? "",
      origin: { confidence: slot.confidence, band: slot.confidence_band },
      items: slot.items.map((item) => ({
        id: item.id,
        text: item.text,
        origin: { confidence: item.confidence, band: item.confidence_band },
      })),
    })),
    targets: extraction.targets.map((target) => ({
      id: target.id,
      name: target.name,
      value: String(target.value),
      unit: target.unit,
      origin: { confidence: target.confidence, band: target.confidence_band },
    })),
    restrictions: extraction.restrictions.map((restriction) => ({
      id: restriction.id,
      text: restriction.text,
      kind: restriction.kind,
      origin: { confidence: restriction.confidence, band: restriction.confidence_band },
    })),
  };
}

function mapSlot(state: PlanReviewState, id: string, change: (slot: SlotRow) => SlotRow) {
  return { ...state, slots: state.slots.map((slot) => (slot.id === id ? change(slot) : slot)) };
}

// ---- meal slots ----

export function updateSlot(
  state: PlanReviewState,
  id: string,
  patch: Partial<Pick<SlotRow, "name" | "time_hint">>,
): PlanReviewState {
  return mapSlot(state, id, (slot) => ({ ...slot, ...patch }));
}

export function addSlot(state: PlanReviewState): PlanReviewState {
  return {
    ...state,
    slots: [...state.slots, { id: newId(), name: "", time_hint: "", items: [], origin: "user" }],
  };
}

export function removeSlot(state: PlanReviewState, id: string): PlanReviewState {
  return { ...state, slots: state.slots.filter((slot) => slot.id !== id) };
}

export function addItem(state: PlanReviewState, slotId: string): PlanReviewState {
  return mapSlot(state, slotId, (slot) => ({
    ...slot,
    items: [...slot.items, { id: newId(), text: "", origin: "user" }],
  }));
}

export function updateItem(
  state: PlanReviewState,
  slotId: string,
  itemId: string,
  text: string,
): PlanReviewState {
  return mapSlot(state, slotId, (slot) => ({
    ...slot,
    items: slot.items.map((item) => (item.id === itemId ? { ...item, text } : item)),
  }));
}

export function removeItem(state: PlanReviewState, slotId: string, itemId: string): PlanReviewState {
  return mapSlot(state, slotId, (slot) => ({
    ...slot,
    items: slot.items.filter((item) => item.id !== itemId),
  }));
}

// ---- daily targets ----

export function updateTarget(
  state: PlanReviewState,
  id: string,
  patch: Partial<Pick<TargetRow, "name" | "value" | "unit">>,
): PlanReviewState {
  return {
    ...state,
    targets: state.targets.map((target) => (target.id === id ? { ...target, ...patch } : target)),
  };
}

export function addTarget(state: PlanReviewState): PlanReviewState {
  return {
    ...state,
    targets: [...state.targets, { id: newId(), name: "", value: "", unit: "", origin: "user" }],
  };
}

export function removeTarget(state: PlanReviewState, id: string): PlanReviewState {
  return { ...state, targets: state.targets.filter((target) => target.id !== id) };
}

// ---- restrictions ----

export function updateRestriction(
  state: PlanReviewState,
  id: string,
  patch: Partial<Pick<RestrictionRow, "text" | "kind">>,
): PlanReviewState {
  return {
    ...state,
    restrictions: state.restrictions.map((r) => (r.id === id ? { ...r, ...patch } : r)),
  };
}

export function addRestriction(state: PlanReviewState): PlanReviewState {
  return {
    ...state,
    restrictions: [...state.restrictions, { id: newId(), text: "", kind: "avoid", origin: "user" }],
  };
}

export function removeRestriction(state: PlanReviewState, id: string): PlanReviewState {
  return { ...state, restrictions: state.restrictions.filter((r) => r.id !== id) };
}

// ---- confirm ----

function targetValue(target: TargetRow): number | null {
  const trimmed = target.value.trim();
  if (trimmed === "") return null;
  const value = Number(trimmed);
  return Number.isFinite(value) && value >= 0 ? value : null;
}

function isBlankTarget(target: TargetRow): boolean {
  return target.name.trim() === "" && target.value.trim() === "";
}

/** AC-14: at least one slot, every slot named, every non-blank target a usable number. */
export function canConfirm(state: PlanReviewState): boolean {
  if (state.slots.length === 0) return false;
  if (state.slots.some((slot) => slot.name.trim() === "")) return false;
  return state.targets.every((target) => isBlankTarget(target) || targetValue(target) !== null);
}

/** Only the edited values go to the API; blank rows the user never filled in are dropped. */
export function toConfirmRequest(state: PlanReviewState, fileRef: string): PlanConfirmRequest {
  return {
    file_ref: fileRef,
    meal_slots: state.slots.map((slot) => ({
      name: slot.name.trim(),
      time_hint: slot.time_hint.trim() === "" ? null : slot.time_hint.trim(),
      items: slot.items.map((item) => item.text.trim()).filter((text) => text !== ""),
    })),
    targets: state.targets
      .filter((target) => !isBlankTarget(target) && target.name.trim() !== "")
      .flatMap((target) => {
        const value = targetValue(target);
        return value === null
          ? []
          : [{ name: target.name.trim(), value, unit: target.unit.trim() }];
      }),
    restrictions: state.restrictions
      .filter((r) => r.text.trim() !== "")
      .map((r) => ({ text: r.text.trim(), kind: r.kind })),
  };
}
