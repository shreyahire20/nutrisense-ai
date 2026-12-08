# NUTRI-13 – WP5 Diet-plan PDF parser

**Plane:** https://app.plane.so/nutriai/browse/NUTRI-13/   **Branch:** nutri-13/diet-plan-parser   **Covers:** FR-18, FR-19, FR-20, FR-21, FR-22, FR-23, NFR-03, NFR-04, NFR-05 (prepares FR-24, NFR-14)

## Goal

When this is done a signed-in user taps "Upload a diet plan", picks the PDF their nutritionist gave them, and within about 20 s sees the plan the system read out of it next to the original document: a list of meal slots (breakfast, mid-morning snack, …) each with the foods the plan names, the daily targets it quantifies (calories, protein, …), and every restriction it states (avoid, limit, allergy). Every extracted rule carries a visible confidence indicator; a scanned PDF still produces a plan but is flagged "read from a scanned document – please check carefully". The user can edit any rule — rename a slot, add or remove an item, change a target value, add or delete a restriction — and only when they tap **Confirm** is a `DietPlan` written, marked confirmed, and turned into a reusable daily checklist template. Nothing about the plan is stored before that tap except the PDF file. From then on a checklist instance for any given day can be generated from the template, which is what WP6's "tick today's slot" screen consumes.

## Scope

