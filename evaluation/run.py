"""Run a labelled test set through the real pipeline and write the evidence (NUTRI-16 AC-3–AC-7,
AC-11).

This drives the same service functions the API uses, with a real `GeminiClient`, so what is
measured is what a user would get — including the scanned-document fallback (FR-20) and the
confidence shaping the review screen shows (NFR-05).

Every case is a billed API call, so the runner says how many it is about to make and supports
`--limit`.

Usage:
    uv run --project ../backend python evaluation/run.py plans [--limit N] [--dry-run]
    uv run --project ../backend python evaluation/run.py meals [--limit N] [--dry-run]
"""

import argparse
import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
sys.path.insert(0, str(HERE))

from app.config import get_settings

from manifest import ManifestError, load
from report import write_report
from scoring import CaseScore, score_meal, score_plan, summarise

RESULTS = HERE / "results"


def gemini_client():
    """The real client, built through the same factory the API's dependency uses."""
    from app.config import get_settings
    from app.meal_photo.dependencies import _gemini_client

    settings = get_settings()
    if not settings.gemini_api_key:
        raise SystemExit(
            "GEMINI_API_KEY is not set. The evaluation needs the live API — that is the point "
            "of it. Set it in backend/.env or the environment."
        )
    return _gemini_client(
        settings.gemini_api_key,
        settings.gemini_model,
        settings.gemini_timeout_seconds,
        settings.gemini_thinking_level,
    )


async def run_plans(cases, base: Path) -> list[CaseScore]:
    from app.diet_plan import service

    client = gemini_client()
    scores: list[CaseScore] = []
    for index, case in enumerate(cases, start=1):
        data = (base / case.file).read_bytes()
        started = time.perf_counter()
        try:
            extraction, source = await service.extract(data, client)
            elapsed = time.perf_counter() - started
            score = score_plan(
                case,
                service.shape_slots(extraction, source),
                service.shape_targets(extraction, source),
                service.shape_restrictions(extraction, source),
                source,
                elapsed,
            )
        except Exception as error:
            score = CaseScore(
                case_id=case.id,
                tags=list(case.tags),
                latency_s=round(time.perf_counter() - started, 3),
                error=f"{type(error).__name__}: {error}",
            )
        scores.append(score)
        flag = "ok " if score.passed else "FAIL"
        print(
            f"  [{index}/{len(cases)}] {flag} {case.id} "
            f"({score.source or '-'}, {score.latency_s}s)"
            + (f" — {score.error}" if score.error else "")
            + (f" — MISSED ALLERGY: {score.missed_allergies}" if score.missed_allergies else "")
        )
    return scores


async def run_meals(cases, base: Path) -> list[CaseScore]:
    from app.meal_photo import storage
    from app.meal_photo.confidence import confidence_band, is_selected
    from app.meal_photo.schemas import AnalyzedItem

    client = gemini_client()
    scores: list[CaseScore] = []
    for index, case in enumerate(cases, start=1):
        data = (base / case.file).read_bytes()
        mime = storage.sniff_mime(data)
        started = time.perf_counter()
        try:
            if mime is None:
                raise ValueError(f"{case.file} is not a JPEG, PNG or WebP")
            detected = await client.identify_food(data, mime)
            elapsed = time.perf_counter() - started
            items = [
                AnalyzedItem(
                    id=str(i),
                    label=item.label,
                    confidence=item.confidence,
                    confidence_band=confidence_band(item.confidence),
                    portion_size=item.portion_size,
                    alternatives=item.alternatives,
                    selected=is_selected(item.confidence),
                )
                for i, item in enumerate(detected)
            ]
            score = score_meal(case, items, elapsed)
        except Exception as error:
            score = CaseScore(
                case_id=case.id,
                tags=list(case.tags),
                latency_s=round(time.perf_counter() - started, 3),
                error=f"{type(error).__name__}: {error}",
            )
        scores.append(score)
        found = sum(m.found for m in score.items)
        print(
            f"  [{index}/{len(cases)}] {case.id}: {found}/{len(score.items)} foods "
            f"({score.latency_s}s)" + (f" — {score.error}" if score.error else "")
        )
    return scores


RUNNERS = {"plans": run_plans, "meals": run_meals}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=sorted(RUNNERS))
    parser.add_argument("--limit", type=int, help="run only the first N cases")
    parser.add_argument(
        "--dry-run", action="store_true", help="validate the manifest and stop, making no calls"
    )
    args = parser.parse_args()

    base = HERE / "datasets" / args.kind
    try:
        manifest = load(base / "manifest.json")
    except ManifestError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    cases = manifest.cases[: args.limit] if args.limit else manifest.cases
    if not cases:
        print(
            f"No cases in {base / 'manifest.json'}. See {base / 'README.md'} for what this set "
            f"needs before it can run."
        )
        return 1

    print(f"{args.kind}: {len(cases)} case(s) — {len(cases)} live Gemini call(s).")
    if args.dry_run:
        print("dry run: manifest is valid, no calls made.")
        return 0

    started = datetime.now(UTC)
    scores = asyncio.run(RUNNERS[args.kind](cases, base))
    summary = summarise(scores)

    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    payload = {
        "kind": args.kind,
        "started_at": started.isoformat(),
        "model": get_settings().gemini_model,
        "summary": summary,
        "cases": [s.as_dict() for s in scores],
    }
    (RESULTS / f"{args.kind}-{stamp}.json").write_text(json.dumps(payload, indent=2) + "\n")
    write_report(RESULTS / f"{args.kind}-{stamp}.md", payload)

    print(f"\nwrote evidence to {RESULTS}/{args.kind}-{stamp}.json and .md")
    print(f"  cases run       : {summary['cases_run']}/{summary['cases_total']}")
    print(f"  overall recall  : {summary['overall']}")
    print(f"  missed allergies: {summary['missed_allergies'] or 'none'}")
    # A missed allergy is the one unambiguous failure (TR-02, AC-4).
    return 1 if summary["missed_allergies"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
