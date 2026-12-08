# NUTRI-14 – WP6 – Quick-tap, checklist & history

**Plane:** https://app.plane.so/browse/NUTRI-14/   **Branch:** nutri-14/quick-tap-checklist-history
**Covers:** FR-24, FR-25, FR-26, FR-27, FR-28, NFR-09, NFR-14

## Goal

With a confirmed diet plan and some logged meals in place, the user opens the home screen and
sees today's checklist: one row per meal slot from the active plan, each tappable to mark done.
The tick persists for that day only — tomorrow starts fresh. After confirming a meal the app
asks exactly one tap-only question (e.g. "How hungry are you now?"), stores the answer against
that meal, and never asks again for the same event. A history screen lists meals for a chosen
date, and a dashboard shows daily and weekly calorie/macro totals that match the sum of the
confirmed meals in that period.

## Scope

**In:** daily checklist instance retrieval and per-slot tick (FR-23 generation already landed in
WP5); a server-side quick-tap question catalogue with tap-only options and one-per-trigger
enforcement; response storage linked to a meal or a day; meal history filtered by date; a
daily/weekly nutrition summary; the four screens in the SPA (checklist, quick-tap prompt,
history, dashboard).

**Out (deferred):** free-text answers of any kind (excluded by NFR-09, not deferred); editing a
past day's checklist beyond tick/untick; per-slot nutrition targets vs. actuals comparison
(belongs to FR-28's "simple" reading — totals only); the deletion flow (NFR-12) which is
NUTRI-15/IT-05.

## Acceptance criteria

- [x] AC-1 (FR-23, FR-24) `GET /api/v1/checklist_log/checklist?date=` returns exactly one
      instance for that date, built from the active plan's template on first request, with
      every slot from the template and a `done` flag per slot.
- [x] AC-2 (FR-24) `POST .../checklist/{date}/slots/{slot_id}` with `{"done": true}` marks that
      slot done for that date and it persists; the same slot on another date is unaffected.
- [x] AC-3 (NFR-14) Each ticked slot records the acting user id and a UTC timestamp; unticking
      clears them. A tick by a user who does not own the plan is rejected 404.
- [x] AC-4 (FR-25) `GET /api/v1/quick_tap/next?trigger=&linked_entity_type=&linked_entity_id=`
      returns at most one question, and returns none once that event already has a response.
- [x] AC-5 (NFR-09) Every question in the catalogue is tap-only: a fixed list of options with
      no free-text field; the API rejects an option value outside the question's list.
- [x] AC-6 (FR-26) A stored response references its originating meal id (or the day) and the
      question id; it is returned by `GET /api/v1/quick_tap/responses?linked_entity_id=`.
- [x] AC-7 (FR-27) `GET /api/v1/checklist_log/meals?date=` returns the caller's confirmed meals
      for that date, newest first, and only the caller's; a full-day query answers in ≤ 2 s.
- [x] AC-8 (FR-28) `GET /api/v1/checklist_log/summary?period=day|week&date=` returns calorie and
      macro totals equal to the sum of that period's confirmed meals, plus a per-day breakdown
      for the week view.
- [x] AC-9 (NFR-06) All six new endpoints reject an unauthenticated request with 401.
- [x] AC-10 (FR-24, FR-27, FR-28, NFR-09) The SPA has a checklist screen with tappable slots, a
      history screen filtered by date, a dashboard showing day and week totals, and a quick-tap
      prompt shown once after a meal is confirmed.

## Design

Components touched (CONTEXT.md §7): **Checklist & Log** (`app/checklist_log/`) and **Quick-Tap
Service** (`app/quick_tap/`), both currently placeholder routers mounted behind the global auth
dependency in `app/main.py` (so AC-9 holds by construction and is verified, not re-implemented).

### Checklist & Log

- Reuses `app.diet_plan.checklist.ensure_instance` for generation — WP5 built it for this.
- `slot_statuses` JSONB grows from `{done: bool}` to `{done, done_at, done_by}`. No migration
  is needed (JSONB, and existing rows default-read as not done); NFR-13 is unaffected.
- Endpoints, all resolving the caller's active plan the same way `/diet_plan/active` does:
  - `GET  /api/v1/checklist_log/checklist?date=` (default today)
  - `POST /api/v1/checklist_log/checklist/{date}/slots/{slot_id}` `{done: bool}`
  - `GET  /api/v1/checklist_log/meals?date=` (FR-27)
  - `GET  /api/v1/checklist_log/summary?period=day|week&date=` (FR-28)
- The summary sums `MealLog.total_nutrition` over `status = confirmed` rows in the period,
  keyed on `logged_at`, using the same `Nutrition` shape as `app.meal_photo.portion`.

### Quick-Tap Service

- `app/quick_tap/catalogue.py`: a frozen list of `Question(id, trigger, prompt, options)` where
  each option is `(value, label)`. Tap-only by construction (NFR-09) — there is no free-text
  variant in the type.
- `GET /api/v1/quick_tap/next` offers one question the first time it is asked about an entity
  and none ever after, so a triggering event is asked about exactly once (FR-25). Which of the
  trigger's questions an event gets is derived from the entity id, so consecutive meals are not
  all asked the same thing.
- `POST /api/v1/quick_tap/responses` validates the option against the question's list and
  stores `QuickTapResponse` with `linked_entity_type`/`linked_entity_id` (FR-26). `created_at`
  from `CreatedAtMixin` plus `user_id` covers the audit side of NFR-14.

### Frontend

`ChecklistScreen`, `HistoryScreen`, `DashboardScreen`, `QuickTapPrompt`, reached from
`HomeScreen`; client functions added to `src/api/client.ts` mirroring the new schemas.
`LoggedScreen` — the screen reached by confirming a meal, i.e. the triggering event — renders
`QuickTapPrompt` linked to the new meal.

## Tests

| Test ID | Verifies | Type |
|---|---|---|
| UT-02 (extended) | AC-1, AC-2 — one instance per day, independent completion state | pytest |
| UT-05 | AC-5 — catalogue options are tap-only; unknown option rejected | pytest |
| UT-06 | AC-8 — summary arithmetic incl. empty period and missing nutrition | pytest |
| IT-06 | AC-1–AC-3 — checklist tick round-trip through API + DB | pytest |
| IT-07 | AC-4, AC-6 — one question per event; response linked to its meal | pytest |
| IT-08 | AC-7 — history filtered by date, scoped to the caller | pytest |
| SC-01 (extended) | AC-9 — the six new routes without a token return 401 | pytest |
| FE-06 | AC-10 — checklist tick, history filter, dashboard totals, prompt shown once | Vitest |

## Open questions

Resolved as assumptions, since the ticket was queued for unattended execution:

1. **Which plan drives the checklist?** The caller's most recently confirmed plan, matching the
   rule `/diet_plan/active` already established in NUTRI-13.
2. **Week boundary for FR-28?** Monday–Sunday ISO week containing the requested date.
3. **Timezone?** UTC throughout, consistent with `logged_at` and the rest of the API.
4. **Can a past day be ticked?** Yes — any date the active plan covers; the report gives no
   restriction, and blocking it would break the "persists for that day" test at midnight.
