# NUTRI-11 – WP3 Meal photo pipeline (Gemini)

**Plane:** https://app.plane.so/nutriai/browse/NUTRI-11/   **Branch:** nutri-11/meal-photo-pipeline   **Covers:** FR-05, FR-06, FR-07, FR-08, FR-09, FR-11, FR-12, NFR-01, NFR-04, NFR-05, NFR-08 (prepares FR-10, NFR-07, NFR-11)

## Goal

When this is done a signed-in user taps "Log a meal from a photo", picks a photo from the camera or the file picker, and within a few seconds sees the foods Gemini found on the plate — one editable row per distinct food, each with a visible confidence indicator and a suggested small/medium/large portion. High-confidence items are pre-selected; low-confidence items are shown but must be tapped in explicitly. The user can swap a mis-identified item for one of Gemini's alternative labels, change the portion with one tap, drop an item, and then tap **Confirm**. Only then is a `MealLog` with its `FoodItem`s written, timestamped, and shown back as logged. Nothing about the meal is persisted before that tap. Nutrition values are wired through a stable Nutrition Lookup interface so WP4 can plug USDA in without touching this flow.

## Scope

**In**
- Backend Meal Photo Service (`backend/app/meal_photo/`): `POST /api/v1/meal_photo/analyze` (multipart photo → stored photo + detections) and `POST /api/v1/meal_photo/confirm` (user-reviewed items → confirmed `MealLog`).
- Gemini integration (`backend/app/integrations/gemini.py`): real `google-genai` implementation of `GeminiClient.identify_food` using structured JSON output; only the Meal Photo Service calls it (CONTEXT.md §7). Configurable model and timeout.
- Plate-size portion heuristic (`backend/app/meal_photo/portion.py`): `small` / `medium` / `large` with multipliers 0.75 / 1.0 / 1.5 of a standard serving; the scaling function UT-01 tests.
- Confidence handling (`backend/app/meal_photo/confidence.py`): threshold 0.6; `selected` flag computed server-side so the client never has to guess (UT-04).
- Nutrition Lookup **interface** (`backend/app/nutrition_lookup/service.py`): `NutritionLookup` protocol + `NoopNutritionLookup`; confirm computes per-item and total nutrition whenever the lookup returns a record (FR-10 plumbing only).
- Photo storage under `UPLOAD_DIR/meals/<user_id>/<uuid>.<ext>`, validated by magic bytes (JPEG/PNG/WebP), max 10 MB. Owner check on confirm (SC-01 "other user's identifier").
- Frontend: `UploadScreen` (camera/file input, preview, auto-analyse), `ReviewScreen` (per-item confidence badge, S/M/L segmented control, alternative-label chips, include/exclude, remove, Confirm), `LoggedScreen` (timestamp + totals), Home button to start the flow. All tap-only (NFR-09).

**Out (deferred, with ID)**
- USDA FoodData Central calls, real nutrition values, `food_db_ref` population → NUTRI-12 (WP4, FR-10). This WP ships the interface and a no-op implementation; confirmed items carry `nutrition = null` until WP4.
- Meal history list / search (FR-27) and dashboard (FR-28) → NUTRI-14 (WP6). This WP returns the logged meal in the confirm response and stores it so WP6 can list it.
- Post-meal quick-tap question (FR-25) → NUTRI-14 (WP6).
- Encrypted object storage (NFR-07) → NUTRI-17 (WP9). Photos go to the local `UPLOAD_DIR` volume as decided in NUTRI-9; the storage path is isolated in one module so WP9 swaps it.
- Serving stored photos back to the SPA (`GET …/images/{id}`) → NUTRI-14 with history; the review screen previews the local file.
- Deleting a photo and its derived data (NFR-12) → NUTRI-15 / IT-05.
- Labelled-image accuracy evaluation (AI-01, AI-02) and timed runs (PF-01, US-01) → NUTRI-16 (WP8).
- Free-text correction of a label. FR-09 is tap-only: correction means choosing one of Gemini's alternatives or removing the item; typed search arrives with the USDA search in NUTRI-12.

## Acceptance criteria

