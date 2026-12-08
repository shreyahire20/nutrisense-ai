"""Verifies AC-1, AC-2 of specs/NUTRI-16.md: the labelled-test-set format refuses to load
anything it cannot score honestly, and the shipped plan set is complete."""

import json
from pathlib import Path

import pytest

from evaluation import manifest

DATASETS = Path(__file__).resolve().parents[1] / "datasets"


def write(tmp_path: Path, data: dict, files: list[str] = ()) -> Path:
    for name in files:
        (tmp_path / name).write_bytes(b"%PDF-1.4 test")
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(data))
    return path


VALID_CASE = {
    "id": "case-1",
    "file": "a.pdf",
    "tags": ["text", "clean"],
    "expected": {
        "meal_slots": [{"name": "Breakfast", "items": ["oats"]}],
        "targets": [{"name": "calories", "value": 1800, "unit": "kcal"}],
        "restrictions": [{"text": "no nuts", "kind": "allergy"}],
    },
}


def test_a_valid_manifest_loads(tmp_path):
    path = write(tmp_path, {"kind": "plans", "cases": [VALID_CASE]}, ["a.pdf"])
    loaded = manifest.load(path)
    assert [c.id for c in loaded.cases] == ["case-1"]
    assert loaded.cases[0].expected.restrictions[0].kind == "allergy"


def test_a_missing_manifest_is_an_error(tmp_path):
    with pytest.raises(manifest.ManifestError, match="no manifest"):
        manifest.load(tmp_path / "nope.json")


def test_invalid_json_is_an_error(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text("{not json")
    with pytest.raises(manifest.ManifestError, match="not valid JSON"):
        manifest.load(path)


def test_an_unknown_kind_is_an_error(tmp_path):
    path = write(tmp_path, {"kind": "receipts", "cases": []})
    with pytest.raises(manifest.ManifestError, match="kind must be one of"):
        manifest.load(path)


def test_a_mistyped_label_key_is_an_error(tmp_path):
    """AC-1: the failure mode this guards against — a typo silently dropping ground truth."""
    case = json.loads(json.dumps(VALID_CASE))
    case["expected"]["restrictions"][0]["knid"] = "allergy"
    path = write(tmp_path, {"kind": "plans", "cases": [case]}, ["a.pdf"])
    with pytest.raises(manifest.ManifestError, match="not a valid plans manifest"):
        manifest.load(path)


def test_a_missing_expected_block_is_an_error(tmp_path):
    case = json.loads(json.dumps(VALID_CASE))
    del case["expected"]
    path = write(tmp_path, {"kind": "plans", "cases": [case]}, ["a.pdf"])
    with pytest.raises(manifest.ManifestError):
        manifest.load(path)


def test_duplicate_case_ids_are_an_error(tmp_path):
    """Two cases with one id would overwrite each other in the evidence file."""
    path = write(tmp_path, {"kind": "plans", "cases": [VALID_CASE, VALID_CASE]}, ["a.pdf"])
    with pytest.raises(manifest.ManifestError, match="duplicate case ids"):
        manifest.load(path)


def test_a_referenced_file_that_does_not_exist_is_an_error(tmp_path):
    path = write(tmp_path, {"kind": "plans", "cases": [VALID_CASE]})
    with pytest.raises(manifest.ManifestError, match="files not found"):
        manifest.load(path)


def test_an_empty_meal_manifest_loads(tmp_path):
    """The meals set ships empty on purpose; that must not be an error (AC-12)."""
    path = write(tmp_path, {"kind": "meals", "cases": []})
    assert manifest.load(path).cases == []


# ---- The shipped sets ----


def test_the_plan_dataset_is_complete(tmp_path):
    """AC-2: 15 labelled plans covering text, scanned, clean and degraded."""
    loaded = manifest.load(DATASETS / "plans" / "manifest.json")
    assert len(loaded.cases) == 15
    tags = [set(c.tags) for c in loaded.cases]
    assert sum("text" in t for t in tags) == 10
    assert sum("scanned" in t for t in tags) == 5
    assert sum("degraded" in t for t in tags) >= 4
    assert sum("clean" in t for t in tags) >= 6


def test_every_plan_case_has_ground_truth():
    loaded = manifest.load(DATASETS / "plans" / "manifest.json")
    for case in loaded.cases:
        assert case.expected.meal_slots, case.id
        assert case.expected.restrictions, case.id


def test_the_plan_set_covers_the_allergies_the_report_names():
    """AC-4, TR-02: the safety-critical cases CONTEXT.md §9 AI-03 calls out."""
    loaded = manifest.load(DATASETS / "plans" / "manifest.json")
    allergies = " ".join(
        r.text.lower()
        for case in loaded.cases
        for r in case.expected.restrictions
        if r.kind == "allergy"
    )
    assert "nut" in allergies
    assert "milk" in allergies or "dairy" in allergies
    sodium = " ".join(r.text.lower() for case in loaded.cases for r in case.expected.restrictions)
    assert "salt" in sodium or "sodium" in sodium


def test_the_meal_dataset_is_the_size_the_report_asks_for():
    """AI-01, AI-02: at least 30 photos, single foods and mixed plates, each one credited."""
    loaded = manifest.load(DATASETS / "meals" / "manifest.json")
    assert len(loaded.cases) >= 30
    tags = {tag for case in loaded.cases for tag in case.tags}
    assert {"single_item", "multi_item"} <= tags
    credits = (DATASETS / "meals" / "CREDITS.md").read_text(encoding="utf-8")
    assert [case.id for case in loaded.cases if f"| {case.id} |" not in credits] == []
    readme = (DATASETS / "meals" / "README.md").read_text()
    assert "manifest.json" in readme
    assert "synonyms" in readme
