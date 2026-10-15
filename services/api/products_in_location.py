"""Mintsoft ``GET /api/Reports/ProductsInLocationReport``."""

from __future__ import annotations

from typing import Any

from services.api.base_api import BaseApiService
from services.config import require_mintsoft_config

PRODUCTS_IN_LOCATION_ENDPOINT = "/api/Reports/ProductsInLocationReport"
# Mintsoft returns at most 1000 rows unless PageNo advances.
_PAGE_SIZE = 1000
_MAX_PAGES = 25


def _rows_from_payload(response: Any) -> list[dict[str, Any]]:
    if response is None:
        return []
    if isinstance(response, list):
        return [row for row in response if isinstance(row, dict)]
    if isinstance(response, dict):
        for key in ("Items", "items", "Data", "data", "Results", "results"):
            raw = response.get(key)
            if isinstance(raw, list):
                return [row for row in raw if isinstance(row, dict)]
        raise TypeError(
            f"Unexpected {PRODUCTS_IN_LOCATION_ENDPOINT} payload: {type(response)}"
        )
    raise TypeError(
        f"Unexpected {PRODUCTS_IN_LOCATION_ENDPOINT} payload: {type(response)}"
    )


def merge_location_report_rows(pages: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Keep the first row for each ProductInLocationId across pages."""
    seen: set[Any] = set()
    unique: list[dict[str, Any]] = []
    for rows in pages:
        for row in rows:
            pid = row.get("ProductInLocationId")
            key = pid if pid is not None else id(row)
            if key in seen:
                continue
            seen.add(key)
            unique.append(row)
    return unique


def fetch_products_in_location(
    client_id: int,
    *,
    warehouse_id: int | None = None,
    timeout: int = 120,
) -> list[dict[str, Any]]:
    """Current products in locations for a Mintsoft client, all report pages."""
    base_url, api_key = require_mintsoft_config()
    api = BaseApiService(base_url=base_url, api_key=api_key, timeout=timeout)
    pages: list[list[dict[str, Any]]] = []
    seen: set[Any] = set()
    for page_no in range(1, _MAX_PAGES + 1):
        params: dict[str, Any] = {"ClientId": int(client_id), "PageNo": page_no}
        if warehouse_id is not None:
            params["WarehouseId"] = int(warehouse_id)
        rows = _rows_from_payload(
            api.get(endpoint=PRODUCTS_IN_LOCATION_ENDPOINT, params=params)
        )
        if not rows:
            break
        added = 0
        fresh: list[dict[str, Any]] = []
        for row in rows:
            pid = row.get("ProductInLocationId")
            key = pid if pid is not None else id(row)
            if key in seen:
                continue
            seen.add(key)
            fresh.append(row)
            added += 1
        pages.append(fresh)
        if added == 0 or len(rows) < _PAGE_SIZE:
            break
    return merge_location_report_rows(pages)