- [x] AC-1 (FR-05) `POST /api/v1/meal_photo/analyze` accepts `multipart/form-data` with field `file` of type JPEG, PNG or WebP up to 10 MB, stores it under `UPLOAD_DIR/meals/<user_id>/`, and forwards the bytes to Gemini in the same request. A file that is not one of those image types → `415` with a human-readable message; over 10 MB → `413`; no file → `422`.
- [x] AC-2 (FR-06, FR-12, NFR-05) The analyze response is `{image_ref, analysis_ms, items: [...]}` where each item has `id` (client-side handle), `label`, `confidence` (0–1), `portion_size` (`small|medium|large`, Gemini's plate-proportion suggestion), `alternatives` (0–3 other labels), and `selected`. A plate with several distinct foods yields one item per food.
- [x] AC-3 (FR-06, NFR-05 — UT-04) `selected` is `true` iff `confidence >= 0.6`. Low-confidence items are still returned (never dropped, never auto-accepted). The threshold lives in one constant.
- [x] AC-4 (FR-07 — UT-01) `portion.scale(base_nutrition, size)` multiplies calories, protein, carbs and fat by 0.75 / 1.0 / 1.5 for small / medium / large, rounds to one decimal, rejects any other size or negative base values with `ValueError`, and maps a zero base to zero.
- [x] AC-5 (FR-08, NFR-04 — IT-02) Analyze writes **no** `meal_logs` or `food_items` rows. After analyze, the tables are unchanged; only the photo file exists.
- [x] AC-6 (FR-08, FR-09, FR-11, NFR-04 — IT-02) `POST /api/v1/meal_photo/confirm` with `{image_ref, items: [{label, confidence, portion_size}], logged_at?}` creates exactly one `meal_logs` row (`status = confirmed`, `source = photo`, `image_ref`, `logged_at` = given or now, `confirmed_at = now`, `user_id = created_by =` caller) and one `food_items` row per submitted item with the submitted (i.e. corrected) `label`, `confidence`, `portion = {size, multiplier}`, and `nutrition`/`food_db_ref` from the Nutrition Lookup (null with the no-op lookup). Items the user deselected or removed are simply not submitted and are not stored. Response `201` with the meal (`id`, `logged_at`, `total_nutrition`, `items`). An empty `items` list → `422` ("Select at least one item").
- [x] AC-7 (SC-01) Confirm with an `image_ref` that does not belong to the caller (another user's folder, a path outside `meals/`, or a file that does not exist) → `404`; nothing is written.
- [x] AC-8 (NFR-01, NFR-10) Gemini is called with a request timeout (`GEMINI_TIMEOUT_SECONDS`, default 20). A timeout, SDK error or unparseable response → `503` with the message "We couldn't analyse this photo right now. Please try again." and the photo file is removed. `analysis_ms` in the success response records the Gemini round-trip for PF-01. When `GEMINI_API_KEY` is unset the endpoint returns `503` "Photo analysis is not configured" rather than crashing at startup.
- [x] AC-9 (NFR-11) `identify_food` is the only place `google.genai` is imported; the router depends on `GeminiClient` via a FastAPI dependency (`get_gemini_client`) that tests override with a fake. Nutrition is obtained only via `NutritionLookup` (`get_nutrition_lookup`).
- [x] AC-10 (FR-05, FR-08, NFR-09) The SPA: Home shows "Log a meal from a photo"; the upload screen has a single `<input type="file" accept="image/*" capture="environment">` behind a large tap target, shows a preview, and calls analyze as soon as a file is chosen (no extra tap). While waiting it shows "Looking at your plate…"; an `ApiError` is shown inline with a "Try another photo" action.
- [x] AC-11 (FR-08, FR-09, NFR-05, NFR-09 — WP3-T04) The review screen lists every returned item with a confidence badge (`High ≥ 0.8`, `Medium ≥ 0.6`, `Low < 0.6`, plus the percentage), a checked/unchecked include control initialised from `selected`, a small/medium/large segmented tap control initialised from `portion_size`, alternative-label chips that replace the label when tapped, and a "Remove" action. There is no text input on the screen. Low-confidence items render an explicit "Low confidence – tap to include" hint.
- [x] AC-12 (FR-08, FR-11 — WP3-T05) "Confirm meal" is disabled until at least one item is included; tapping it sends only the included items with their current label and portion to confirm, then shows the logged screen with the time and a "Log another" / "Done" action. Nothing is sent before the tap.

## Design

### Backend

| File | Contents |
|---|---|
| `app/integrations/gemini.py` | Keep the `GeminiClient` Protocol. Add `DetectedFood(label, confidence, portion_size, alternatives)` (Pydantic, also the Gemini `response_schema`), `FoodIdentification(items: list[DetectedFood])`, `GeminiError`, and `GoogleGeminiClient(api_key, model, timeout_seconds)` whose `identify_food` calls `client.aio.models.generate_content` with `Part.from_bytes(image, mime_type)`, `response_mime_type="application/json"`, `response_schema=FoodIdentification`, and a fixed prompt asking for one entry per distinct food, a 0–1 confidence, a plate-proportion portion size and up to three alternative labels. Any exception → `GeminiError`. `extract_diet_plan` stays a stub raising `NotImplementedError` (WP5). |
| `app/meal_photo/confidence.py` | `CONFIDENCE_THRESHOLD = 0.6`; `is_selected(confidence) -> bool`; `confidence_band(confidence) -> "high"|"medium"|"low"`. |
| `app/meal_photo/portion.py` | `PortionSize` StrEnum; `MULTIPLIERS = {small: 0.75, medium: 1.0, large: 1.5}`; `Nutrition` TypedDict/Pydantic `{calories, protein_g, carbs_g, fat_g}`; `scale(base, size) -> Nutrition`; `sum_nutrition(items) -> Nutrition | None`. |
| `app/meal_photo/storage.py` | `save_photo(upload_dir, user_id, data, mime) -> image_ref` (relative path `meals/<user_id>/<uuid>.<ext>`), `resolve_photo(upload_dir, user_id, image_ref) -> Path | None` (rejects traversal and other users' folders), `delete_photo`. `sniff_mime(data) -> str | None` by magic bytes. One module so WP9 swaps the backend. |
| `app/meal_photo/schemas.py` | `AnalyzedItem`, `AnalyzeResponse`, `ConfirmItem(label: str (1–120), confidence: float 0–1 \| None, portion_size: PortionSize)`, `ConfirmRequest(image_ref, items: min 1, logged_at: datetime \| None)`, `FoodItemOut`, `MealLogOut`. |
| `app/meal_photo/dependencies.py` | `get_gemini_client(settings) -> GeminiClient` (`503` when no key), `get_nutrition_lookup() -> NutritionLookup`. |
| `app/meal_photo/router.py` | The two endpoints; placeholder `GET /` removed. |
| `app/nutrition_lookup/service.py` | `FoodRecord(food_db_ref: str, label: str, nutrition: Nutrition)` (per medium serving); `NutritionLookup` Protocol `async lookup(label) -> FoodRecord \| None`; `NoopNutritionLookup`. |
| `app/config.py` | `gemini_model: str = "gemini-2.5-flash"`, `gemini_timeout_seconds: float = 20`, `max_upload_bytes: int = 10 MiB`. `.env.example` documents `GEMINI_MODEL`. |

Dependencies added: `google-genai`, `python-multipart` (FastAPI form uploads).

No Alembic migration: `meal_logs` / `food_items` from NUTRI-9 already hold every field used. `MealStatus.pending` remains unused by this flow (analyze is stateless by design — see open question 1).

### Frontend (`frontend/src/`)

| File | Contents |
|---|---|
| `api/client.ts` | Types `AnalyzedItem`, `AnalyzeResponse`, `ConfirmRequest`, `MealLogOut`; `analyzeMealPhoto(file)` (multipart — `request()` must not set `Content-Type` for `FormData` bodies), `confirmMeal(payload)`. |
| `meal/ReviewItem.ts` | Pure reducer helpers for the review state: `initReview(items)`, `toggleInclude`, `setPortion`, `chooseAlternative`, `removeItem`, `toConfirmItems` (unit-tested, no DOM). |
| `screens/UploadScreen.tsx` | File input + preview + auto-analyse + error state. |
| `screens/ReviewScreen.tsx` | Item rows, `ConfidenceBadge`, `PortionControl`, Confirm. |
| `screens/LoggedScreen.tsx` | "Meal logged at HH:MM", totals if present, "Log another", "Done". |
| `screens/HomeScreen.tsx` | Adds the "Log a meal from a photo" button. |
| `App.tsx` | Local `view` state: `home` → `log-meal` (Upload → Review → Logged flow in `MealPhotoFlow.tsx`). |

## Tests

| Test ID | Verifies | Type |
|---|---|---|
| UT-01 `test_scale_small_medium_large`, `test_scale_zero_base`, `test_scale_rejects_invalid_size`, `test_scale_rejects_negative`, `test_sum_nutrition` | AC-4 | pytest, no DB |
| UT-04 `test_high_confidence_selected`, `test_low_confidence_not_selected`, `test_threshold_boundary`, `test_analyze_marks_selected_from_confidence` | AC-3 | pytest, no DB / fake Gemini |
| WP3-T01 `test_sniff_mime_*`, `test_resolve_photo_rejects_traversal_and_other_user` | AC-1, AC-7 | pytest, tmp_path |
| WP3-T02 `test_analyze_rejects_non_image_415`, `test_analyze_rejects_oversize_413`, `test_analyze_gemini_failure_503_and_photo_removed`, `test_analyze_without_api_key_503` | AC-1, AC-8 | pytest, fake Gemini, no DB (router with overridden `get_current_user`) |
| WP3-T03 `test_gemini_client_parses_structured_response`, `test_gemini_client_wraps_sdk_errors` | AC-9 | pytest, SDK call monkeypatched |
| IT-02 `test_analyze_persists_nothing`, `test_confirm_stores_only_submitted_items_with_portion`, `test_confirm_uses_nutrition_lookup_and_totals`, `test_confirm_empty_items_422`, `test_confirm_foreign_image_ref_404`, `test_confirm_missing_photo_404` | AC-5, AC-6, AC-7 | pytest + Postgres (`TEST_DATABASE_URL`, skipped when unset), fake Gemini + fake lookup |
| SC-01 (existing parametrised suite) | new routes reject missing/invalid/expired tokens automatically | pytest |
| WP3-T04 `ReviewItem.test.ts`: init from `selected`, toggle, portion, alternative replaces label, remove, `toConfirmItems` excludes unselected | AC-11, AC-12 | Vitest |
| WP3-T05 `ReviewScreen.test.tsx`: renders badge text, low-confidence hint, no text inputs, Confirm disabled until an item included, submits only included items | AC-11, AC-12 | Vitest + RTL |
| WP3-T06 `UploadScreen.test.tsx`: choosing a file calls `analyzeMealPhoto` once; error renders inline | AC-10 | Vitest + RTL |
| WP3-T07 `client.test.ts`: `analyzeMealPhoto` posts `FormData` without a JSON content type and with the bearer header | AC-10 | Vitest |
| Manual: `docker compose up` with a real `GEMINI_API_KEY`, photograph a plate, correct, confirm, check `meal_logs`/`food_items` | AC-2, AC-12, NFR-08 | recorded in Plane comment (deferred if no key available) |

## Open questions

1. **Stateless analyze vs pending `MealLog`.** NUTRI-9 gave `MealLog` a `pending` status. IT-02 says "nothing before confirmation" and NFR-04 says no meal saved without confirmation, so analyze stores only the photo file and returns detections; confirm creates the row directly as `confirmed`. `pending` stays available for a future draft feature. Decided: stateless.
2. **Portion multipliers.** CONTEXT.md defines the heuristic as S/M/L "instead of exact grams" but gives no numbers. Assumption: 0.75 / 1.0 / 1.5 × a standard serving, stored on each item as `{size, multiplier}` so history can show what was assumed. WP4 attaches the standard serving from USDA.
3. **Confidence threshold 0.6** and badge bands (0.8 / 0.6). Assumption; single constants, adjustable after AI-01 in WP8.
4. **Model.** `gemini-2.5-flash` by default (multimodal, structured output, low latency for NFR-01); configurable via `GEMINI_MODEL`.
5. **Correction is tap-only in WP3.** Alternatives come from Gemini in the same call (no extra latency, NFR-08). Typed/search correction arrives with USDA search in NUTRI-12.
6. **No key on the dev machine.** Live Gemini can't be exercised here; the SDK wrapper is tested with the SDK call patched, and the endpoint with a fake client. Recorded as deferred manual verification in the Plane comment.

Decisions 1–6 taken autonomously on 2026-09-21 (user asked for best-judgement decisions while away).

Found during implementation:

7. **pytest-asyncio** added (auto mode) for the async Gemini wrapper tests; WP1's `test_gemini_integration_is_protocol_only` was rewritten as `test_gemini_integration_is_isolated` (the SDK is imported only in `app/integrations/gemini.py`) because WP3 is the package that was allowed to add the network code.
8. **Manual walkthrough (2026-09-21).** API on 8010 against the migrated test DB with the fake Gemini/lookup injected (no key on this machine), Vite on 5173. Sign up → survey → "Log a meal from a photo" → PNG upload → review showed 3 items (High 92% / Medium 60% / Low 35%, the low one unselected with the hint) → chicken set to Large, tofu corrected to "paneer" via chip, rice removed → Confirm → "Meal logged" with 248 kcal total. `meal_logs`: 1 row, `confirmed`, `photo`, `image_ref` under `meals/<user>/`, `user_id = created_by`; `food_items`: `grilled chicken` (large ×1.5, `fdc:171077`, scaled nutrition) and `paneer` (small ×0.75, no nutrition). Live Gemini remains to be exercised once a `GEMINI_API_KEY` is available (AI-01 in WP8).
9. **Live Gemini check (2026-09-21, follow-up branch `nutri-11/gemini-model-fix`).** With a real key, `gemini-2.5-flash` returned 404 "no longer available to new users". Measured on a 640 px 12-food photo: `gemini-3.6-flash` / `3.8-flash` thought past the 20 s timeout or answered 503 "high demand"; `gemini-3.5-flash` + `thinking_level=minimal` answered once in 5.2 s, then 503/429; `gemini-flash-lite-latest` answered 3/3 in 3.4–13.4 s with 12–15 items. Default is now `gemini-flash-lite-latest`, `GEMINI_THINKING_LEVEL` is a new optional setting for full 3.x models, timeout default 30 s, and the wrapper retries once on 429/503/504 (TR-03). Through the real endpoint: `analysis_ms = 9230`, 12 items with alternatives; confirm of two corrected items stored one `confirmed` meal. NFR-01's 5 s target is not consistently met by any model today – flagged for PF-01 in WP8.
