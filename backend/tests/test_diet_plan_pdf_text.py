"""WP5-T01 – verifies AC-3 and AC-10 of specs/NUTRI-13.md (FR-19, FR-20): text-layer
extraction and scanned-PDF detection."""

import pytest

from app.diet_plan.pdf_text import MIN_TEXT_CHARS, PdfError, extract_text, has_text_layer
from tests.diet_plan_fakes import TWO_PAGE_PLAN, blank_pdf, text_pdf


def test_extract_text_pages():
    """AC-3: one string per page, containing the page's text."""
    pages = extract_text(TWO_PAGE_PLAN)
    assert len(pages) == 2
    assert "protein 110 g" in pages[0]
    assert "NUT ALLERGY" in pages[1]


def test_extract_text_blank_pages_are_empty():
    pages = extract_text(blank_pdf(2))
    assert len(pages) == 2
    assert all(page.strip() == "" for page in pages)


def test_has_text_layer_threshold():
    """AC-3: a document has a text layer when any page has >= MIN_TEXT_CHARS non-whitespace."""
    assert has_text_layer(["", "x" * MIN_TEXT_CHARS])
    assert not has_text_layer(["", " ".join("x" * (MIN_TEXT_CHARS - 1))])
    assert not has_text_layer([])
    assert has_text_layer(extract_text(TWO_PAGE_PLAN))
    assert not has_text_layer(extract_text(blank_pdf()))


def test_short_header_only_does_not_count():
    assert not has_text_layer(extract_text(text_pdf([["Diet plan"]])))


def test_extract_text_rejects_garbage():
    """AC-10: bytes that are not a readable PDF raise PdfError, not a library exception."""
    with pytest.raises(PdfError):
        extract_text(b"%PDF-1.4\nthis is not really a pdf")
