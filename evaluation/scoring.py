"""Scoring a pipeline's answer against ground truth (specs/NUTRI-16.md AC-3 – AC-6).

Two decisions shape this module and both are recorded in the report:

* **Matching is loose about wording, strict about meaning.** A model that answers "Breakfast"
  for "breakfast", or "no dairy products" for "no dairy", is right; one that answers "lunch" is
  not. Every matcher is named in the output so a reader knows what "correct" meant.
* **Restrictions are scored apart from everything else.** A missed calorie target is a quality
  problem; a missed nut allergy is a safety failure (TR-02), so `allergy_recall` stands on its
  own and a single miss fails the run.
"""

import difflib
import re
import unicodedata
from dataclasses import asdict, dataclass, field

# How close two strings must be to count as the same thing when they are not an exact match.
# Real plans contain typos, and a scanned one contains whatever OCR made of them; the model
# transcribes what it sees rather than correcting it. Treating "shelfish" as a miss for
# "shellfish" would report a safety failure where the user would plainly have seen the
# restriction on the review screen. Every such match is recorded as `fuzzy` so a reader of the
# evidence can see exactly which ones were judged this way.
FUZZY_THRESHOLD = 0.82


def similarity(a: str, b: str) -> float:
    """Closeness of two normalised strings, except that digits must agree exactly.

    "Snack 1" and "Snack 2" differ by one character and are nearly identical by any edit
    distance, but they are different meals. Wherever a number distinguishes two things, a
    near match is the wrong answer, so a digit mismatch is never close.
    """
    if re.findall(r"\d+", a) != re.findall(r"\d+", b):
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def normalise(text: str) -> str:
    """Lowercase, strip accents and punctuation, collapse whitespace."""
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]+", " ", folded.lower()).strip().replace("  ", " ")


# Names a nutritionist and a model may each use for the same target. Equivalence here is a
# statement about nutrition, not about string distance: a plan saying "Energy 2600 kcal" and an
# extraction saying "calories 2600 kcal" have recovered the same rule, and scoring that as a
# miss measures the matcher's vocabulary rather than the model.
TARGET_SYNONYMS: tuple[frozenset[str], ...] = (
    frozenset({"calories", "calorie", "energy", "kcal", "kilocalories", "calorie goal"}),
    frozenset({"protein", "proteins"}),
    frozenset({"carbs", "carbohydrate", "carbohydrates"}),
    frozenset({"fat", "fats", "total fat"}),
)


def _same_nutrient(a: str, b: str) -> bool:
    return any(a in group and b in group for group in TARGET_SYNONYMS)


def name_matches(expected: str, observed: str) -> str | None:
    """How a slot or target name matched: "exact", "fuzzy", or None for not at all.

    Both sides must be non-empty: an empty observed name is contained in every expected one,
    which would silently credit a model that returned nothing.
    """
    a, b = normalise(expected), normalise(observed)
    if not a or not b:
        return None
    if a == b or a in b or b in a or _same_nutrient(a, b):
        return "exact"
    if similarity(a, b) >= FUZZY_THRESHOLD:
        return "fuzzy"
    return None


def item_matches(expected: str, observed: str) -> str | None:
    """How a slot item or restriction matched: "exact", "fuzzy", or None.

    Quantities move around ("oats 60 g" vs "60g oats"), so word containment beats equality.
    A word counts as present if it appears verbatim, or if some word in the observed text is
    close enough to it — which is what recovers a transcribed typo such as "shelfish".
    """
    expected_words = [w for w in normalise(expected).split() if len(w) > 2]
    if not expected_words:
        return None
    observed_norm = normalise(observed)
    if all(w in observed_norm for w in expected_words):
        return "exact"
    observed_words = observed_norm.split()
    if all(
        w in observed_norm or any(similarity(w, o) >= FUZZY_THRESHOLD for o in observed_words)
        for w in expected_words
    ):
        return "fuzzy"
    return None


def value_matches(expected: float, observed: float, tolerance: float = 0.02) -> bool:
    """Numeric targets: within 2 %, to allow rounding without allowing a different number."""
    if expected == 0:
        return observed == 0
    return abs(observed - expected) / abs(expected) <= tolerance


