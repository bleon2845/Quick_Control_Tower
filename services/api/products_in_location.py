"""Mintsoft ``GET /api/Reports/ProductsInLocationReport``."""

from __future__ import annotations

from typing import Any

from services.api.base_api import BaseApiService
from services.config import require_mintsoft_config

PRODUCTS_IN_LOCATION_ENDPOINT = "/api/Reports/ProductsInLocationReport"


def fetch_products_in_location(
    client_id: int,
    *,
    warehouse_id: int | None = None,
    timeout: int = 120,
) -> list[dict[str, Any]]:
    """Current products in locations for a Mintsoft client."""
    base_url, api_key = require_mintsoft_config()
    api = BaseApiService(base_url=base_url, api_key=api_key, timeout=timeout)
    params: dict[str, Any] = {"ClientId": int(client_id)}
    if warehouse_id is not None:
        params["WarehouseId"] = int(warehouse_id)
    response = api.get(endpoint=PRODUCTS_IN_LOCATION_ENDPOINT, params=params)

    if response is None:
        return []

    rows: list[dict[str, Any]]
    if isinstance(response, list):
        rows = [row for row in response if isinstance(row, dict)]
    elif isinstance(response, dict):
        rows = []
        for key in ("Items", "items", "Data", "data", "Results", "results"):
            raw = response.get(key)
            if isinstance(raw, list):
                rows = [row for row in raw if isinstance(row, dict)]
                break
        if not rows:
            raise TypeError(
                f"Unexpected {PRODUCTS_IN_LOCATION_ENDPOINT} payload: {type(response)}"
            )
    else:
        raise TypeError(
            f"Unexpected {PRODUCTS_IN_LOCATION_ENDPOINT} payload: {type(response)}"
        )

    seen: set[Any] = set()
    unique: list[dict[str, Any]] = []
    for row in rows:
        pid = row.get("ProductInLocationId")
        key = pid if pid is not None else id(row)
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique
