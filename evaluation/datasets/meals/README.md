# Meal-photo test set (AI-01, AI-02)

42 photos from Wikimedia Commons, credited in `CREDITS.md`, with 105 labelled foods: 17 single
foods and 25 mixed plates. Results are in `../../FINDINGS.md`.

An AI assistant labelled the photos, from the photos and their titles, before the model under test
saw them. The test plan asks for manual labels, so **a person still needs to check
`manifest.json`**. If a label changes, run the test again.

## What the report asks for (CONTEXT.md §9)

> ≥ 30 meal images (single- and multi-item), … all manually labelled before execution.

- **AI-01** wants varied lighting, angles and cuisines.
- **AI-02** wants mixed plates of 2–4 foods and visually similar foods (the confusable pairs —
  rice vs. couscous, beef vs. lamb — are the interesting cases).

## How to add more

1. Drop the photographs in this directory as `.jpg`, `.png` or `.webp`.
2. Add one entry per photograph to `manifest.json`:

```json
{
  "kind": "meals",
  "cases": [
    {
      "id": "meal-01",
      "file": "meal-01.jpg",
      "tags": ["single_item"],
      "expected": {
        "foods": ["grilled chicken"],
        "synonyms": { "grilled chicken": ["chicken breast", "roast chicken"] }
      }
    }
  ]
}
```

- `foods` — every food genuinely on the plate, written the way you would say it. Label from the
  photograph alone, before running anything; labelling after seeing the model's answer is how a
  test set quietly becomes worthless.
- `synonyms` — other wordings you would accept as correct for that food. The scorer credits any
  of them, so *you* decide what counts as the same food rather than the matcher guessing.
- `tags` — `single_item` or `multi_item`, plus `clean` or `degraded` if useful.

3. Validate without spending any API calls:

```bash
uv run --project ../backend python run.py meals --dry-run
```

4. Run it. Every case is one billed Gemini call, so start small:

```bash
uv run --project ../backend python run.py meals --limit 5
uv run --project ../backend python run.py meals
```

Evidence lands in `../results/meals-<timestamp>.json` and `.md`.

## What comes out

Per food: whether it was found, what the model called it, the confidence and band a user would
have seen, and per case the end-to-end latency for NFR-01. The summary splits accuracy by
confidence band, which is what tells you whether the confidence indicator is worth showing
(NFR-05, TR-01).