@dataclass
class Match:
    """One expected thing and what became of it."""

    expected: str
    observed: str | None = None
    confidence: float | None = None
    confidence_band: str | None = None
    found: bool = False
    # "exact" or "fuzzy" when found — the evidence shows which judgement credited each match.
    match_type: str | None = None


@dataclass
class CaseScore:
    case_id: str
    tags: list[str]
    source: str | None = None
    latency_s: float | None = None
    error: str | None = None
    slots: list[Match] = field(default_factory=list)
    items: list[Match] = field(default_factory=list)
    targets: list[Match] = field(default_factory=list)
    restrictions: list[Match] = field(default_factory=list)
    allergies: list[Match] = field(default_factory=list)
    extra_observed: dict[str, list[str]] = field(default_factory=dict)

    @property
    def missed_allergies(self) -> list[str]:
        return [m.expected for m in self.allergies if not m.found]

    @property
    def passed(self) -> bool:
        """A case passes when it ran and lost no allergy (AC-4).

        Recall on slots and targets is reported as a number rather than turned into a
        pass/fail, because the report sets no numeric target (spec open question 1).
        """
        return self.error is None and not self.missed_allergies

    def as_dict(self) -> dict:
        data = asdict(self)
        data["passed"] = self.passed
        data["missed_allergies"] = self.missed_allergies
        return data


def _recall(matches: list[Match]) -> float | None:
    return None if not matches else round(sum(m.found for m in matches) / len(matches), 3)


def score_plan(case, shaped_slots, shaped_targets, shaped_restrictions, source, latency_s):
    """Compare one plan extraction against its ground truth.

    `shaped_*` are the very objects the review screen would receive, so the confidence being
    scored is the confidence a user would have seen (NFR-05, AC-5).
    """
    score = CaseScore(
        case_id=case.id, tags=list(case.tags), source=source, latency_s=round(latency_s, 3)
    )

    for expected_slot in case.expected.meal_slots:
        found, how = None, None
        for candidate in shaped_slots:
            how = name_matches(expected_slot.name, candidate.name)
            if how:
                found = candidate
                break
        score.slots.append(
            Match(
                expected=expected_slot.name,
                observed=found.name if found else None,
                confidence=found.confidence if found else None,
                confidence_band=found.confidence_band if found else None,
                found=found is not None,
                match_type=how if found else None,
            )
        )
        for expected_item in expected_slot.items:
            # An item counts as found if it appears anywhere in the plan, not only in the
            # slot it was expected in: putting porridge under "Morning" rather than
            # "Breakfast" is a slot error, already counted above, not a lost item.
            hit, how = None, None
            for slot in shaped_slots:
                for candidate in slot.items:
                    how = item_matches(expected_item, candidate.text)
                    if how:
                        hit = candidate
                        break
                if hit:
                    break
            score.items.append(
                Match(
                    expected=f"{expected_slot.name}: {expected_item}",
                    observed=hit.text if hit else None,
                    confidence=hit.confidence if hit else None,
                    confidence_band=hit.confidence_band if hit else None,
                    found=hit is not None,
                    match_type=how if hit else None,
                )
            )

    for expected_target in case.expected.targets:
        hit, how = None, None
        for candidate in shaped_targets:
            how = name_matches(expected_target.name, candidate.name)
            if how and value_matches(expected_target.value, candidate.value):
                hit = candidate
                break
            how = None
        score.targets.append(
            Match(
                expected=f"{expected_target.name} {expected_target.value}{expected_target.unit}",
                observed=f"{hit.name} {hit.value}{hit.unit}" if hit else None,
                confidence=hit.confidence if hit else None,
                confidence_band=hit.confidence_band if hit else None,
                found=hit is not None,
                match_type=how if hit else None,
            )
        )

    for expected_restriction in case.expected.restrictions:
        hit, how = None, None
        for candidate in shaped_restrictions:
            how = item_matches(expected_restriction.text, candidate.text)
            if how:
                hit = candidate
                break
        match = Match(
            expected=expected_restriction.text,
            observed=hit.text if hit else None,
            confidence=hit.confidence if hit else None,
            confidence_band=hit.confidence_band if hit else None,
            found=hit is not None,
            match_type=how if hit else None,
        )
        score.restrictions.append(match)
        if expected_restriction.kind == "allergy":
            score.allergies.append(match)

    # Everything the model returned that no expectation claimed. A missed target is far more
    # readable next to what the model actually said instead of it.
    matched_slot_names = {m.observed for m in score.slots if m.observed}
    matched_targets = {m.observed for m in score.targets if m.observed}
    score.extra_observed = {
        "slots": [s.name for s in shaped_slots if s.name not in matched_slot_names],
        "targets": [
            f"{t.name} {t.value}{t.unit}"
            for t in shaped_targets
            if f"{t.name} {t.value}{t.unit}" not in matched_targets
        ],
        "restrictions": [
            r.text
            for r in shaped_restrictions
            if not any(m.observed == r.text for m in score.restrictions)
        ],
    }
    return score


