"""
Mintsoft product cartons — ``GET /api/Product/{id}/Cartons``.
"""

from __future__ import annotations

from typing import Any

from services.api.base_api import BaseApiService
from services.config import require_mintsoft_config


def fetch_cartons_for_product(
    product_id: int,
    *,
    timeout: int = 90,
) -> list[dict[str, Any]]:
    """Todas las cajas configuradas para un producto."""
    base_url, api_key = require_mintsoft_config()
    api = BaseApiService(base_url=base_url, api_key=api_key, timeout=timeout)
    endpoint = f"/api/Product/{int(product_id)}/Cartons"
    response = api.get(endpoint=endpoint)

    if response is None:
        return []

    if isinstance(response, list):
        return [row for row in response if isinstance(row, dict)]

    if isinstance(response, dict):
        for key in ("Cartons", "cartons", "Items", "items", "Data", "data"):
            raw = response.get(key)
            if isinstance(raw, list):
                return [row for row in raw if isinstance(row, dict)]

    raise TypeError(
        f"Respuesta inesperada de {endpoint}: se esperaba list, recibió {type(response)}"
    )
