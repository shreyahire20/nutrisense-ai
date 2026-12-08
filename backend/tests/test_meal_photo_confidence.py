"""UT-04 – verifies AC-3 of specs/NUTRI-11.md (FR-06, NFR-05): confidence threshold handling.
High-confidence items are pre-selected; low-confidence ones are surfaced for explicit choice."""

from app.meal_photo.confidence import CONFIDENCE_THRESHOLD, confidence_band, is_selected


def test_high_confidence_selected():
    """UT-04 / AC-3: confidence at or above the threshold is pre-selected."""
    assert is_selected(0.95) is True


def test_low_confidence_not_selected():
    """UT-04 / AC-3: confidence below the threshold is never auto-accepted."""
    assert is_selected(0.2) is False


def test_threshold_boundary():
    """UT-04 / AC-3: the boundary itself counts as selected; just below does not."""
    assert CONFIDENCE_THRESHOLD == 0.6
    assert is_selected(0.6) is True
    assert is_selected(0.5999) is False


def test_confidence_band():
    """UT-04 / AC-11: bands drive the badge shown to the user (NFR-05)."""
    assert confidence_band(0.8) == "high"
    assert confidence_band(0.79) == "medium"
    assert confidence_band(0.6) == "medium"
    assert confidence_band(0.59) == "low"
