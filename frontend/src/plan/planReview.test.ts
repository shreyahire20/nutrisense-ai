/**
 * WP5-T04 – verifies AC-13 and AC-14 of specs/NUTRI-13.md (FR-21, FR-22, NFR-05): review state
 * keeps the extraction's confidences, every edit replaces the value, and the confirm payload
 * carries the edited values only.
 */
import { expect, test } from "vitest";
import type { ExtractResponse } from "../api/client";
import {
  addItem,
  addRestriction,
  addSlot,
  addTarget,
  canConfirm,
  initPlanReview,
  removeItem,
  removeRestriction,
  removeSlot,
  removeTarget,
  toConfirmRequest,
  updateItem,
  updateRestriction,
  updateSlot,
  updateTarget,
} from "./planReview";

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
  restrictions: [{ id: "r1", text: "no peanuts", kind: "allergy", confidence: 0.98, confidence_band: "high" }],
  warnings: [],
};

test("WP5-T04 / AC-13, NFR-05: init keeps each extracted entry's confidence as its origin", () => {
  const state = initPlanReview(EXTRACTION);
  expect(state.slots[0].origin).toEqual({ confidence: 0.95, band: "high" });
  expect(state.slots[0].items[1].origin).toEqual({ confidence: 0.5, band: "low" });
  expect(state.targets[0].origin).toEqual({ confidence: 0.9, band: "high" });
  expect(state.restrictions[0].origin).toEqual({ confidence: 0.98, band: "high" });
  expect(state.slots[0].name).toBe("Breakfast");
  expect(state.targets[0].value).toBe("1800");
});

test("WP5-T04 / AC-14, FR-22: edits replace values; the confirm payload carries the edited values", () => {
  let state = initPlanReview(EXTRACTION);
  state = updateSlot(state, "s1", { name: "Morning meal", time_hint: "" });
  state = updateItem(state, "s1", "i1", "oats 60 g with milk");
  state = removeItem(state, "s1", "i2");
  state = updateTarget(state, "t1", { value: "1900" });
  state = updateRestriction(state, "r1", { text: "no peanuts or tree nuts" });

  expect(toConfirmRequest(state, "plans/u/p.pdf")).toEqual({
    file_ref: "plans/u/p.pdf",
    meal_slots: [{ name: "Morning meal", time_hint: null, items: ["oats 60 g with milk"] }],
    targets: [{ name: "calories", value: 1900, unit: "kcal" }],
    restrictions: [{ text: "no peanuts or tree nuts", kind: "allergy" }],
  });
});

test("WP5-T04 / AC-13: rows the user adds carry origin 'user' and are sent on confirm", () => {
  let state = initPlanReview(EXTRACTION);
  state = addSlot(state);
  const newSlot = state.slots[1];
  expect(newSlot.origin).toBe("user");
  state = updateSlot(state, newSlot.id, { name: "Snack" });
  state = addItem(state, newSlot.id);
  state = updateItem(state, newSlot.id, state.slots[1].items[0].id, "20 g almonds");
  state = addTarget(state);
  state = updateTarget(state, state.targets[1].id, { name: "protein", value: "110", unit: "g" });
  state = addRestriction(state);
  state = updateRestriction(state, state.restrictions[1].id, { text: "limit sodium", kind: "limit" });

  const payload = toConfirmRequest(state, "plans/u/p.pdf");
  expect(payload.meal_slots[1]).toEqual({ name: "Snack", time_hint: null, items: ["20 g almonds"] });
  expect(payload.targets[1]).toEqual({ name: "protein", value: 110, unit: "g" });
  expect(payload.restrictions[1]).toEqual({ text: "limit sodium", kind: "limit" });
});

test("WP5-T04 / AC-14: remove helpers drop rows; blank items and rows are not sent", () => {
  let state = initPlanReview(EXTRACTION);
  state = removeTarget(state, "t1");
  state = removeRestriction(state, "r1");
  state = addItem(state, "s1"); // left blank on purpose
  state = addTarget(state); // left blank on purpose
  state = addRestriction(state); // left blank on purpose
  const payload = toConfirmRequest(state, "plans/u/p.pdf");
  expect(payload.targets).toEqual([]);
  expect(payload.restrictions).toEqual([]);
  expect(payload.meal_slots[0].items).toEqual(["oats 60 g", "1 banana"]);
  state = removeSlot(state, "s1");
  expect(state.slots).toEqual([]);
});

test("WP5-T04 / AC-14: canConfirm is false with no slots or a blank slot name, false while a target value is not a number", () => {
  let state = initPlanReview(EXTRACTION);
  expect(canConfirm(state)).toBe(true);
  expect(canConfirm(updateSlot(state, "s1", { name: "  " }))).toBe(false);
  expect(canConfirm(removeSlot(state, "s1"))).toBe(false);
  expect(canConfirm(updateTarget(state, "t1", { value: "lots" }))).toBe(false);
  state = addSlot(state); // new blank slot
  expect(canConfirm(state)).toBe(false);
});
