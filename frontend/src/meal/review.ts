/**
 * Review-screen state for the meal-photo flow (FR-08, FR-09, NFR-05). Pure functions so the
 * confirm payload is testable without the DOM: only included items are sent, with whatever
 * label and portion the user tapped (specs/NUTRI-11.md AC-11, AC-12).
 */
import type { AnalyzedItem, ConfirmItem, PortionSize } from "../api/client";

export interface ReviewItem extends AnalyzedItem {
  /** Label Gemini originally gave, kept for the "not this?" chips after a correction. */
  detected_label: string;
  included: boolean;
}

export function initReview(items: AnalyzedItem[]): ReviewItem[] {
  return items.map((item) => ({ ...item, detected_label: item.label, included: item.selected }));
}

function update(
  state: ReviewItem[],
  id: string,
  change: (item: ReviewItem) => ReviewItem,
): ReviewItem[] {
  return state.map((item) => (item.id === id ? change(item) : item));
}

export function toggleInclude(state: ReviewItem[], id: string): ReviewItem[] {
  return update(state, id, (item) => ({ ...item, included: !item.included }));
}

export function setPortion(state: ReviewItem[], id: string, size: PortionSize): ReviewItem[] {
  return update(state, id, (item) => ({ ...item, portion_size: size }));
}

/** FR-09: the corrected label replaces the detected one and the item counts as chosen. */
export function chooseAlternative(state: ReviewItem[], id: string, label: string): ReviewItem[] {
  return update(state, id, (item) => ({
    ...item,
    label,
    included: true,
    alternatives: [item.label, ...item.alternatives.filter((a) => a !== label)],
  }));
}

export function removeItem(state: ReviewItem[], id: string): ReviewItem[] {
  return state.filter((item) => item.id !== id);
}

export function toConfirmItems(state: ReviewItem[]): ConfirmItem[] {
  return state
    .filter((item) => item.included)
    .map(({ label, confidence, portion_size }) => ({ label, confidence, portion_size }));
}
