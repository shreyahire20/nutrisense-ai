# AT-01 — Phase 1 acceptance record

> **Generated file.** Edit `backend/tests/acceptance_matrix.py` and run
> `uv run python scripts/write_acceptance.py`. A test asserts this document matches
> the matrix, so the two cannot disagree.

Requirements assessed: **33** — 29 met, 3 conditional, 1 not met.

## Verdict

**No Must-have requirement is unmet, so there is no blocker to Phase 1 acceptance.** Every Must-have functional requirement has passing evidence behind it.

One release-gate non-functional requirement is **not met**:

- **NFR-01** — Meal photo returns identification results within 5 s under normal load. Measured on 2026-12-08: median 6.0 s, worst 37.2 s, with 16 of 41 photos within 5 s. Gemini was busy (one further photo got a 503), and the API's own overhead is well under 1 s (PF-01).

The following are **conditional**: the application does its part, and something outside it qualifies the end-to-end result. They are neither passes nor failures, and each says why.

- **NFR-03** — Diet-plan PDF extraction completes within 20 s for a typical two-page text plan. Depends on Gemini's load. Over the same 15 plans: median 3.9 s, worst 14.2 s on 2026-12-07 (all within 20 s), but median 30.2 s, worst 56.8 s on 2026-09-22, when the API was degraded. The application contributes about 1 s. The test plans are one page, so a two-page plan is still unmeasured (evaluation/FINDINGS.md finding 4).

- **NFR-05** — Every AI-derived value carries a visible confidence indicator. The indicator is present on every AI-derived value and shown in the UI. Whether it predicts correctness is doubtful: wrong answers in the photo run were rated high, such as an omelette called a fried egg at 0.95 (evaluation/FINDINGS.md).

- **NFR-08** — Meal logged from photo upload to confirmed entry in ≤ 15 s. The interface takes 4 taps and a median 0.14 s across three browsers, leaving essentially the whole budget for the model, whose median is 6.0 s. But 6 of 41 photos took the model alone more than 15 s.

## Must-have functional requirements (CONTEXT.md §4.1)

