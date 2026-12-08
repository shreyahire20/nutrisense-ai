# NUTRI-16 – WP8 – AI accuracy & usability validation

**Plane:** https://app.plane.so/browse/NUTRI-16/   **Branch:** nutri-16/ai-accuracy-usability-validation
**Covers:** FR-06, FR-19, NFR-01 – NFR-05, NFR-08, NFR-10; executes CONTEXT.md §9 AI-01, AI-02,
AI-03, US-01, US-02

## Goal

The two AI pipelines are measured against inputs whose correct answers are known in advance,
and the numbers are written down. A labelled test set lives in the repository with its ground
truth; one command runs a pipeline over it against the live Gemini API and produces an evidence
file recording, per input, what was expected, what came back, the confidence, and pass or fail.
Separately, the two usability checks are recorded: the time and taps it takes to log a single
meal (NFR-08), and a review of every quick-tap question type and every error path (NFR-09,
NFR-10).

TR-01 and TR-04 are the risks this work package exists to retire: the report commits to
evaluating on a labelled test set *before* the demo, and to discovering AI accuracy limits
before it is too late to react (BR-04).

## Scope

**In:**
- An evaluation harness under `evaluation/`: a dataset format with explicit ground truth, a
  runner per test case, scoring, and a written evidence report.
- The labelled **diet-plan PDF set**: 15 plans covering text-based, scanned/image-only, clean
  and degraded, with ground truth authored alongside each file (AI-03).
- Execution of **AI-03** against the live Gemini API, with results recorded.
- **US-01**: the photo → confirmed-meal journey timed and counted in a real browser (NFR-08).
- **US-02**: a review of every quick-tap question type and every user-facing error path
  (NFR-09, NFR-10), recorded as a table with the exact wording.
- Real end-to-end latency for NFR-01 and NFR-03, which WP7 deliberately left to this package.

**Out (blocked, not deferred by choice):**
- **AI-01 and AI-02 execution.** They need ≥ 30 photographs of real meals with manually
  labelled contents. Those cannot be authored here: a synthetic or generated image would
  produce accuracy figures that look like evidence but measure nothing, which is worse for the
  report than an honest gap. The harness, the manifest format, the scoring and the report
  generator are built and tested against fixtures, so supplying the photographs is the only
  remaining step. `evaluation/datasets/meals/README.md` says exactly what to drop in and how to
  label it, and `uv run --project backend python evaluation/run.py meals` runs it.

## Acceptance criteria

- [x] AC-1 A dataset format exists in which every input carries its expected result, and a
      malformed manifest fails loudly rather than scoring itself as a pass.
- [x] AC-2 15 labelled diet-plan PDFs exist under `evaluation/datasets/plans/`, covering
      text-based, scanned, clean and degraded, each with ground truth: meal slots, targets and
      restrictions.
- [x] AC-3 (AI-03, FR-19) A runner extracts every plan in the set through the real service path
      and scores slots, targets and restrictions against ground truth.
- [x] AC-4 (AI-03, TR-02) Scoring reports **restriction recall separately**, because a missed
      allergy is the safety-critical failure, and the run fails if any allergy is missed.
- [x] AC-5 (NFR-05) Every scored result records the confidence the system attached to it, and
      the report shows accuracy split by confidence band.
- [x] AC-6 (FR-20) The scanned subset is reported separately from the text subset, and the
      report shows scanned results carry lower confidence.
- [x] AC-7 (NFR-03, NFR-01) The run records end-to-end latency per input, and the report states
      median and worst case against the 20 s (plans) and 5 s (photos) requirements.
- [x] AC-8 (US-01, NFR-08) A browser measurement records the elapsed time and the number of taps
      from starting a photo log to a confirmed single-item meal, over ≥ 5 runs, with the median
      compared against 15 s.
- [x] AC-9 (US-02, NFR-09) Every quick-tap question type is listed with its options, and a test
      asserts none of them accepts typed input.
- [x] AC-10 (US-02, NFR-10) Every user-facing error path is listed with its exact message and a
      test asserts the API returns that wording, so the review is repeatable rather than a
      one-off reading.
