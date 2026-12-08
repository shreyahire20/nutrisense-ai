"""WP1-T07 – verifies AC-7 (NFR-11): one sub-package per C4 Level 3 component,
each mounted under /api/v1/<name>, and Protocol-only stubs for the external integrations."""

from pathlib import Path

import pytest
from typing_extensions import is_protocol

from app.main import create_app

COMPONENTS = ["auth", "meal_photo", "diet_plan", "nutrition_lookup", "quick_tap", "checklist_log"]


@pytest.mark.parametrize("component", COMPONENTS)
def test_component_router_mounted(component):
    """WP1-T07 / AC-7: each component router is mounted under /api/v1/<component>."""
    paths = create_app().openapi()["paths"]
    assert any(path.startswith(f"/api/v1/{component}/") for path in paths), sorted(paths)


def test_gemini_integration_is_isolated():
    """WP1-T07 / AC-7, NFR-11 (updated by NUTRI-11 AC-9): the Gemini contract is a Protocol and
    the vendor SDK is imported only inside app/integrations/gemini.py."""
    from app.integrations import gemini

    assert is_protocol(gemini.GeminiClient)
    app_dir = Path(gemini.__file__).resolve().parents[1]
    offenders = [
        path.relative_to(app_dir)
        for path in app_dir.rglob("*.py")
        if path != Path(gemini.__file__).resolve()
        and "google.genai" in path.read_text()
        or path != Path(gemini.__file__).resolve()
        and "from google" in path.read_text()
    ]
    assert offenders == [], offenders


def test_usda_integration_is_isolated():
    """WP1-T07 / AC-7, NFR-11 (updated by NUTRI-12 AC-9): the USDA contract is a Protocol and
    HTTP to FoodData Central lives only in app/integrations/usda.py."""
    from app.integrations import usda

    assert is_protocol(usda.UsdaClient)
    usda_file = Path(usda.__file__).resolve()
    app_dir = usda_file.parents[1]
    offenders = [
        path.relative_to(app_dir)
        for path in app_dir.rglob("*.py")
        if path != usda_file
        and ("import httpx" in path.read_text() or "api.nal.usda.gov" in path.read_text())
    ]
    assert offenders == [], offenders


def test_pypdf_is_isolated_in_diet_plan_pdf_text():
    """NUTRI-13 AC-11, NFR-11: the PDF library is imported only inside app/diet_plan/pdf_text.py
    so storage/vendor swaps stay local to one module."""
    from app.diet_plan import pdf_text

    app_dir = Path(pdf_text.__file__).resolve().parents[1]
    offenders = [
        path.relative_to(app_dir)
        for path in app_dir.rglob("*.py")
        if path != Path(pdf_text.__file__).resolve() and "pypdf" in path.read_text()
    ]
    assert offenders == []