| ID | Requirement | Status | Test IDs | Evidence | Notes |
|---|---|---|---|---|---|
| **FR-01** | Users create an account and log in | ✅ met | IT-01, ST-01 | `tests/test_auth_api.py`<br>`e2e/tests/st01-meal-photo-journey.spec.ts` |  |
| **FR-02** | New users complete a short quick-tap onboarding survey | ✅ met | IT-01, ST-01 | `tests/test_auth_api.py`<br>`e2e/tests/st01-meal-photo-journey.spec.ts` |  |
| **FR-03** | Signed session token issued on successful login | ✅ met | UT-03, IT-01 | `tests/test_auth_security.py`<br>`tests/test_auth_api.py` |  |
| **FR-04** | Requests with missing/invalid/expired tokens are rejected | ✅ met | UT-03, SC-01 | `tests/test_auth_security.py`<br>`tests/test_security_routes.py` |  |
| **FR-05** | User uploads a meal photo from camera or file picker | ✅ met | IT-02, ST-01 | `tests/test_meal_photo_api.py`<br>`e2e/tests/st01-meal-photo-journey.spec.ts` |  |
| **FR-06** | System identifies food items in the photo via a vision model | ✅ met | IT-02, ST-01, AI-01, AI-02 | `tests/test_meal_photo_api.py`<br>`tests/test_meal_photo_it02.py`<br>`evaluation/FINDINGS.md` | Measured on 2026-12-08: 96 of 104 labelled foods (92.3%) identified across 41 photos. The report sets no numeric target (evaluation/FINDINGS.md). |
| **FR-07** | System estimates portion size using a plate-size heuristic | ✅ met | UT-01, IT-02 | `tests/test_meal_photo_portion.py`<br>`tests/test_meal_photo_it02.py` |  |
| **FR-08** | Detected items and portions shown for confirmation before logging | ✅ met | IT-02, ST-01 | `tests/test_meal_photo_it02.py`<br>`e2e/tests/st01-meal-photo-journey.spec.ts` |  |
| **FR-09** | User can correct a misidentified item or adjust a portion via tap controls | ✅ met | IT-02, ST-01 | `tests/test_meal_photo_it02.py`<br>`e2e/tests/st01-meal-photo-journey.spec.ts` |  |
| **FR-10** | Nutrition values computed from a trusted food database, not invented by the AI | ✅ met | IT-02, UT-06, ST-01 | `tests/test_meal_photo_it02.py`<br>`tests/test_checklist_summary.py`<br>`e2e/tests/st01-meal-photo-journey.spec.ts` | Every stored item carries its food_db_ref or no nutrition at all; the dashboard only sums what was stored. |
| **FR-11** | Confirmed meal saved to meal history with timestamp | ✅ met | IT-02, IT-08, ST-01 | `tests/test_meal_photo_it02.py`<br>`tests/test_history_it08.py`<br>`e2e/tests/st01-meal-photo-journey.spec.ts` |  |
| **FR-18** | User uploads a diet-plan PDF from a nutritionist | ✅ met | IT-03, ST-02 | `tests/test_diet_plan_api.py`<br>`e2e/tests/st02-diet-plan-journey.spec.ts` |  |
| **FR-19** | System extracts structured targets and restrictions from PDF text | ✅ met | IT-03, AI-03 | `tests/test_diet_plan_it03.py`<br>`tests/test_diet_plan_pdf_text.py`<br>`evaluation/FINDINGS.md` | Measured on 15 labelled plans: 100% of meal slots and 100% of restrictions recovered, including every allergy (evaluation/FINDINGS.md). |
| **FR-21** | Extracted plan shown for side-by-side review before activation | ✅ met | IT-03, ST-02 | `tests/test_diet_plan_it03.py`<br>`e2e/tests/st02-diet-plan-journey.spec.ts` |  |
| **FR-22** | User can edit any extracted rule before confirming | ✅ met | IT-03, ST-02 | `tests/test_diet_plan_it03.py`<br>`e2e/tests/st02-diet-plan-journey.spec.ts` |  |
| **FR-23** | On confirmation, plan converted into a recurring daily checklist template | ✅ met | UT-02, IT-03, IT-06, ST-02 | `tests/test_diet_plan_checklist.py`<br>`tests/test_checklist_it06.py`<br>`e2e/tests/st02-diet-plan-journey.spec.ts` |  |
| **FR-24** | User taps to mark each checklist slot done for the day | ✅ met | IT-06, ST-02 | `tests/test_checklist_it06.py`<br>`e2e/tests/st02-diet-plan-journey.spec.ts` |  |
| **FR-25** | System asks a single quick-tap question at contextually relevant moments | ✅ met | UT-05, IT-07, ST-01 | `tests/test_quick_tap_it07.py`<br>`tests/test_quick_tap_catalogue.py`<br>`e2e/tests/st01-meal-photo-journey.spec.ts` | One question per triggering event. The `day_start` trigger is implemented in the API but not yet wired into the SPA (evaluation/usability/quick-tap-review.md). |

## Release-gate non-functional requirements (CONTEXT.md §9, AT-01)