- [x] AC-11 An evidence file is written per run under `evaluation/results/` recording input id,
      expected, observed, confidence, latency and pass/fail — the record CONTEXT.md §9 asks for.
- [x] AC-12 (AI-01, AI-02) The meal-image harness is complete and tested against fixtures, and
      documents precisely what photographs and labels are needed to execute it.

## Design

### Dataset format

`evaluation/datasets/<kind>/manifest.json`: a list of cases, each with `id`, `file`, `tags`
(e.g. `text`, `scanned`, `degraded`) and `expected`. The loader validates the manifest against a
Pydantic model, so a typo in a label is an error rather than a silently-skipped case (AC-1).

Ground truth for a plan is deliberately loose about wording and strict about meaning: a slot
matches on its normalised name, an item on its significant words, a target on nutrient and
value. Three rules were added after the first live runs showed the matcher, not the model,
producing the errors — near matching for transcribed typos ("shelfish"), exact agreement on
digits so "Snack 1" never matches "Snack 2", and a nutrient-synonym set so "energy" and
"calories" are one target. Every credited near match is listed in the evidence file, so a
reader can see exactly what "correct" was taken to mean.

### Runners

`evaluation/run.py <kind>` loads the manifest, drives the same service functions the API uses
(`app.diet_plan.service.extract`, `app.meal_photo` analysis) with a **real** `GeminiClient`,
scores each case, and writes `evaluation/results/<kind>-<timestamp>.json` plus a Markdown
summary. Using the service path rather than bespoke calls means the evaluation measures what
users get, including the scanned-document fallback and the confidence shaping.

Cost control: the runner takes `--limit` and prints the number of API calls it is about to
make, because every case is a billed request.

### The plan test set (AI-03)

15 plans built from a generator so their ground truth is exact:
- 6 text-based clean plans, varying slot counts, target styles and restriction phrasings.
- 4 text-based degraded plans: odd spacing, mixed units, a typo'd heading, a two-column layout.
- 5 scanned plans: rendered to an image and embedded with no text layer, two of them noisy,
  exercising FR-20's multimodal fallback.

Each carries explicit restrictions including the allergy cases the report names (no dairy, nut
allergy, low sodium), which is what AC-4 scores separately.

### US-01 and US-02

US-01 is a Playwright measurement in `e2e/tests/us01-timing.spec.ts`: five runs of photo →
confirm, recording wall-clock time and tap count. The model is stubbed, so what is measured is
the interface — "no unnecessary screens" — while the model's own contribution to the 15 s comes
from AI-01's latency figures. The spec records this split rather than blurring it.

US-02 is two things: `evaluation/usability/quick-tap-review.md` and
`evaluation/usability/error-messages.md`, each a table, each backed by a test that asserts the
listed wording still matches what the code produces, so the review cannot rot.

## Tests

| Test ID | Verifies | Where |
|---|---|---|
| AI-03 | AC-3 – AC-7 | `evaluation/run.py plans`, results under `evaluation/results/` |
| AI-01, AI-02 | AC-12 (harness only) | `evaluation/tests/test_scoring.py`, `test_manifest.py` |
| US-01 | AC-8 | `e2e/tests/us01-timing.spec.ts` |
| US-02 | AC-9, AC-10 | `backend/tests/test_error_messages.py`, `test_quick_tap_catalogue.py` |
| — | AC-1, AC-11 | `evaluation/tests/` |

## Open questions

Resolved as assumptions, since the ticket was queued for unattended execution:

1. **What accuracy target counts as a pass?** The report sets none, so the runner reports the
   numbers and fails only on a missed allergy (AC-4), which is the one unambiguous safety rule.
   A numeric target belongs to the reader of the evidence, not to the harness.
2. **How many live API calls is it acceptable to make?** The plan set is 15 cases; the runner
   states its call count before running and supports `--limit`.
3. **Are AI-01/AI-02 abandoned?** No — blocked on photographs only. See Scope, Out.
