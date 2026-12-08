"""Re-export: the confidence constants moved to `app.common.confidence` in WP5 so the diet-plan
parser shares them without importing the meal pipeline (NFR-11)."""

from app.common.confidence import (
    CONFIDENCE_THRESHOLD,
    HIGH_CONFIDENCE,
    ConfidenceBand,
    confidence_band,
    is_selected,
)

__all__ = [
    "CONFIDENCE_THRESHOLD",
    "HIGH_CONFIDENCE",
    "ConfidenceBand",
    "confidence_band",
    "is_selected",
]
