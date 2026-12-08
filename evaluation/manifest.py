"""Labelled-test-set format (specs/NUTRI-16.md AC-1, AC-2).

A case is an input file plus the answer a human wrote down before the model ever saw it. The
models are Pydantic, so a mistyped key or a missing label is a loud failure at load time —
a silently-skipped case would quietly inflate every accuracy figure in the report.
"""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

Tag = Literal["text", "scanned", "clean", "degraded", "single_item", "multi_item"]


class ManifestError(Exception):
    """The manifest could not be read, or does not describe a usable test set."""


# ---- Diet-plan ground truth (AI-03) ----


class ExpectedTarget(BaseModel):
    model_config = {"extra": "forbid"}

    name: str
    value: float
    unit: str = ""


class ExpectedRestriction(BaseModel):
    model_config = {"extra": "forbid"}

    text: str
    kind: Literal["avoid", "limit", "allergy", "other"] = "other"


class ExpectedSlot(BaseModel):
    model_config = {"extra": "forbid"}

    name: str
    items: list[str] = Field(default_factory=list)


class ExpectedPlan(BaseModel):
    model_config = {"extra": "forbid"}

    meal_slots: list[ExpectedSlot]
    targets: list[ExpectedTarget] = Field(default_factory=list)
    restrictions: list[ExpectedRestriction] = Field(default_factory=list)


# ---- Meal-photo ground truth (AI-01, AI-02) ----


class ExpectedMeal(BaseModel):
    model_config = {"extra": "forbid"}

    # Every food genuinely on the plate, as a human labelled it. Accepted synonyms per food
    # let the scorer credit "chicken breast" for "grilled chicken" without hand-waving.
    foods: list[str]
    synonyms: dict[str, list[str]] = Field(default_factory=dict)


class PlanCase(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    file: str
    tags: list[Tag] = Field(default_factory=list)
    expected: ExpectedPlan


class MealCase(BaseModel):
    model_config = {"extra": "forbid"}

    id: str
    file: str
    tags: list[Tag] = Field(default_factory=list)
    expected: ExpectedMeal


class PlanManifest(BaseModel):
    model_config = {"extra": "forbid"}

    kind: Literal["plans"]
    cases: list[PlanCase]


class MealManifest(BaseModel):
    model_config = {"extra": "forbid"}

    kind: Literal["meals"]
    cases: list[MealCase]


MANIFESTS = {"plans": PlanManifest, "meals": MealManifest}


def load(path: Path):
    """Parse and validate a manifest, checking every referenced file exists (AC-1)."""
    if not path.is_file():
        raise ManifestError(f"no manifest at {path}")
    try:
        raw = json.loads(path.read_text())
    except json.JSONDecodeError as error:
        raise ManifestError(f"{path} is not valid JSON: {error}") from error

    kind = raw.get("kind")
    if kind not in MANIFESTS:
        raise ManifestError(f"{path}: kind must be one of {sorted(MANIFESTS)}, got {kind!r}")
    try:
        manifest = MANIFESTS[kind].model_validate(raw)
    except ValidationError as error:
        raise ManifestError(f"{path} is not a valid {kind} manifest:\n{error}") from error

    ids = [case.id for case in manifest.cases]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ManifestError(f"{path}: duplicate case ids {sorted(duplicates)}")

    missing = [case.file for case in manifest.cases if not (path.parent / case.file).is_file()]
    if missing:
        raise ManifestError(f"{path}: referenced files not found: {missing}")
    return manifest
