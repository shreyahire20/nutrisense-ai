"""AT-01 – verifies AC-7, AC-8, AC-9 of specs/NUTRI-17.md: the final Phase 1 acceptance check.

CONTEXT.md §9 AT-01 asks for "100% Must-have coverage; no blocker", evidenced by a traceability
matrix. This turns that from a claim into a suite: every Must-have requirement must name tests
that exist, and `docs/ACCEPTANCE.md` must be the matrix generated from the same data.

What this does *not* do is re-run the whole test suite. It asserts the map is complete and
honest; running the tests is `pytest`, and the map points at them by path.
"""

from pathlib import Path

import pytest

from tests.acceptance_matrix import (
    ALL,
    MUST_HAVE_FRS,
    RELEASE_GATE_NFRS,
    Status,
)

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent

BY_ID = {requirement.id: requirement for requirement in ALL}


def resolve(evidence: str) -> Path:
    """Evidence is a path relative to the backend, or to the repository root for e2e/docs."""
    node = evidence.split("::")[0]
    backend_path = BACKEND / node
    return backend_path if backend_path.exists() else ROOT / node


# ---- The map is complete (AC-7, AC-8) ----


@pytest.mark.parametrize("requirement_id", MUST_HAVE_FRS)
def test_every_must_have_requirement_is_in_the_matrix(requirement_id):
    """AC-7: a Must-have with no row is a Must-have nobody checked."""
    assert requirement_id in BY_ID, f"{requirement_id} has no acceptance evidence"


@pytest.mark.parametrize("requirement_id", RELEASE_GATE_NFRS)
def test_every_release_gate_nfr_is_in_the_matrix(requirement_id):
    """AC-8."""
    assert requirement_id in BY_ID, f"{requirement_id} has no acceptance evidence"


def test_the_matrix_has_no_duplicate_requirements():
    ids = [requirement.id for requirement in ALL]
    assert len(ids) == len(set(ids)), [i for i in ids if ids.count(i) > 1]


# ---- The evidence exists (AC-7) ----


@pytest.mark.parametrize("requirement", ALL, ids=[requirement.id for requirement in ALL])
def test_every_requirement_names_evidence_that_exists(requirement):
    """A matrix pointing at a test file that was renamed is worse than no matrix."""
    assert requirement.evidence, f"{requirement.id} names no evidence"
    missing = [e for e in requirement.evidence if not resolve(e).exists()]
    assert missing == [], f"{requirement.id} points at files that do not exist: {missing}"


@pytest.mark.parametrize("requirement", ALL, ids=[requirement.id for requirement in ALL])
def test_a_requirement_that_is_not_fully_met_explains_why(requirement):
    """AC-8: 'conditional' or 'not met' without a reason is just a shrug."""
    if requirement.status is not Status.MET:
        assert requirement.note.strip(), f"{requirement.id} is {requirement.status} with no note"


# ---- The gate itself ----


def test_no_must_have_requirement_is_unmet():
    """AT-01's exit criterion: 100% Must-have coverage, no blocker.

    A Must-have FR marked `not met` is a blocker and fails acceptance. `conditional` does not:
    it means the application does its part and something outside it — a third-party API's
    latency, a test set that needs photographs — qualifies the end-to-end result. Each one
    carries its reason, and they are listed in docs/ACCEPTANCE.md for the reader to weigh.
    """
    blockers = [(r.id, r.note) for r in ALL if r.id in MUST_HAVE_FRS and r.status is Status.NOT_MET]
    assert blockers == [], f"Must-have requirements not met: {blockers}"


def test_the_unmet_release_gate_nfrs_are_the_ones_we_know_about():
    """Pins the known gaps so a *new* one cannot appear unnoticed.

    NFR-01 is the one failing release-gate requirement: photos took a median 6.0 s against the
    5 s budget in December 2026. NFR-03 was unmet until it was re-measured, and is now
    conditional. If this test fails with another id in the list, something regressed.
    """
    not_met = sorted(r.id for r in ALL if r.id in RELEASE_GATE_NFRS and r.status is Status.NOT_MET)
    assert not_met == ["NFR-01"], not_met


def test_the_conditional_requirements_are_the_ones_we_know_about():
    conditional = sorted(r.id for r in ALL if r.status is Status.CONDITIONAL)
    assert conditional == ["NFR-03", "NFR-05", "NFR-08"], conditional


# ---- The document matches the map (AC-9) ----


def test_the_acceptance_document_is_generated_and_current():
    """AC-9: docs/ACCEPTANCE.md must be what the generator produces from the matrix now.

    Regenerate with:  uv run python scripts/write_acceptance.py
    """
    from scripts.write_acceptance import render

    document = ROOT / "docs" / "ACCEPTANCE.md"
    assert document.exists(), "run scripts/write_acceptance.py"
    assert document.read_text() == render(), (
        "docs/ACCEPTANCE.md is out of date with tests/acceptance_matrix.py — "
        "regenerate it with `uv run python scripts/write_acceptance.py`"
    )