**In**
- Backend Diet Plan Parser (`backend/app/diet_plan/`): `POST /api/v1/diet_plan/extract` (multipart PDF → stored file + structured extraction), `POST /api/v1/diet_plan/confirm` (user-reviewed rules → confirmed `DietPlan` with `checklist_template`), `GET /api/v1/diet_plan/active` (the caller's most recently confirmed plan, or `404`).
- Text-layer extraction with `pypdf`; scanned-PDF detection (no usable text layer) and multimodal fallback that sends the PDF bytes to Gemini (FR-20).
- Gemini `extract_diet_plan` implemented in `app/integrations/gemini.py` with structured JSON output; the Diet Plan Parser is its only caller (CONTEXT.md §7, NFR-11).
- Checklist template builder and daily instance generator (`app/diet_plan/checklist.py`): `build_template(slots)` and `instance_for(plan, date)` / `ensure_instance(db, plan, date)`, the logic UT-02 tests. WP6 exposes it over HTTP.
- PDF storage under `UPLOAD_DIR/plans/<user_id>/<uuid>.pdf`, validated by magic bytes, max 10 MB, owner check on confirm (SC-01).
- Frontend: `PlanUploadScreen`, `PlanReviewScreen` (side-by-side: PDF preview left, editable rules right), `PlanActivatedScreen`, Home button "Upload a diet plan", `api/client.ts` functions.

**Out (deferred, with ID)**
- Marking slots done, `GET /api/v1/checklist_log/today`, the checklist screen (FR-24) → NUTRI-14 (WP6). WP5 ships `ensure_instance` so WP6 only adds the endpoints and screen.
- Post-plan quick-tap question (FR-25/26) → NUTRI-14.
- Encrypted object storage (NFR-07) → NUTRI-17 (WP9); the PDF goes to the local `UPLOAD_DIR` volume like photos, in one swappable module.
- Serving the stored PDF back (`GET …/files/{ref}`) → NUTRI-14 with history; the review screen previews the local file the browser just picked.
- Deleting a plan and its instances (NFR-12) → NUTRI-15 / IT-05.
- Labelled-PDF accuracy runs (AI-03) and timed runs (PF-03) → NUTRI-16 (WP8). WP5 records `extraction_ms` so PF-03 can read it.
- Comparing plan targets with logged intake (dashboard, FR-28) → NUTRI-14.
- Nutrition values for plan items (USDA, FR-10) → NUTRI-12 (WP4). Plan items are stored as the nutritionist's text; WP5 does not call `NutritionLookup`.

## Acceptance criteria

- [x] AC-1 (FR-18) `POST /api/v1/diet_plan/extract` accepts `multipart/form-data` with field `file` that is a PDF (magic bytes `%PDF-`) up to 10 MB, stores it under `UPLOAD_DIR/plans/<user_id>/<uuid>.pdf`, and runs extraction in the same request. Not a PDF → `415` with a human-readable message; over 10 MB → `413`; no file → `422`.
- [x] AC-2 (FR-19, NFR-05) The extract response is `{file_ref, source, extraction_ms, meal_slots, targets, restrictions, warnings}` where `source` is `"text"` or `"scanned"`; each `meal_slots[]` entry has `id` (client handle), `name`, `time_hint` (string or null), `items` (list of `{id, text, confidence}`) and `confidence`; each `targets[]` entry has `id`, `name`, `value` (number), `unit` (string), `confidence`; each `restrictions[]` entry has `id`, `text`, `kind` (`avoid|limit|allergy|other`), `confidence`. All confidences are 0–1 and each entry also carries `confidence_band` (`high ≥ 0.8`, `medium ≥ 0.6`, `low`, same constants as WP3). Rules are structured data, never a free-text blob.
- [x] AC-3 (FR-19 — WP5-T01) With a text-layer PDF, the text is extracted with `pypdf` (pages joined with form feeds) and sent to Gemini as `text/plain`; the PDF bytes themselves are not sent. A page is considered to have a text layer when its extracted text has at least `MIN_TEXT_CHARS = 40` non-whitespace characters; a document is "text" when at least one page qualifies.
- [x] AC-4 (FR-20 — IT-04) When no page qualifies, the PDF bytes are sent to Gemini as `application/pdf` (multimodal), the response has `source = "scanned"`, every confidence is multiplied by `SCANNED_CONFIDENCE_FACTOR = 0.8` before banding, and `warnings` contains `"Read from a scanned document – please check every rule carefully."`.
- [x] AC-5 (FR-21, NFR-04 — IT-03) Extract writes **no** `diet_plans` or `checklist_instances` rows. After extract, both tables are unchanged; only the PDF file exists.
- [x] AC-6 (FR-21, FR-22, FR-23, NFR-04, NFR-14 — IT-03) `POST /api/v1/diet_plan/confirm` with `{file_ref, meal_slots: [{name, time_hint?, items: [str]}], targets: [{name, value, unit}], restrictions: [{text, kind}]}` creates exactly one `diet_plans` row with `confirmed = true`, `confirmed_at = now`, `user_id = created_by =` caller, `source_file = file_ref`, `restrictions` = the submitted restriction objects, `daily_targets = {"targets": [...]}` as submitted, and `checklist_template = {"slots": [{id, name, time_hint, items: [str]}]}` built from the **submitted** (edited) slots, not the raw extraction. Response `201` with the plan (`id`, `confirmed_at`, `restrictions`, `daily_targets`, `checklist_template`). Empty `meal_slots` → `422` ("Add at least one meal slot"). Slot names and item texts are 1–120 chars; an item list may be empty (a slot such as "Water – 2 L" is its own item). Target `value` ≥ 0.
- [x] AC-7 (SC-01) Confirm with a `file_ref` that does not belong to the caller (another user's folder, a path outside `plans/`, or a missing file) → `404`; nothing is written.
- [x] AC-8 (FR-23 — UT-02) `checklist.instance_for(plan, date)` returns `{plan_id, date, slot_statuses: {slot_id: {"done": false}}}` with exactly one key per template slot; `ensure_instance(db, plan, date)` inserts a `checklist_instances` row for that date if none exists and returns the existing one otherwise. Called for two consecutive dates it yields two rows whose `slot_statuses` are independent (marking one done leaves the other untouched); calling it twice for the same date yields one row.
- [x] AC-9 (FR-21) `GET /api/v1/diet_plan/active` returns the caller's most recently confirmed plan (`confirmed_at` desc) with the same body as confirm's response, or `404` "No active diet plan yet." Plans of other users are never returned.
- [x] AC-10 (NFR-03, NFR-10) Gemini is called with the configured timeout (`GEMINI_TIMEOUT_SECONDS`). Timeout, SDK error, unparseable output or a PDF `pypdf` cannot open → `503` "We couldn't read this diet plan right now. Please try again or upload a different PDF." and the file is removed. `extraction_ms` records total time from receiving the bytes to the structured result (pypdf + Gemini) for PF-03. Without `GEMINI_API_KEY` → `503` "AI features are not configured on this server." (shared with the meal pipeline).
- [x] AC-11 (NFR-11) `pypdf` is imported only in `app/diet_plan/pdf_text.py`; Gemini is reached only through `GeminiClient.extract_diet_plan` via the existing `get_gemini_client` dependency, which tests override with a fake.
- [x] AC-12 (FR-18 — WP5-T05) SPA: Home shows "Upload a diet plan"; the upload screen has one `<input type="file" accept="application/pdf">` behind a large tap target and calls extract as soon as a file is chosen. While waiting it shows "Reading your plan…"; an `ApiError` is shown inline with "Try another file".
- [x] AC-13 (FR-21, FR-22, NFR-05 — WP5-T04, WP5-T06) The review screen renders side by side: the picked PDF in an `<iframe title="Your diet plan">` (object URL) on the left and, on the right, three editable sections — Meal slots (name input, time hint input, item inputs with "Remove" and "Add item", "Remove slot", "Add slot"), Daily targets (name, value, unit inputs, Remove/Add) and Restrictions (text input, kind select, Remove/Add). Each extracted entry shows a confidence badge with band and percentage; entries the user adds show "Added by you" instead. When `source = "scanned"` a warning banner shows the warning text. No plan is sent to the API until Confirm is tapped.
- [x] AC-14 (FR-22, FR-23 — WP5-T06) "Confirm plan" is disabled while there are zero slots or any slot has a blank name; tapping it sends the current edited values (not the original extraction) to confirm, then shows "Your plan is active" with the number of daily slots and a "Done" action back to Home.

## Design

### Backend

| File | Contents |
|---|---|
| `app/integrations/gemini.py` | Add Pydantic extraction schema (also the Gemini `response_schema`): `ExtractedItem(text, confidence)`, `ExtractedSlot(name, time_hint: str \| None, items: list[ExtractedItem], confidence)`, `ExtractedTarget(name, value: float, unit, confidence)`, `ExtractedRestriction(text, kind: RestrictionKind, confidence)`, `DietPlanExtraction(meal_slots, targets, restrictions)`. `GeminiClient.extract_diet_plan(document: bytes, mime_type: str) -> DietPlanExtraction` — `text/plain` sends the text as a string part, `application/pdf` sends `Part.from_bytes`. Shared `_call(contents, schema)` with the existing transient retry; `EXTRACT_PLAN_PROMPT` asks for one slot per named meal/time, quantified targets only, every avoid/limit/allergy statement as a restriction, honest confidences, no invented values. Errors → `GeminiError`. |
| `app/diet_plan/pdf_text.py` | `MIN_TEXT_CHARS = 40`; `extract_text(data) -> list[str]` (one string per page, `PdfReadError`/any pypdf exception → `PdfError`); `has_text_layer(pages) -> bool`. Only importer of `pypdf`. |
| `app/diet_plan/storage.py` | `is_pdf(data)`, `save_pdf(upload_dir, user_id, data) -> file_ref` (`plans/<user_id>/<uuid>.pdf`), `resolve_pdf`, `delete_pdf` — same shape as `meal_photo/storage.py`, separate folder. |
| `app/diet_plan/checklist.py` | `build_template(slots: list[ConfirmSlot]) -> dict` (assigns `slot_id = uuid hex` per slot), `instance_for(plan, date) -> ChecklistInstance` (unsaved), `ensure_instance(db, plan, date) -> ChecklistInstance` (select by `(plan_id, date)`, else add + flush). |
| `app/diet_plan/schemas.py` | `RestrictionKind` StrEnum; `ExtractedItemOut`, `ExtractedSlotOut`, `ExtractedTargetOut`, `ExtractedRestrictionOut` (each with `id`, `confidence`, `confidence_band`); `ExtractResponse(file_ref, source: Literal["text","scanned"], extraction_ms, meal_slots, targets, restrictions, warnings: list[str])`; `ConfirmSlot(name 1–120, time_hint: str \| None ≤ 40, items: list[str 1–120])`, `ConfirmTarget(name 1–60, value ≥ 0, unit ≤ 20)`, `ConfirmRestriction(text 1–200, kind)`, `ConfirmRequest(file_ref, meal_slots min 1, targets, restrictions)`; `DietPlanOut(id, source_file, confirmed, confirmed_at, restrictions, daily_targets, checklist_template)`. |
| `app/diet_plan/service.py` | `SCANNED_CONFIDENCE_FACTOR = 0.8`, `SCANNED_WARNING`; `async extract(data, gemini) -> (DietPlanExtraction, source)` decides text vs scanned and calls Gemini; `to_response(...)` assigns ids/bands and applies the scanned factor. |
| `app/diet_plan/router.py` | The three endpoints; placeholder `GET /` removed. Reuses `get_gemini_client` from `app/meal_photo/dependencies.py` (the "not configured" message becomes generic: "AI features are not configured on this server."). |
| `app/models/diet_plan.py` | Unchanged. `restrictions` JSONB holds `[{text, kind}]` objects (the model's `list[Any]` already allows it). No Alembic migration needed. |
| `app/config.py` | No new keys; `max_upload_bytes` and `gemini_timeout_seconds` are reused. |

Dependency added: `pypdf`.

Confidence bands reuse `app/meal_photo/confidence.py` (`confidence_band`). To avoid a diet_plan → meal_photo import, `confidence.py` moves to `app/common/confidence.py` with a re-export left in `meal_photo/confidence.py`.

### Frontend (`frontend/src/`)

| File | Contents |
|---|---|
| `api/client.ts` | Types `ExtractResponse`, `ExtractedSlot`, `ExtractedTarget`, `ExtractedRestriction`, `PlanConfirmRequest`, `DietPlanOut`; `extractDietPlan(file)` (multipart), `confirmDietPlan(payload)`, `getActiveDietPlan()`. |
| `plan/planReview.ts` | Pure state helpers: `initPlanReview(extraction)` → editable state where each row keeps `origin: {confidence, band} \| "user"`; `updateSlot`, `addSlot`, `removeSlot`, `addItem`, `updateItem`, `removeItem`, `updateTarget`, `addTarget`, `removeTarget`, `updateRestriction`, `addRestriction`, `removeRestriction`, `canConfirm(state)`, `toConfirmRequest(state, fileRef)`. Unit-tested without DOM. |
| `plan/DietPlanFlow.tsx` | `upload` → `review` → `activated`, mirrors `MealPhotoFlow`. |
| `screens/PlanUploadScreen.tsx` | File input + auto-extract + error state. |
| `screens/PlanReviewScreen.tsx` | Two-column layout (`.split`, stacks on narrow screens), `<iframe>` preview, three editable sections, scanned banner, Confirm. |
| `screens/PlanActivatedScreen.tsx` | "Your plan is active", slot count, Done. |
| `screens/HomeScreen.tsx` | Adds "Upload a diet plan"; shows "Active plan: N slots" when `getActiveDietPlan()` resolves (silent on 404). |
| `App.tsx` | `view: "home" \| "log-meal" \| "diet-plan"`. |

## Tests

| Test ID | Verifies | Type |
|---|---|---|
| WP5-T01 `test_extract_text_pages`, `test_has_text_layer_threshold`, `test_extract_text_rejects_garbage` | AC-3, AC-10 | pytest, tiny hand-built PDFs (one with a text stream, one blank page) |
| WP5-T02 `test_is_pdf_magic`, `test_resolve_pdf_rejects_traversal_and_other_user` | AC-1, AC-7 | pytest, tmp_path |
| WP5-T03 `test_extract_rejects_non_pdf_415`, `test_extract_rejects_oversize_413`, `test_extract_gemini_failure_503_and_file_removed`, `test_extract_without_api_key_503`, `test_extract_response_shape_and_bands` | AC-1, AC-2, AC-10 | pytest, fake Gemini, no DB |
| IT-04 `test_scanned_pdf_uses_multimodal_and_flags_lower_confidence`, `test_text_pdf_sends_text_not_bytes` | AC-3, AC-4 | pytest, fake Gemini records mime types |
| WP5-T07 `test_gemini_extract_diet_plan_parses_structured_response`, `test_gemini_extract_diet_plan_wraps_sdk_errors`, `test_gemini_extract_sends_text_or_pdf_part` | AC-11 | pytest, SDK call monkeypatched |
| UT-02 `test_instance_for_has_one_status_per_slot`, `test_ensure_instance_two_consecutive_dates_independent`, `test_ensure_instance_same_date_idempotent` | AC-8 | pytest + Postgres |
| IT-03 `test_extract_persists_nothing`, `test_confirm_stores_edited_rules_not_raw_extraction`, `test_confirm_builds_checklist_template`, `test_confirm_empty_slots_422`, `test_confirm_foreign_file_ref_404`, `test_active_returns_latest_confirmed_only_for_owner`, `test_active_404_when_none` | AC-5, AC-6, AC-7, AC-9 | pytest + Postgres, fake Gemini |
| SC-01 (existing parametrised suite) | new routes reject missing/invalid/expired tokens | pytest |
| WP5-T04 `planReview.test.ts`: init keeps confidences, edits replace values, add/remove rows, `canConfirm` false on empty/blank-name, `toConfirmRequest` sends edited values | AC-13, AC-14 | Vitest |
| WP5-T05 `PlanUploadScreen.test.tsx`: choosing a file calls `extractDietPlan` once; error renders inline | AC-12 | Vitest + RTL |
| WP5-T06 `PlanReviewScreen.test.tsx`: renders iframe + three sections, confidence badges, scanned banner, Confirm disabled with blank slot name, submits edited values only on tap | AC-13, AC-14 | Vitest + RTL |
| WP5-T08 `client.test.ts`: `extractDietPlan` posts `FormData` with bearer header | AC-12 | Vitest |
| Manual: real `GEMINI_API_KEY`, one text PDF and one scanned PDF, review, edit, confirm, check `diet_plans`; note `extraction_ms` | AC-2, AC-4, NFR-03 | recorded in Plane comment |

## Open questions

1. **What is "the active plan"?** `diet_plans` has `confirmed` but no `active` flag and NUTRI-9's schema is frozen. Assumption: the caller's most recently confirmed plan is active; older confirmed plans stay as history. No migration.
2. **Scanned-PDF detection threshold.** 40 non-whitespace characters on at least one page; a PDF with only a header text layer over scanned images would be treated as "text" and yield a thin extraction. Accepted for Phase 1 (FR-20 is Could); WP8's degraded PDFs will tell us whether to raise it.
3. **Lower-confidence flag for scanned results.** Multiply by 0.8 and add a warning, rather than forcing every band to "low", so a clearly-read scanned plan still shows useful bands. Constant in one place.
4. **Editing needs typing.** NFR-09 (tap-only) applies to meal flows; FR-22 "adjust target" requires text/number inputs on the plan review screen. Inputs are used deliberately here.
5. **Restrictions storage.** Stored as `[{text, kind}]` objects in the existing JSONB `restrictions` column rather than bare strings, so the checklist and later filtering know that "no dairy" is an allergy vs a preference. CONTEXT.md's `[String]` is honoured loosely (JSONB list).
6. **No key on the dev machine.** As in NUTRI-11: SDK wrapper tested with the call patched, endpoints with a fake. Live run recorded as deferred if no key is available.

Decisions 1–6 taken autonomously on 2026-09-22 (user asked for best-judgement decisions while away).

Found during implementation:

7. **Shared Gemini wrapper.** `GoogleGeminiClient` now has one `_structured(prompt, payload, mime_type, schema)` path used by both `identify_food` and `extract_diet_plan` (retry-once and error wrapping in one place); WP3-T03's fake was updated to the new `_generate` signature. `confidence.py` moved to `app/common/` with a re-export left in `meal_photo/`.
8. **Restriction kind tolerance.** Gemini may invent a `kind`; an unknown value becomes `other` rather than failing the whole extraction (test `test_gemini_extract_unknown_restriction_kind_becomes_other`).
9. **Manual walkthrough (2026-09-22).** API on 8010 against the migrated test DB with the fake Gemini injected (no key on this machine), Vite on 5173. Home shows "Upload a diet plan" → text PDF → review showed the PDF in the iframe beside two slots, two targets and two restrictions with High/Medium/Low badges → renamed Breakfast to "Morning meal", removed "1 banana", protein 110→120, added restriction "no fried food" (Avoid, "Added by you") → Confirm → "Your plan is active – 2 daily slots" → Home shows "Active plan: 2 daily slots". `diet_plans`: 1 row, `confirmed`, `source_file` under `plans/<user>/`, `user_id = created_by`, restrictions/targets/template hold the edited values; `checklist_instances`: 0 rows (generated per day by WP6). Scanned PDF → warning banner, `source = scanned`, every confidence ×0.8 (e.g. 95% → Medium 76%). Live Gemini extraction on real nutritionist PDFs remains to be exercised once a `GEMINI_API_KEY` is available (AI-03, PF-03 in WP8).
