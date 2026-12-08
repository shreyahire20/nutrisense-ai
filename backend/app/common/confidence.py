"""Confidence handling shared by both AI pipelines (FR-06, FR-19, NFR-05, UT-04). Detected
items at or above the threshold are pre-selected on the review screen; anything below is shown
but must be tapped in explicitly. Single constants so WP8 (AI-01, AI-03) can tune them without
touching either flow."""

from typing import Literal

CONFIDENCE_THRESHOLD = 0.6
HIGH_CONFIDENCE = 0.8

ConfidenceBand = Literal["high", "medium", "low"]


def is_selected(confidence: float) -> bool:
    return confidence >= CONFIDENCE_THRESHOLD


def confidence_band(confidence: float) -> ConfidenceBand:
    if confidence >= HIGH_CONFIDENCE:
        return "high"
    if confidence >= CONFIDENCE_THRESHOLD:
        return "medium"
    return "low"
