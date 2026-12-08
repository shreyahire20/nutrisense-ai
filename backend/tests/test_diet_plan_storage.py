"""WP5-T02 – verifies AC-1 and AC-7 of specs/NUTRI-13.md (FR-18, SC-01): PDF detection by
magic bytes and file refs that never escape the caller's own folder."""

import uuid

from app.diet_plan.storage import delete_pdf, is_pdf, resolve_pdf, save_pdf
from tests.diet_plan_fakes import TWO_PAGE_PLAN


def test_is_pdf_magic():
    """WP5-T02 / AC-1: a PDF is recognised by its %PDF- header, not by extension or claim."""
    assert is_pdf(TWO_PAGE_PLAN)
    assert is_pdf(b"%PDF-1.7\n...")
    assert not is_pdf(b"\xff\xd8\xff\xe0 jpeg")
    assert not is_pdf(b"Diet plan as plain text")
    assert not is_pdf(b"")


def test_save_and_resolve_pdf_for_owner(tmp_path):
    user_id = uuid.uuid4()
    ref = save_pdf(tmp_path, user_id, TWO_PAGE_PLAN)
    assert ref.startswith(f"plans/{user_id}/") and ref.endswith(".pdf")
    path = resolve_pdf(tmp_path, user_id, ref)
    assert path is not None and path.read_bytes() == TWO_PAGE_PLAN
    delete_pdf(tmp_path, user_id, ref)
    assert resolve_pdf(tmp_path, user_id, ref) is None


def test_resolve_pdf_rejects_traversal_and_other_user(tmp_path):
    """WP5-T02 / AC-7, SC-01: another user's ref, traversal and unknown files resolve to None."""
    owner, other = uuid.uuid4(), uuid.uuid4()
    ref = save_pdf(tmp_path, owner, TWO_PAGE_PLAN)
    assert resolve_pdf(tmp_path, other, ref) is None
    assert resolve_pdf(tmp_path, owner, f"plans/{owner}/../{owner}/../../etc/passwd") is None
    assert resolve_pdf(tmp_path, owner, f"plans/{owner}/missing.pdf") is None
    assert resolve_pdf(tmp_path, owner, "") is None
    # a meal photo ref never resolves as a plan, even for its owner
    (tmp_path / "meals" / str(owner)).mkdir(parents=True)
    (tmp_path / "meals" / str(owner) / "x.jpg").write_bytes(b"x")
    assert resolve_pdf(tmp_path, owner, f"meals/{owner}/x.jpg") is None
