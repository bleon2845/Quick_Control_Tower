"""Mintsoft ``GET /api/Warehouse/{WarehouseId}/Location/ALL``."""

from __future__ import annotations

from typing import Any

from services.api.base_api import BaseApiService
from services.config import require_mintsoft_config

# Bodega USA usada por el mapa de Storage. El corte no entra al scheduler.
WAREHOUSE_ID = 3


def warehouse_locations_endpoint(warehouse_id: int = WAREHOUSE_ID) -> str:
    return f"/api/Warehouse/{int(warehouse_id)}/Location/ALL"


def fetch_warehouse_locations(
    warehouse_id: int = WAREHOUSE_ID,
    *,
    timeout: int = 180,
) -> list[dict[str, Any]]:
    """Full location catalog for one Mintsoft warehouse."""
    base_url, api_key = require_mintsoft_config()
    api = BaseApiService(base_url=base_url, api_key=api_key, timeout=timeout)
    response = api.get(endpoint=warehouse_locations_endpoint(warehouse_id))
    if isinstance(response, list):
        return [row for row in response if isinstance(row, dict)]
    if isinstance(response, dict):
        for key in ("Items", "items", "Data", "data", "Results", "results"):
            raw = response.get(key)
            if isinstance(raw, list):
                return [row for row in raw if isinstance(row, dict)]
    raise TypeError(
        f"Unexpected {warehouse_locations_endpoint(warehouse_id)} payload: {type(response).__name__}"
    )
