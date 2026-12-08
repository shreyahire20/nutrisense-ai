# US-02 — quick-tap review (NFR-09)

> **NFR-09:** Quick-tap questions never require typed input.
> **Verification:** UI review of every question type.

This is that review. `backend/tests/test_quick_tap_catalogue.py` (UT-05) and
`frontend/src/quicktap/QuickTapPrompt.test.tsx` keep it honest: the first asserts every
catalogue entry is a prompt plus two or more options, the second asserts the rendered prompt
contains no text input at all.

Reviewed: 2026-09-22 (NUTRI-16, WP8), against `backend/app/quick_tap/catalogue.py`.

## Every question in the catalogue

| ID | Trigger | Prompt | Options (tap only) |
|---|---|---|---|
| `hunger_after_meal` | `meal_logged` | How full do you feel now? | Still hungry · Just right · Too full |
| `mood_after_meal` | `meal_logged` | How do you feel about this meal? | Happy with it · Neutral · Wish I'd eaten differently |
| `plan_intent_today` | `day_start` | How closely do you want to follow your plan today? | Strictly · Mostly · Flexibly |

## Review against NFR-09

| Check | Result |
|---|---|
| Does any question accept free text? | **No.** A `Question` is a prompt and a tuple of `Option`s; the type has nowhere to put typed input, so adding a free-text question would mean changing the module — which UT-05 would fail on. |
| Does the API accept an unlisted answer? | **No.** `validate_option` rejects anything not on the question's own list with a 422 (UT-05, IT-07). |
| Does the rendered prompt contain an input element? | **No.** Asserted directly: `expect(screen.queryByRole("textbox")).not.toBeInTheDocument()`. |
| Are the options a real choice? | **Yes.** Every question offers three distinct options; UT-05 fails a question with fewer than two. |
| Can a question be skipped? | **Yes.** The prompt is a section of the "meal logged" screen, not a gate — the user can tap "Log another" or "Done" and never answer. FR-25 asks the system to *ask*, not to require an answer. |
| How many questions per event? | **One, at most.** `/quick_tap/next` offers a single question the first time it is asked about a meal and none afterwards (FR-25, IT-07). |

## Findings

1. **NFR-09 is met by construction, not by discipline.** The tap-only property comes from the
   type, so it cannot be eroded by someone adding a question carelessly later. This is the
   strongest form the requirement could take.
2. **Only one trigger is wired into the UI.** `meal_logged` fires after a meal is confirmed.
   `day_start` has a question in the catalogue and is fully supported by the API, but nothing in
   the SPA asks it yet. Recorded as a gap: FR-25 says "at contextually relevant moments", and
   the start of a day is one that is specified but not yet used.
3. **Option wording is plain and non-judgemental.** "Wish I'd eaten differently" rather than
   "Bad choice" — worth keeping, since BR-02 is about users trusting the app rather than feeling
   graded by it.
