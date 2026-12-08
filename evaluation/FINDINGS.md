# WP8 — AI accuracy and usability findings

NUTRI-16. Evidence: `results/plans-20260922T165645Z.{json,md}` (AI-03),
`results/us01-*.json` (US-01), `usability/*.md` (US-02).
Model: `gemini-flash-lite-latest`. Run: 22 September 2026, 15 of 15 cases completed.

This is the "evaluate on a labelled test set before the demo" step the report commits to in
TR-01, and the "discover AI accuracy limits before it is too late" check in BR-04.

## Photo results (AI-01, AI-02), 8 December 2026

Evidence: `results/meals-20261208T152844Z.{json,md}`. 42 photos from Wikimedia Commons, 41
analysed; Gemini answered one with a 503.

| | Photos | Foods identified |
|---|---|---|
| Overall | 41 | **96 of 104 (92.3%)** |
| Single food | 16 | 13 of 16 (81.2%) |
| Mixed plates | 25 | 83 of 88 (94.3%) |

- **NFR-01 is not met.** Median 6.0 s, worst 37.2 s; 16 of 41 photos finished within 5 s. The API
  was busy, so this may not be its normal speed.
- **Some wrong answers were confident.** An omelette came back as a fried egg at 0.95, and a potato
  salad as potato stew at 0.85. AI-02 asks for no uncertain output shown as certain, so it is only
  partly met, and the review screen matters.
- **Three of the eight misses are wording**, such as "scalloped potatoes" for "potato gratin". They
  still count as misses, because the labels were fixed before the run and not changed after it.
- **The matcher is also generous in places.** "Onion gravy" was credited as "fried onions", and
  "salmon nigiri" as "salmon sashimi". So 92.3% is approximate in both directions.
- **The confidence-band table cannot show errors**, here or in the diet-plan runs: it counts only
  matched answers, so every band reads 100%. Finding 3 below should be read with that in mind.

**How the photos were labelled.** An AI assistant labelled them, from the photos and their titles,
before Gemini saw them. The test plan asks for manual labels, so a person still needs to check
them. The set is also small, and web photos are often clearer than everyday ones.

## Re-measurement, 7 December 2026

Evidence: `results/plans-20261207T181628Z.{json,md}`. Same 15 plans and model alias. The
findings below describe the September run unless they say otherwise.

| | 22 September 2026 | 7 December 2026 |
|---|---|---|
| Median / worst latency | 30.2 s / 56.8 s | **3.9 s / 14.2 s** |
| Slots, restrictions, allergies | 100% | 100% |
| Items | 98.7% | 98.7% |
| Targets | 95.5% | 100% |

- **Latency:** every plan finished within NFR-03's 20 s. September's result was Gemini's load on
  the day, so NFR-03 is now recorded as conditional rather than not met.
- **Finding 2 did not recur:** the noisy scan's calorie target was read correctly. One correct
  run does not retire the risk, so the review screen stays essential.
- **One limit of both runs:** all 15 plans are one page, and NFR-03 names a two-page plan.
- **`gemini-flash-lite-latest` is an alias**, so the model behind it may have changed.

## What was measured

| Test | Status | Inputs |
|---|---|---|
| AI-03 — diet-plan extraction | **Run** | 15 labelled plans: 10 text-layer, 5 scanned; 9 clean, 6 degraded |
| AI-01 — food classification | **Run** (December) | 42 photos |
| AI-02 — mixed plates and confusable foods | **Run** (December) | 25 of the same photos |
| US-01 — 15-second single-meal timing | **Run** | 5 runs × 3 browsers |
| US-02 — quick-tap and error review | **Run** | 3 question types, 16 error paths |

## AI-03 results

| Split | Cases | Slots | Items | Targets | Restrictions | Allergies |
|---|---|---|---|---|---|---|
| Overall | 15 | 100.0% | 98.7% | 95.5% | 100.0% | 100.0% |
| Text layer | 10 | 100.0% | 98.1% | 100.0% | 100.0% | 100.0% |
| Scanned | 5 | 100.0% | 100.0% | 80.0% | 100.0% | 100.0% |
| Clean | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| Degraded | 6 | 100.0% | 96.6% | 87.5% | 100.0% | 100.0% |

## Findings

### 1. Every restriction, including every allergy, was recovered (TR-02)

100% restriction recall and 100% allergy recall across all 15 plans — text and scanned, clean
and degraded. This is the safety-critical result the work package exists for, and it is the
strongest evidence available that TR-02's mitigation holds in practice, not only in design.

Two caveats keep it honest:

- The model **transcribes rather than corrects**. The typo'd plan says "shelfish (alergy)" and
  the extraction says "shelfish". The rule reaches the review screen, which is what FR-21
  requires — but the checklist will carry the misspelling, and the scorer credits it as a near
  match (listed explicitly in the evidence file).
