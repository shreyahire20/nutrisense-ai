# Phase 1 test record

Produced by **NUTRI-15 (WP7)**; satisfies AC-11 of `specs/NUTRI-15.md`. Every test case in
`CONTEXT.md` §9 appears below exactly once, with the test that runs it or the work package that
owns it. Update this table whenever a §9 case gains or changes its implementation.

## Latest run: 7–8 December 2026

| Suite | Result |
|---|---|
| Backend (`pytest`) | 514 passed, including 190 in RG-01 and 4 performance tests |
| Evaluation harness | 48 passed |
| Frontend (`vitest`) | 173 passed; lint, type check and build clean |
| E2E, Chromium | 5 of 5 passed |
| E2E, WebKit | 5 of 5 passed |
| E2E, Firefox | Not re-run: the test browser would not start on this PC. Last recorded pass: September 2026 |
| AI-03, live Gemini | 15 of 15 plans passed; median 3.9 s, worst 14.2 s |
| AI-01, AI-02, live Gemini | 41 of 42 photos analysed (one Gemini 503); 96 of 104 foods identified (92.3%); median 6.0 s |

## How to run

```bash
# Unit + integration + performance (needs a Postgres for the DB-backed tests)
cd backend && TEST_DATABASE_URL="postgresql+psycopg://test:test@localhost:5439/nutriai_test" uv run pytest

# RG-01: the Must-have smoke suite on its own
cd backend && TEST_DATABASE_URL=... uv run pytest -m regression

# PF-01–PF-03 on their own
cd backend && TEST_DATABASE_URL=... uv run pytest -m performance

# Frontend component tests
cd frontend && npm test -- --run

# ST-01/ST-02 across Chromium, Firefox and WebKit (NFR-15); starts its own API and SPA
cd e2e && npx playwright test
```

The E2E run needs a `nutriai_e2e` database on the same server; it drops and re-migrates the
schema itself on every run.

## Test-case traceability (CONTEXT.md §9)

| ID | Type | Requirements | Implemented by | Status |
|---|---|---|---|---|
| UT-01 | Unit | FR-07, FR-10 | `backend/tests/test_meal_photo_portion.py` | Passing |
| UT-02 | Unit | FR-23, FR-24 | `backend/tests/test_diet_plan_checklist.py`, `test_checklist_it06.py` | Passing |
| UT-03 | Unit | FR-03, FR-04 | `backend/tests/test_auth_security.py` | Passing |
| UT-04 | Unit | FR-06, NFR-05 | `backend/tests/test_meal_photo_confidence.py` | Passing |
| UT-05 | Unit | FR-25, NFR-09 | `backend/tests/test_quick_tap_catalogue.py` | Passing |
| UT-06 | Unit | FR-28 | `backend/tests/test_checklist_summary.py` | Passing |
| IT-01 | Integration | FR-01–FR-04, NFR-06 | `backend/tests/test_auth_api.py` | Passing |
| IT-02 | Integration | FR-05–FR-11, NFR-04 | `backend/tests/test_meal_photo_it02.py` | Passing |
| IT-03 | Integration | FR-18–FR-23, NFR-04 | `backend/tests/test_diet_plan_it03.py` | Passing |
| IT-04 | Integration | FR-20 | `backend/tests/test_diet_plan_pdf_text.py`, `test_gemini_extract_plan.py` | Passing |
| IT-05 | Integration | NFR-12 | `backend/tests/test_deletion_it05.py` | Passing |
| IT-06 | Integration | FR-23, FR-24, NFR-14 | `backend/tests/test_checklist_it06.py` | Passing |
| IT-07 | Integration | FR-25, FR-26, NFR-09 | `backend/tests/test_quick_tap_it07.py` | Passing |
| IT-08 | Integration | FR-27, FR-28 | `backend/tests/test_history_it08.py` | Passing |
| ST-01 | System / E2E | FR-01–FR-11 | `e2e/tests/st01-meal-photo-journey.spec.ts` | Passing on Chromium, Firefox, WebKit |
| ST-02 | System / E2E | FR-18–FR-24 | `e2e/tests/st02-diet-plan-journey.spec.ts` | Passing on Chromium, Firefox, WebKit |
| PF-01 | Performance | NFR-01 | `backend/tests/test_performance.py::test_pf01_photo_analysis_api_overhead` | Passing (API overhead; see note 1) |
| PF-02 | Performance | NFR-02 | `backend/tests/test_performance.py::test_pf02_confirmed_logging_within_one_second` | Passing (requirement asserted directly) |
| PF-03 | Performance | NFR-03 | `backend/tests/test_performance.py::test_pf03_two_page_plan_extraction_api_overhead` | Passing (API overhead; see note 1) |
| SC-01 | Security | NFR-06 | `backend/tests/test_security_routes.py` | Passing (parametrised over the OpenAPI schema, so new routes are covered automatically) |
| SC-02 | Security / Privacy | NFR-07 | `backend/tests/test_storage_encryption.py` | Passing |
| RG-01 | Regression | All Must FRs | `pytest -m regression` | Passing |
| AI-01 | AI accuracy | FR-06 | `evaluation/run.py meals` | Run: 92.3% of foods identified (no numeric target was set) |
| AI-02 | AI robustness | FR-06, FR-12, NFR-05 | `evaluation/run.py meals` | **Partly met**: 94.3% on mixed plates, but some wrong answers were rated high confidence |
| AI-03 | AI robustness | FR-19–FR-22 | `evaluation/run.py plans` | Passing (15 of 15) |
| US-01 | Usability | NFR-08 | `e2e/tests/us01-timing.spec.ts` | Passing for the interface (4 taps); the model is stubbed |
| US-02 | Usability | NFR-09, NFR-10 | `evaluation/usability/`, `backend/tests/test_error_messages.py` | Passing |
| AT-01 | Acceptance | All Must FRs | `backend/tests/test_acceptance_at01.py`, `docs/ACCEPTANCE.md` | Passing: no Must-have unmet, FR-06 conditional |

