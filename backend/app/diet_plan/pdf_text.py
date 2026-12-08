"""Text-layer extraction for diet-plan PDFs (FR-19) and scanned-document detection (FR-20).
The only module that imports `pypdf` (specs/NUTRI-13.md AC-11)."""

import logging

log = logging.getLogger(__name__)

# A page "has text" when at least this many non-whitespace characters come out of it; fewer
# means a header over scanned images at best, so the multimodal path reads the pixels instead.
MIN_TEXT_CHARS = 40


class PdfError(Exception):
    """The bytes are not a PDF pypdf can open; the API maps it to 503."""


def extract_text(data: bytes) -> list[str]:
    """One string per page, in order. Pages without a text layer yield an empty string."""
    from io import BytesIO

    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(data), strict=False)
        return [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:  # pypdf raises a wide family of errors for damaged files
        log.warning("pypdf could not read document: %s: %s", type(exc).__name__, exc)
        raise PdfError(f"{type(exc).__name__}: {exc}") from exc


def has_text_layer(pages: list[str]) -> bool:
    return any(len("".join(page.split())) >= MIN_TEXT_CHARS for page in pages)