- 15 plans is a small set, and they were generated rather than collected. Real nutritionist
  PDFs vary in ways a generator does not invent.

### 2. A noisy scan produced a confidently wrong number — the TR-01 failure mode, observed

`plan-scanned-05-noisy` states **1600 kcal**. The extraction returned **1800 kcal**. Not a
missing target, not a low-confidence flag: a different number, delivered alongside correctly
extracted meal slots.

This is exactly the risk the report names in TR-01 ("wrong calories") and the reason FR-10
insists nutrition values come from the food database rather than the model. It is worth
stating plainly in the report: **on degraded scans, numeric targets cannot be trusted without
the user reading them.** The existing mitigations — side-by-side review (FR-21), the scanned-
document warning (FR-20), editable targets (FR-22) — are what stand between this and a wrong
daily calorie goal. They all held; nothing was activated without review.

Target recall on the scanned subset is 80% against 100% on the text subset, the single clearest
quality difference between the two paths.

### 3. The confidence indicator carried no discriminating information in this run (NFR-05)

| Band | Matches | Correct |
|---|---|---|
| high | 115 | 100.0% |
| medium | 47 | 100.0% |
| low | 0 | — |

The model never returned a value that landed in the low band, and both populated bands were
100% correct. The scanned penalty (`SCANNED_CONFIDENCE_FACTOR = 0.8`) is doing visible work —
scanned rules land in the medium band, e.g. the "Avoid nuts" restriction at 0.72 — but nothing
here demonstrates that a lower confidence predicts a wrong answer.

Notably, the one genuinely wrong value (finding 2) was **not** low-confidence.

NFR-05 requires the indicator to be *shown*, and it is. But the report should not claim it
identifies unreliable output: on this evidence it distinguishes *scanned* from *text*, which is
a property of the input path rather than of the answer.

### 4. NFR-03 was not met in September: median 30 s versus a 20 s budget

| | NFR-03 target | Observed |
|---|---|---|
| One-page plan, end to end | ≤ 20 s | median **30.2 s**, worst **56.8 s** |

Every one of the 15 cases exceeded 20 s. Context matters for how this is read:

- The API was **degraded during the measurement window**. A one-word prompt to the same model
  took 41 s; `gemini-3.5-flash` and `gemini-3.8-flash` both returned 503 "high demand". Two
  earlier runs lost cases to 503s outright.
- The application's own overhead is ~1 s (WP7, PF-03). Essentially all of the 30 s is the
  model round trip.
- The configured 30 s timeout (`GEMINI_TIMEOUT_SECONDS`) is *below* the observed median, so
  under these conditions a real user would frequently see the 503 error path rather than a
  slow result. The evaluation only completed because it was run with a raised timeout.

**This should not be recorded as "NFR-03 failed" without the qualifier, nor waved away.** The
honest statement is: under the API conditions of 22 September 2026, a one-page plan takes
around 30 s end to end and the requirement is not met; the application's share of that is about
1 s. Re-measured on 7 December 2026: see above.

### 5. NFR-08's 15-second goal is comfortably met by the interface and blown by the model

| | Budget | Measured |
|---|---|---|
| Taps, photo → confirmed single-item meal | — | **4** |
| Interface time (model stubbed) | — | median **0.14 s** (chromium, firefox, webkit) |
| Model round trip | — | see finding 4 |

The interaction design meets NFR-08's intent with room to spare: four taps, no unnecessary
screens, and the app itself contributes a seventh of a second. The 15 s budget is spent
entirely by the vision call. Since NFR-08 is an end-to-end requirement, it inherits finding 4
and currently fails for the same reason — a slow external model, not a slow application.

### 6. Item recall is high, and the two misses are both transcription effects

98.7% overall. The only miss is "rice" in the typo'd plan, where the source reads "chiken and
rise" and the model returned it as a single item — so the content is present, split
differently from the ground truth. No food was invented in any of the 15 plans.

## What the harness itself got wrong, and what that cost

Recorded because the report's methodology section should be honest about the instrument:

1. **Exact string matching reported a false missed allergy.** The first full run flagged a
   missed shellfish allergy on the typo'd plan. The model had in fact extracted
   "shelfish (alergy)" verbatim. Near matching, with every near match listed in the evidence,
   fixed it.
2. **"Snack 1" was credited for "Snack 2."** Near matching, once introduced, over-credited two
   numbered slots one character apart. Numbers must now agree exactly for a near match. This
   was caught only because near matches are listed rather than silently counted.
3. **Four calorie targets were scored as missed because the plan said "energy" and the model
   said "calories."** A nutrient-synonym set fixed it; target recall went from 86.4% to 95.5%
   with no change to the model's actual output.

All three inflated the apparent error rate rather than hiding it, and each is now pinned by a
test in `tests/test_scoring.py`. The lesson worth carrying into the report: an evaluation's
matcher is itself a measuring instrument that needs calibrating, and listing *why* each match
was credited is what makes that possible.