### Notes

1. **PF-01 and PF-03 measure the API's own cost**, with Gemini stubbed. NFR-01 ("≤ 5 s") and
   NFR-03 ("≤ 20 s") include a third-party round trip whose latency the project does not
   control; those end-to-end figures are measured against the live API in WP8, where the
   labelled test set makes repeated real calls meaningful. PF-02 is different: confirmed
   logging is wholly ours, so its 1 s budget is asserted as NFR-02 states it.
2. **Microsoft Edge (NFR-15)** is covered as Chromium, the engine Edge ships. A separate Edge
   binary is not installed in this environment; this is recorded as an assumption rather than
   as coverage.

## Non-functional requirement coverage

| NFR | Verified by |
|---|---|
| NFR-01 Performance (identification) | PF-01 (API overhead); AI-01 (end to end): median 6.0 s, **not met** |
| NFR-02 Performance (confirmed logging ≤ 1 s) | PF-02 |
| NFR-03 Performance (PDF extraction) | PF-03 (API overhead); AI-03 (end to end, one-page plans) |
| NFR-04 Nothing saved without confirmation | IT-02, IT-03, ST-02b |
| NFR-05 Confidence visible on AI-derived values | UT-04, IT-02, IT-03, ST-01 |
| NFR-06 Protected endpoints need a token | SC-01, IT-01 |
| NFR-07 Uploads encrypted at rest | SC-02 |
| NFR-08 Photo → confirmed meal ≤ 15 s | US-01 (interface time) |
| NFR-09 Quick-tap never requires typing | UT-05, IT-07, ST-01 |
| NFR-10 Clear, human-readable errors | Frontend tests per screen; US-02 |
| NFR-11 AI integrations behind their own interfaces | `backend/tests/test_components.py` |
| NFR-12 Deletion of uploads and derived data | IT-05 |
| NFR-13 Versioned migrations | `backend/tests/test_schema.py` (`alembic check`) |
| NFR-14 Acting user and timestamp recorded | IT-02, IT-03, IT-06 |
| NFR-15 Works on Chrome, Firefox, Safari, Edge | ST-01, ST-02 on three engines (note 2) |