| ID | Requirement | Status | Test IDs | Evidence | Notes |
|---|---|---|---|---|---|
| **NFR-01** | Meal photo returns identification results within 5 s under normal load | ❌ not met | PF-01, AI-01 | `tests/test_performance.py`<br>`evaluation/FINDINGS.md` | Measured on 2026-12-08: median 6.0 s, worst 37.2 s, with 16 of 41 photos within 5 s. Gemini was busy (one further photo got a 503), and the API's own overhead is well under 1 s (PF-01). |
| **NFR-02** | Confirmed meal logging completes within 1 s | ✅ met | PF-02 | `tests/test_performance.py` | Asserted as written; this budget is entirely the application's. |
| **NFR-03** | Diet-plan PDF extraction completes within 20 s for a typical two-page text plan | ⚠️ conditional | PF-03, AI-03 | `tests/test_performance.py`<br>`evaluation/FINDINGS.md` | Depends on Gemini's load. Over the same 15 plans: median 3.9 s, worst 14.2 s on 2026-12-07 (all within 20 s), but median 30.2 s, worst 56.8 s on 2026-09-22, when the API was degraded. The application contributes about 1 s. The test plans are one page, so a two-page plan is still unmeasured (evaluation/FINDINGS.md finding 4). |
| **NFR-04** | No meal or plan saved without explicit user confirmation | ✅ met | IT-02, IT-03, ST-02 | `tests/test_meal_photo_it02.py`<br>`tests/test_diet_plan_it03.py`<br>`e2e/tests/st02-diet-plan-journey.spec.ts` |  |
| **NFR-05** | Every AI-derived value carries a visible confidence indicator | ⚠️ conditional | UT-04, IT-03, AI-03 | `tests/test_meal_photo_confidence.py`<br>`tests/test_diet_plan_it03.py`<br>`evaluation/FINDINGS.md` | The indicator is present on every AI-derived value and shown in the UI. Whether it predicts correctness is doubtful: wrong answers in the photo run were rated high, such as an omelette called a fried egg at 0.95 (evaluation/FINDINGS.md). |
| **NFR-06** | All endpoints except login/signup require a valid session token | ✅ met | SC-01, IT-01 | `tests/test_security_routes.py`<br>`tests/test_deployment_config.py` | SC-01 is parametrised over the OpenAPI schema, so a route added later is covered without anyone remembering to add it. |
| **NFR-07** | Uploaded meal photos and PDFs encrypted at rest | ✅ met | SC-02 | `tests/test_storage_encryption.py`<br>`tests/test_deployment_config.py` | Encrypted with Fernet when a key is configured; the production stack refuses to start without one, and the local default warns at startup. |
| **NFR-08** | Meal logged from photo upload to confirmed entry in ≤ 15 s | ⚠️ conditional | US-01 | `e2e/tests/us01-timing.spec.ts`<br>`evaluation/FINDINGS.md` | The interface takes 4 taps and a median 0.14 s across three browsers, leaving essentially the whole budget for the model, whose median is 6.0 s. But 6 of 41 photos took the model alone more than 15 s. |
| **NFR-09** | Quick-tap questions never require typed input | ✅ met | UT-05, IT-07, US-02 | `tests/test_quick_tap_catalogue.py`<br>`tests/test_quick_tap_it07.py` | True by construction: a question is a prompt and a list of options, with nowhere to put typed input (evaluation/usability/quick-tap-review.md). |
| **NFR-10** | Errors are clear and human-readable | ✅ met | US-02 | `tests/test_error_messages.py` | All 16 user-facing error paths reviewed and pinned by tests. One gap recorded: there is no partial-failure message of the kind NFR-10's own example gives (evaluation/usability/error-messages.md). |
| **NFR-12** | Users can delete any uploaded photo/PDF and its derived data | ✅ met | IT-05 | `tests/test_deletion_it05.py` |  |
| **NFR-14** | Every logged meal and checklist confirmation records the acting user and a timestamp | ✅ met | IT-02, IT-03, IT-06 | `tests/test_schema.py`<br>`tests/test_meal_photo_it02.py`<br>`tests/test_checklist_it06.py` |  |

## Supporting non-functional requirements

| ID | Requirement | Status | Test IDs | Evidence | Notes |
|---|---|---|---|---|---|
| **NFR-11** | Vision and document-extraction integrations isolated behind service interfaces | ✅ met | — | `tests/test_components.py` | Asserted structurally: the vendor SDK is importable from one module only. |
| **NFR-13** | Database schema managed with versioned migrations | ✅ met | — | `tests/test_schema.py`<br>`tests/test_migrations.py` | Plus a single linear head, so a deployment's `upgrade head` is never ambiguous. |
| **NFR-15** | Works without feature loss in current Chrome, Firefox, Safari, Edge | ✅ met | ST-01, ST-02 | `e2e/tests/st01-meal-photo-journey.spec.ts`<br>`e2e/tests/st02-diet-plan-journey.spec.ts` | Chromium, Firefox and WebKit. Edge is covered as Chromium, the engine it ships. |

## Coverage

- Must-have FRs in this record: 18 of 18
- Release-gate NFRs in this record: 12 of 12

Requirements outside this record are the Could, Should and Won't items from CONTEXT.md §4.1 (FR-12, FR-20, FR-26–FR-28, FR-13–FR-17, FR-F1–FR-F4), which do not gate acceptance. FR-20, FR-26, FR-27 and FR-28 are nevertheless implemented and tested; see `docs/TEST-RECORD.md`.

## How to reproduce

```bash
cd backend && TEST_DATABASE_URL=... uv run pytest        # unit, integration, perf
cd backend && TEST_DATABASE_URL=... uv run pytest -m regression   # RG-01 smoke suite
cd frontend && npm test -- --run                          # component tests
cd e2e && npx playwright test                             # ST-01, ST-02, US-01
uv run --project backend python evaluation/run.py plans   # AI-03 (billed API calls)
```

Deliberately undated: the record is generated from the requirement matrix, which changes only when the requirements or their evidence do. Git records when it was last regenerated; the AI-03 evidence under `evaluation/results/` carries the date of the measurements it reports.
