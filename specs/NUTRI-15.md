# NUTRI-15 – WP7 – System testing & hardening

**Plane:** https://app.plane.so/browse/NUTRI-15/   **Branch:** nutri-15/system-testing-hardening
**Covers:** NFR-01 – NFR-15; executes CONTEXT.md §9 (UT-01–UT-04, IT-01–IT-05, ST-01, ST-02,
PF-01–PF-03, SC-01, SC-02, RG-01)

## Goal

The report's test plan exists as runnable, named tests rather than as a table. Every test case in
CONTEXT.md §9 either has a test carrying its ID, or is explicitly recorded as deferred with a
reason. Two gaps in the product that the plan exposes get closed in this work package: a user can
delete an upload and everything derived from it (NFR-12), and uploads are encrypted at rest
rather than written as plain files (NFR-07). The Must-have journeys run end to end in a real
browser, on each of the four supported engines.

## Scope

**In:**
- Deletion of an upload and its derived data — the endpoints plus IT-05 (NFR-12).
- Encryption at rest for stored photos and PDFs, plus SC-02 verifying the stored bytes are not
  the plaintext upload (NFR-07).
- Performance tests PF-01–PF-03 measuring the API's own budget with external calls stubbed.
- End-to-end ST-01 and ST-02 through a real browser against a real API and database, with
  Gemini and USDA stubbed, run on Chromium, Firefox and WebKit (NFR-15).
- RG-01: a `regression` marker selecting the Must-have flows so the smoke suite is one command.
- A traceability record mapping every §9 test ID to the test that runs it.

**Out (deferred, with reason):**
- AI accuracy AI-01–AI-03 and usability US-01/US-02 — they are NUTRI-16's subject (WP8).
- AT-01 final acceptance — NUTRI-17 (WP9), on the release candidate.
- Real-network latency for NFR-01/NFR-03: PF-01 and PF-03 measure the API's own overhead with
  the model stubbed. End-to-end latency against the live Gemini API is measured in WP8, where
  the labelled test set makes repeated real calls meaningful.
- Microsoft Edge is covered as Chromium, the engine it ships; a separate Edge binary is not
  installed in this environment. Recorded as an assumption, not as coverage.

## Acceptance criteria

- [x] AC-1 (NFR-12) `DELETE /api/v1/meal_photo/meals/{id}` removes the meal, its food items and
      its stored photo; the meal no longer appears in history and the file is gone from storage.
- [x] AC-2 (NFR-12) `DELETE /api/v1/diet_plan/plans/{id}` removes the plan, its checklist
      instances and its stored PDF; the plan is no longer the active plan.
- [x] AC-3 (NFR-12, SC-01) Deleting something owned by another user returns 404 and deletes
      nothing.
- [x] AC-4 (IT-05) A test drives upload → confirm → delete and asserts the upload and every
      derived row are gone, through the API and in the database.
- [x] AC-5 (NFR-07) Photos and PDFs are encrypted before being written; the bytes on disk do not
      contain the plaintext upload, and reading back through the storage module returns it
      unchanged.
- [x] AC-6 (SC-02) A test inspects stored files and asserts the ciphertext property of AC-5, and
      that the encryption key comes from configuration rather than a constant in the source.
- [x] AC-7 (PF-01, PF-02, PF-03) Timed tests assert the API's own budget with externals stubbed:
      analyze ≤ 1 s of API overhead, confirm-and-log ≤ 1 s end to end (NFR-02, the one budget
      that is wholly ours), diet-plan extraction ≤ 2 s of API overhead on a two-page text plan.
- [x] AC-8 (ST-01, NFR-15) A browser test signs up, completes onboarding, uploads a photo,
      corrects an item, confirms, and finds the meal in history — passing on Chromium, Firefox
      and WebKit.
- [x] AC-9 (ST-02, NFR-15) A browser test uploads a diet plan, edits a rule, confirms, ticks
      today's slot, reloads, and sees the tick persist — on the same three engines.
- [x] AC-10 (RG-01) `pytest -m regression` runs the Must-have flows as a smoke suite and passes.
- [x] AC-11 Every CONTEXT.md §9 test ID is either implemented and named in the traceability
      record, or listed there as deferred with the work package that owns it.

## Design

### Deletion (NFR-12)

`MealLog.items` already cascades; `ChecklistInstance` cascades from `DietPlan`. The endpoints add
the file side and the ownership check, both currently missing:

- `DELETE /api/v1/meal_photo/meals/{meal_id}` — load the meal scoped to `user_id`, delete the
  photo via `meal_photo.storage.delete_photo`, delete the row (items cascade). 404 when it is
  not the caller's.
- `DELETE /api/v1/diet_plan/plans/{plan_id}` — same shape, using `diet_plan.storage.delete_pdf`;
  checklist instances cascade.
- Quick-tap responses referencing a deleted meal are deleted with it: `linked_entity_id` is a
  loose reference with no FK, so it is cleaned up explicitly rather than left dangling.

### Encryption at rest (NFR-07)

A new `app/common/crypto.py` wraps authenticated symmetric encryption behind two functions,
`encrypt(bytes) -> bytes` and `decrypt(bytes) -> bytes`, keyed by a new required-in-production
`UPLOAD_ENCRYPTION_KEY` setting. Both storage modules encrypt on write and decrypt on read, so
nothing above them changes. Keeping it in one module preserves NFR-11: WP9 can swap local files
for an object store whose platform does the encryption, and delete this module.

When the key is unset the app runs with encryption off and logs a warning — development
convenience that SC-02 asserts is *not* the case when the key is configured.

### Performance (PF-01–PF-03)

`tests/test_performance.py`, marked `performance`, times the API handler with the Gemini/USDA
fakes already used by IT-02/IT-03. The marker selects them (`pytest -m performance`) but does
not exclude them: they run in about a second, and having them in every run is the evidence WP7
is meant to produce. This measures what the project controls. The budgets in AC-7
are deliberately stated as API overhead, not as NFR-01/NFR-03 themselves, because those two
include a third-party round trip that WP8 measures against the real API.

### End-to-end (ST-01, ST-02, NFR-15)

Playwright drives a real Chromium, Firefox and WebKit against `uvicorn` plus the built SPA, with
`app.dependency_overrides` supplying the Gemini and USDA fakes and a dedicated test database.
Lives in `e2e/`, run with `npx playwright test`, excluded from the pytest suite so the everyday
loop stays fast. The traceability record AC-11 asks for is `docs/TEST-RECORD.md`.

### Regression (RG-01)

A pytest marker, `regression`, on the tests that cover a Must-have flow end to end: IT-01
(auth), IT-02 (meal pipeline), IT-03 (plan → checklist), IT-05 (deletion), IT-06 (checklist
tick). `pytest -m regression` is the post-fix smoke suite the report's exit criterion asks for.

## Tests

| Test ID | Verifies | Where |
|---|---|---|
| UT-01 – UT-06 | Existing unit tests, unchanged | `tests/test_meal_photo_portion.py`, `test_diet_plan_checklist.py`, `test_auth_security.py`, `test_meal_photo_confidence.py`, `test_quick_tap_catalogue.py`, `test_checklist_summary.py` |
| IT-01 – IT-04, IT-06 – IT-08 | Existing integration tests, unchanged | `tests/test_*_it0*.py` |
| IT-05 | AC-1 – AC-4 (NFR-12) | `tests/test_deletion_it05.py` (new) |
| SC-01 | Existing, parametrised over OpenAPI | `tests/test_security_routes.py` |
| SC-02 | AC-5, AC-6 (NFR-07) | `tests/test_storage_encryption.py` (new) |
| PF-01 – PF-03 | AC-7 | `tests/test_performance.py` (new) |
| ST-01, ST-02 | AC-8, AC-9 (NFR-15) | `e2e/` (new) |
| RG-01 | AC-10 | `pytest -m regression` |
| AT-01 | Deferred to NUTRI-17 (WP9) | – |
| AI-01 – AI-03, US-01, US-02 | Deferred to NUTRI-16 (WP8) | – |

## Open questions

Resolved as assumptions, since the ticket was queued for unattended execution:

1. **Encryption algorithm?** Fernet (AES-128-CBC + HMAC) from `cryptography` — authenticated,
   standard, and one dependency the project can justify in the report.
2. **Does deleting a meal delete its quick-tap answers?** Yes. "Derived data" in NFR-12 covers
   anything the upload caused to exist.
3. **Edge?** Covered as Chromium (see Scope, Out).
4. **Where do PF budgets come from?** NFR-02 is quoted directly; PF-01/PF-03 budgets are
   API-overhead figures chosen so the test fails if the handler regresses, not restatements of
   NFR-01/NFR-03.
