# Phase 2 inputs

What Phase 1 delivered, what it deliberately left, and what the evidence says the next phase
should take on first. Written at the end of WP9 (NUTRI-17) as an input to the Phase 1 report's
closing section and to Phase 2 planning.

## What Phase 1 delivered

All eighteen Must-have functional requirements, implemented and evidenced —
`docs/ACCEPTANCE.md` is the record, generated from the same data the acceptance tests assert
against.

| Area | Delivered |
|---|---|
| Auth and onboarding | Signup, login, JWT, tap-only preference survey (FR-01–FR-04) |
| Meal photo pipeline | Upload, identification with per-item confidence, portion heuristic, correction, confirmation, logging (FR-05–FR-11) |
| Nutrition | USDA lookup with every stored value traceable to a record (FR-10) |
| Diet-plan parser | PDF upload, structured extraction, scanned fallback, side-by-side review, editing, activation as a daily checklist (FR-18–FR-23) |
| Checklist, quick tap, history | Daily instances, tap-to-complete with audit fields, one contextual question per event, date-filtered history, day/week dashboard (FR-24–FR-28) |
| Privacy and security | Token-gated API, deletion of uploads and derived data, encryption at rest (NFR-06, NFR-07, NFR-12) |
| Testing | 514 backend tests, 173 component tests, E2E on three browser engines, a regression suite, a performance suite, and a live AI evaluation harness |
| Deployment | A production Compose stack, verified locally end to end, with a runbook |

## What Phase 1 deliberately left

Unchanged from the MoSCoW freeze in CONTEXT.md §1. IDs are reserved, so Phase 2 picks them up
rather than renumbering.

| ID | Item | Why deferred |
|---|---|---|
| FR-13–FR-17 | Grocery-receipt upload, OCR line items, category matching, summary, healthier swaps | A third independent AI pipeline; scope freeze (BR-01) |
| FR-F1 | Barcode scanning / packaged-product database | Out of the photo-and-PDF core |
| FR-F2 | Wearable / fitness-tracker sync | Needs a second integration surface |
| FR-F3 | Social / community features | Not part of reducing logging effort |
| FR-F4 | Grocery re-ordering / e-commerce | Commercial, not nutritional |
| FR-12 | Multi-item plate segmentation into separate editable items | Could-have; partially present — the model returns multiple items, but there is no segmentation step |

None of these were dropped for difficulty. The MoSCoW freeze did its job: the Must-haves were
built first and the Won't list stayed a Won't list.

## What the evidence says Phase 2 should address first

Ordered by what the WP7 and WP8 measurements actually showed, not by what seems interesting.

### 1. Speed up photo analysis and widen its test set (NFR-01, FR-06)

AI-01 and AI-02 ran on 8 December 2026: 92.3% of labelled foods identified in 41 photos, at a
median 6.0 s against a 5 s budget. The photos come from Wikimedia Commons, so the next step is
photos users took themselves, labelled by a person (`evaluation/datasets/meals/README.md`).

### 2. Decide what the confidence indicator is for (NFR-05, TR-01, BR-02)

AI-03 showed the indicator does not currently predict correctness: no value landed in the low
band, both populated bands scored 100%, and the one genuinely wrong value — a scanned plan
returning 1800 kcal where it said 1600 — was *not* low-confidence.

Today it distinguishes scanned input from text input, which is a property of the input path
rather than of the answer. BR-02 rests on users trusting these numbers, so either the indicator
should be shown to mean something, or it should be re-framed as what it currently is. Work item
1 is a prerequisite for deciding which.

### 3. Make extraction latency dependable (NFR-03)

Median 30 s in September 2026, with a degraded Gemini API, but 3.9 s (worst 14.2 s) when
re-measured in December, against a 20 s budget. About 1 s is the application. The 15 test plans
are one page each, so the two-page plan NFR-03 names still needs measuring. To be within budget
on a slow day too, the options are a faster model, streaming partial results so the user sees progress, extracting
in the background and notifying on completion, or amending the requirement with evidence.

### 4. Partial-failure handling for extraction (NFR-10)

NFR-10's own example is "We couldn't read 2 items on this diet plan – tap to enter manually",
and that message cannot currently exist: extraction either succeeds whole or fails whole.
Low-confidence rules are flagged individually, which meets the intent, but the requirement
describes per-item recovery. Worth closing because it is small and the requirement names it.

### 5. Finish the quick-tap surface (FR-25)

The `day_start` trigger is implemented in the API and has a question, but nothing in the SPA
asks it. FR-25 says "at contextually relevant moments", plural. Small, and it makes the feature
match the requirement.

### 6. Object storage for uploads (NFR-07, scaling)

Uploads are files on an encrypted Docker volume, which is correct for one VM and does not
survive moving to more than one. Moving to a platform object store would also let the platform
do the encryption, at which point `app/common/crypto.py` should be deleted rather than kept
alongside it.

## Carried-forward risks

| ID | Status after Phase 1 |
|---|---|
| TR-01 — misidentification gives wrong calories | **Observed, not retired.** A noisy scan returned a confidently wrong calorie target. The mitigations held — nothing was activated without review — but the failure is real, and the photo run also had confident mistakes. |
| TR-02 — PDF parsing misses a restriction | **Substantially retired.** 100% restriction and allergy recall across 15 plans, including degraded and scanned. Caveat: 15 generated plans, and the model transcribes typos rather than correcting them. |
| TR-03 — external AI cost/latency breaks the time goal | **Realised.** See work item 3. |
| TR-04 — solo developer new to two AI pipelines | **Retired.** Both pipelines are built, tested and isolated behind Protocols. |
| BR-01 — scope creep | **Retired for Phase 1.** Nothing on the Won't list was built. |
| BR-02 — users don't trust AI calories | **Open.** Transparency is implemented everywhere; whether it earns trust needs users, and the confidence question (work item 2) is part of it. |
| BR-04 — AI accuracy limits discovered late | **Half retired.** The document pipeline was measured before the demo, as the report promised. The photo pipeline was measured in December 2026. |

## Methodological note for the report

One finding from WP8 is worth carrying into the write-up because it changes how the numbers
should be read: **the evaluation's own matcher produced three false failures before it was
fixed** — a false missed-allergy on a typo'd plan, a credit of "Snack 1" for "Snack 2", and four
calorie targets scored as missed because the plan said "energy" and the model said "calories".

All three inflated the apparent error rate rather than hiding it, and each is now pinned by a
test. The lesson is that an evaluation's matcher is itself an instrument needing calibration,
and that listing *why* each match was credited — rather than only counting them — is what makes
that possible. Details in `evaluation/FINDINGS.md`.