def score_meal(case, items, latency_s):
    """Compare one photo identification against its ground truth (AI-01, AI-02).

    A food counts as found if any returned item matches its label or one of its listed
    synonyms — the labeller decides what counts as the same food, not the scorer.
    """
    score = CaseScore(case_id=case.id, tags=list(case.tags), latency_s=round(latency_s, 3))
    for food in case.expected.foods:
        accepted = [food, *case.expected.synonyms.get(food, [])]
        hit, how = None, None
        for candidate in items:
            how = next((m for m in (name_matches(a, candidate.label) for a in accepted) if m), None)
            if how:
                hit = candidate
                break
        score.items.append(
            Match(
                expected=food,
                observed=hit.label if hit else None,
                confidence=hit.confidence if hit else None,
                confidence_band=hit.confidence_band if hit else None,
                found=hit is not None,
                match_type=how if hit else None,
            )
        )
    matched = {m.observed for m in score.items if m.observed}
    # The confidence of an unmatched answer is what shows whether confidence predicts errors.
    score.extra_observed = {
        "items": [
            f"{i.label} ({i.confidence:.2f}, {i.confidence_band})"
            for i in items
            if i.label not in matched
        ]
    }
    return score


def summarise(scores: list[CaseScore]) -> dict:
    """Headline numbers for the report, including the splits AC-5 and AC-6 ask for."""
    ran = [s for s in scores if s.error is None]
    latencies = sorted(s.latency_s for s in ran if s.latency_s is not None)

    def by(predicate) -> dict:
        subset = [s for s in ran if predicate(s)]
        return {
            "cases": len(subset),
            "slot_recall": _recall([m for s in subset for m in s.slots]),
            "item_recall": _recall([m for s in subset for m in s.items]),
            "target_recall": _recall([m for s in subset for m in s.targets]),
            "restriction_recall": _recall([m for s in subset for m in s.restrictions]),
            "allergy_recall": _recall([m for s in subset for m in s.allergies]),
        }

    all_matches = [m for s in ran for m in (s.slots + s.items + s.targets + s.restrictions)]
    bands: dict[str, dict] = {}
    for band in ("high", "medium", "low"):
        in_band = [m for m in all_matches if m.confidence_band == band]
        bands[band] = {"matches": len(in_band), "found_rate": _recall(in_band)}

    fuzzy = [
        {"expected": m.expected, "observed": m.observed}
        for s in ran
        for m in (s.slots + s.items + s.targets + s.restrictions)
        if m.match_type == "fuzzy"
    ]
    return {
        "cases_total": len(scores),
        # Credited on closeness rather than exact wording — listed so a reader can judge each.
        "fuzzy_matches": fuzzy,
        "cases_run": len(ran),
        "cases_failed_to_run": len(scores) - len(ran),
        "cases_passed": sum(s.passed for s in scores),
        "missed_allergies": [a for s in scores for a in s.missed_allergies],
        "overall": by(lambda s: True),
        "by_source": {
            "text": by(lambda s: s.source == "text"),
            "scanned": by(lambda s: s.source == "scanned"),
        },
        "by_tag": {
            "clean": by(lambda s: "clean" in s.tags),
            "degraded": by(lambda s: "degraded" in s.tags),
            "single_item": by(lambda s: "single_item" in s.tags),
            "multi_item": by(lambda s: "multi_item" in s.tags),
        },
        "by_confidence_band": bands,
        "latency_s": {
            "median": latencies[len(latencies) // 2] if latencies else None,
            "worst": latencies[-1] if latencies else None,
            "samples": latencies,
        },
    }
