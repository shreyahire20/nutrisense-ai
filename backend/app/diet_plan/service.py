"""Extraction orchestration for the Diet Plan Parser (FR-19, FR-20): decide between the text
layer and the multimodal fallback, call Gemini through the protocol, and shape the answer for
review with ids, bands and the scanned-document flag (NFR-05)."""

import uuid
from typing import Literal

from app.common.confidence import confidence_band
from app.diet_plan import pdf_text
from app.diet_plan.schemas import (
    ExtractedItemOut,
    ExtractedRestrictionOut,
    ExtractedSlotOut,
    ExtractedTargetOut,
)
from app.diet_plan.storage import PDF_MIME
from app.integrations.gemini import DietPlanExtraction, GeminiClient

Source = Literal["text", "scanned"]

# A scanned plan is read from pixels, so every rule is trusted a little less than the same rule
# read from a text layer (FR-20 "flagged lower-confidence"). One constant, tunable after AI-03.
SCANNED_CONFIDENCE_FACTOR = 0.8
SCANNED_WARNING = "Read from a scanned document – please check every rule carefully."


async def extract(data: bytes, gemini: GeminiClient) -> tuple[DietPlanExtraction, Source]:
    """Text layer when the PDF has one (AC-3), else the PDF itself, multimodally (AC-4).
    Raises `pdf_text.PdfError` or `GeminiError`; the router maps both to 503."""
    pages = pdf_text.extract_text(data)
    if pdf_text.has_text_layer(pages):
        text = "\f".join(pages)
        return await gemini.extract_diet_plan(text.encode("utf-8"), "text/plain"), "text"
    return await gemini.extract_diet_plan(data, PDF_MIME), "scanned"


def _new_id() -> str:
    return uuid.uuid4().hex


def _adjusted(confidence: float, source: Source) -> float:
    return confidence * SCANNED_CONFIDENCE_FACTOR if source == "scanned" else confidence


def shape_slots(extraction: DietPlanExtraction, source: Source) -> list[ExtractedSlotOut]:
    out = []
    for slot in extraction.meal_slots:
        conf = _adjusted(slot.confidence, source)
        items = []
        for item in slot.items:
            item_conf = _adjusted(item.confidence, source)
            items.append(
                ExtractedItemOut(
                    id=_new_id(),
                    text=item.text,
                    confidence=item_conf,
                    confidence_band=confidence_band(item_conf),
                )
            )
        out.append(
            ExtractedSlotOut(
                id=_new_id(),
                name=slot.name,
                time_hint=slot.time_hint,
                items=items,
                confidence=conf,
                confidence_band=confidence_band(conf),
            )
        )
    return out


def shape_targets(extraction: DietPlanExtraction, source: Source) -> list[ExtractedTargetOut]:
    out = []
    for target in extraction.targets:
        conf = _adjusted(target.confidence, source)
        out.append(
            ExtractedTargetOut(
                id=_new_id(),
                name=target.name,
                value=target.value,
                unit=target.unit,
                confidence=conf,
                confidence_band=confidence_band(conf),
            )
        )
    return out


def shape_restrictions(
    extraction: DietPlanExtraction, source: Source
) -> list[ExtractedRestrictionOut]:
    out = []
    for restriction in extraction.restrictions:
        conf = _adjusted(restriction.confidence, source)
        out.append(
            ExtractedRestrictionOut(
                id=_new_id(),
                text=restriction.text,
                kind=restriction.kind,
                confidence=conf,
                confidence_band=confidence_band(conf),
            )
        )
    return out


def warnings_for(source: Source) -> list[str]:
    return [SCANNED_WARNING] if source == "scanned" else []
