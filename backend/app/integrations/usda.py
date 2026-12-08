"""USDA FoodData Central integration (CONTEXT.md §7, FR-10, NFR-11).

`UsdaClient` is the contract Nutrition Lookup depends on; `FoodDataCentralClient` is the only
place in the codebase that talks HTTP to api.nal.usda.gov. Every transport, HTTP-status and
JSON problem is raised as `UsdaError` so callers never see vendor exceptions.
"""

from typing import Any, Protocol

import httpx

BASE_URL = "https://api.nal.usda.gov/fdc/v1"
# Generic-food datasets only: no "Branded" (US packaged products, FR-F1 is out of scope).
SEARCH_DATA_TYPES = ["Foundation", "SR Legacy", "Survey (FNDDS)"]
SEARCH_PAGE_SIZE = 5


class UsdaError(Exception):
    """FoodData Central could not answer (network, timeout, HTTP error, bad body)."""


class UsdaClient(Protocol):
    async def search_food(self, query: str) -> list[dict[str, Any]]:
        """Return candidate food records for a label (FR-10)."""
        ...

    async def get_nutrients(self, fdc_id: str) -> dict[str, Any]:
        """Return calories, protein, carbs and fat for one FoodData Central record (FR-10)."""
        ...


class FoodDataCentralClient:
    def __init__(
        self,
        api_key: str,
        timeout_seconds: float,
        base_url: str = BASE_URL,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._http = httpx.AsyncClient(
            base_url=base_url, timeout=timeout_seconds, transport=transport
        )

    async def _request(self, method: str, path: str, json_body: dict[str, Any] | None) -> Any:
        try:
            response = await self._http.request(
                method, path, params={"api_key": self._api_key}, json=json_body
            )
        except httpx.TimeoutException as exc:
            raise UsdaError(f"USDA request timeout: {exc}") from exc
        except httpx.HTTPError as exc:
            raise UsdaError(f"USDA request failed: {exc}") from exc
        if response.status_code >= 400:
            raise UsdaError(f"USDA answered HTTP {response.status_code}: {response.text[:200]}")
        try:
            return response.json()
        except ValueError as exc:
            raise UsdaError("USDA answered with a body that is not JSON") from exc

    async def search_food(self, query: str) -> list[dict[str, Any]]:
        """Search criteria go in a POST body on purpose: USDA's edge tier intermittently
        answers nginx 400 to any URL containing a parenthesis, and both the "Survey (FNDDS)"
        data type and user labels can contain one (specs/NUTRI-12.md finding 13)."""
        body = await self._request(
            "POST",
            "/foods/search",
            {"query": query, "dataType": SEARCH_DATA_TYPES, "pageSize": SEARCH_PAGE_SIZE},
        )
        foods = body.get("foods") if isinstance(body, dict) else None
        return list(foods) if isinstance(foods, list) else []

    async def get_nutrients(self, fdc_id: str) -> dict[str, Any]:
        body = await self._request("GET", f"/food/{fdc_id}", None)
        if not isinstance(body, dict):
            raise UsdaError("USDA food record is not an object")
        return body

    async def aclose(self) -> None:
        await self._http.aclose()
