/** WP3-T04 – verifies AC-11, AC-12 of specs/NUTRI-11.md (FR-08, FR-09, NFR-05): review state. */
import { expect, test } from "vitest";
import type { AnalyzedItem } from "../api/client";
import {
  chooseAlternative,
  initReview,
  removeItem,
  setPortion,
  toConfirmItems,
  toggleInclude,
} from "./review";

const ITEMS: AnalyzedItem[] = [
  {
    id: "a",
    label: "grilled chicken",
    confidence: 0.92,
    confidence_band: "high",
    portion_size: "medium",
    alternatives: ["roast turkey"],
    selected: true,
  },
  {
    id: "b",
    label: "tofu",
    confidence: 0.35,
    confidence_band: "low",
    portion_size: "small",
    alternatives: ["paneer", "feta"],
    selected: false,
  },
];

test("WP3-T04 / AC-11, UT-04: include state starts from the server's selected flag", () => {
  const state = initReview(ITEMS);
  expect(state.map((r) => r.included)).toEqual([true, false]);
  expect(state.map((r) => r.label)).toEqual(["grilled chicken", "tofu"]);
});

test("WP3-T04 / AC-11: toggling include flips one item only", () => {
  const state = toggleInclude(initReview(ITEMS), "b");
  expect(state.map((r) => r.included)).toEqual([true, true]);
  expect(toggleInclude(state, "a").map((r) => r.included)).toEqual([false, true]);
});

test("WP3-T04 / AC-11, FR-07: setting a portion updates that item", () => {
  const state = setPortion(initReview(ITEMS), "a", "large");
  expect(state[0].portion_size).toBe("large");
  expect(state[1].portion_size).toBe("small");
});

test("WP3-T04 / AC-11, FR-09: choosing an alternative replaces the label, keeps the old one available and includes the item", () => {
  const state = chooseAlternative(initReview(ITEMS), "b", "paneer");
  expect(state[1].label).toBe("paneer");
  expect(state[1].included).toBe(true);
  expect(state[1].alternatives).toEqual(["tofu", "feta"]);
  expect(state[1].detected_label).toBe("tofu");
});

test("WP3-T04 / AC-11: removing an item drops it from the list", () => {
  expect(removeItem(initReview(ITEMS), "a").map((r) => r.id)).toEqual(["b"]);
});

test("WP3-T04 / AC-12, NFR-04: only included items are sent, with current label and portion", () => {
  let state = initReview(ITEMS);
  state = setPortion(state, "a", "large");
  expect(toConfirmItems(state)).toEqual([
    { label: "grilled chicken", confidence: 0.92, portion_size: "large" },
  ]);
  state = chooseAlternative(state, "b", "feta");
  expect(toConfirmItems(state)).toEqual([
    { label: "grilled chicken", confidence: 0.92, portion_size: "large" },
    { label: "feta", confidence: 0.35, portion_size: "small" },
  ]);
});
