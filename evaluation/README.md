# Evaluation harness (WP8 / NUTRI-16)

Measures the two AI pipelines against inputs whose correct answers were written down in advance,
and produces the evidence CONTEXT.md §9 asks for: per input, what was expected, what came back,
the confidence attached to it, how long it took, and pass or fail.

```
evaluation/
  manifest.py            dataset format — ground truth, validated on load
  scoring.py             matching and metrics; the part most worth distrusting, so it is tested
  report.py              results → the Markdown evidence file
  run.py                 the runner: `run.py plans` / `run.py meals`
  build_plan_dataset.py  regenerates the labelled plan set
  datasets/plans/        15 labelled diet plans + manifest.json     (AI-03 — ready)
  datasets/meals/        42 labelled photos, with credits          (AI-01/AI-02)
  results/               evidence files, one pair per run
  usability/             US-01 and US-02 reviews
  tests/                 tests for the harness itself
```

## Running it

Run from the repository root so the root `.env` is picked up:

```bash
# Validate a dataset without spending any API calls
uv run --project backend python evaluation/run.py plans --dry-run

# AI-03: the diet-plan set against the live Gemini API (15 billed calls)
uv run --project backend python evaluation/run.py plans

# Start small when trying things
uv run --project backend python evaluation/run.py plans --limit 3

# AI-01/AI-02: 42 billed calls
uv run --project backend python evaluation/run.py meals
```

The harness's own tests need no API key and no database:

```bash
cd backend && uv run python -m pytest ../evaluation/tests -q --rootdir=..
```

### Timeouts

`GEMINI_TIMEOUT_SECONDS` applies here as it does to the API. The API's default (60 s) is set for
a user waiting on a screen; an evaluation is willing to wait longer to get a measurement rather
than a timeout, so runs against a slow API are worth taking with a raised value:

```bash
GEMINI_TIMEOUT_SECONDS=240 uv run --project backend python evaluation/run.py plans
```

The latency the run records is the real one either way — raising the timeout changes what
counts as a failure, never what gets reported as the time taken.

## What the numbers mean

**Recall, not accuracy.** Every metric answers "of the things that should have been found, how
many were?". Things the model returned that were not in the ground truth are listed separately
as `extra_observed` rather than scored, because ground truth records what a plan *contains*,
not everything a plan could not contain.

**Exact and near matches are distinguished.** A model transcribing a plan's own typo
("shelfish" for shellfish) is credited, marked `fuzzy`, and listed in the report so a reader can
judge it. Without this the harness reports false failures on degraded inputs; with it
unchecked, it would credit anything. Both halves are pinned by tests in
`tests/test_scoring.py`.

**One thing is a hard failure: a missed allergy.** The runner exits non-zero if any restriction
labelled `allergy` in the ground truth does not appear in the extraction. Everything else is
reported as a number, because the report sets no numeric accuracy target and inventing one in
the harness would be the harness deciding what "good enough" means.

## Adding a dataset

1. Create `datasets/<kind>/manifest.json` with `kind` and `cases`.
2. Each case: `id`, `file`, `tags`, `expected`. The `expected` schema per kind is in
   `manifest.py` — a key it does not recognise is an error, so a typo cannot silently drop a
   label.
3. `run.py <kind> --dry-run` validates it.
