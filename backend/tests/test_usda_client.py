"""WP4-T01 – verifies AC-1 of specs/NUTRI-12.md (FR-10, NFR-11): the FoodData Central client
builds the documented search request and turns every transport/HTTP/JSON problem into UsdaError.
The network is replaced by httpx.MockTransport; no real USDA call is made."""

import json
from pathlib import Path

import httpx
import pytest

from app.integrations.usda import SEARCH_DATA_TYPES, FoodDataCentralClient, UsdaError

FIXTURES = Path(__file__).parent / "fixtures"


def client_with(handler) -> FoodDataCentralClient:
    return FoodDataCentralClient(
        api_key="k-123", timeout_seconds=1.5, transport=httpx.MockTransport(handler)
    )


async def test_search_food_posts_criteria_as_json_body():
    """AC-1: the search criteria travel in a POST body, never in the query string. USDA's edge
    tier intermittently answers nginx 400 to any URL containing a parenthesis – and the data
    type "Survey (FNDDS)" has two (specs/NUTRI-12.md finding 13). Only the key stays in the URL."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, text=(FIXTURES / "usda_search_chicken.json").read_text())

    foods = await client_with(handler).search_food("grilled chicken")

    assert [f["fdcId"] for f in foods] == [2646170, 171077]
    request = seen[0]
    assert request.method == "POST"
    assert request.url.host == "api.nal.usda.gov"
    assert request.url.path == "/fdc/v1/foods/search"
    assert dict(request.url.params) == {"api_key": "k-123"}
    assert "(" not in str(request.url) and ")" not in str(request.url)
    assert json.loads(request.content) == {
        "query": "grilled chicken",
        "dataType": SEARCH_DATA_TYPES,
        "pageSize": 5,
    }
    assert SEARCH_DATA_TYPES == ["Foundation", "SR Legacy", "Survey (FNDDS)"]


async def test_search_food_keeps_parentheses_out_of_the_url():
    """AC-1: a label the user corrected to something with parentheses is still safe."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"foods": []})

    await client_with(handler).search_food("rice (white)")

    assert "(" not in str(seen[0].url)
    assert json.loads(seen[0].content)["query"] == "rice (white)"


async def test_search_food_wraps_http_error():
    """AC-1: a non-2xx answer (e.g. quota exhausted) is a UsdaError, not an httpx exception."""

    def handler(request):
        return httpx.Response(429, json={"error": {"code": "OVER_RATE_LIMIT"}})

    with pytest.raises(UsdaError, match="429"):
        await client_with(handler).search_food("rice")


async def test_search_food_wraps_timeout():
    """AC-1: transport timeouts surface as UsdaError."""

    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(UsdaError, match="timeout"):
        await client_with(handler).search_food("rice")


async def test_search_food_wraps_bad_json():
    """AC-1: an HTML maintenance page or truncated body is a UsdaError."""

    def handler(request):
        return httpx.Response(200, text="<html>maintenance</html>")

    with pytest.raises(UsdaError, match="JSON"):
        await client_with(handler).search_food("rice")


async def test_search_food_returns_empty_list_when_no_foods():
    """AC-1: a well-formed answer without hits is an empty list, not an error."""

    def handler(request):
        return httpx.Response(200, json={"totalHits": 0})

    assert await client_with(handler).search_food("zzz") == []


def test_fixture_files_are_valid_json():
    for path in FIXTURES.glob("usda_*.json"):
        json.loads(path.read_text())
