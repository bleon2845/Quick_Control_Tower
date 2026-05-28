"""
Cliente Mintsoft: listado de clientes (GET /api/Client).
"""

from __future__ import annotations

from typing import Any

from services.api.base_api import BaseApiService
from services.config import require_mintsoft_config

CLIENT_LIST_ENDPOINT = "/api/Client"


def fetch_all_clients(*, timeout: int = 120) -> list[dict[str, Any]]:
    """
    Obtiene todos los clientes desde Mintsoft.

    Returns:
        Lista de dicts con la forma devuelta por la API (campo ``ID``, ``Active``, etc.).
    """
    base_url, api_key = require_mintsoft_config()
    api = BaseApiService(base_url=base_url, api_key=api_key, timeout=timeout)
    response = api.get(endpoint=CLIENT_LIST_ENDPOINT)

    if response is None:
        return []

    if not isinstance(response, list):
        raise TypeError(
            f"Respuesta inesperada de {CLIENT_LIST_ENDPOINT}: se esperaba list, recibió {type(response)}"
        )

    out: list[dict[str, Any]] = []
    for row in response:
        if isinstance(row, dict):
            out.append(row)
    return out


def fetch_active_client_ids(*, timeout: int = 120) -> list[int]:
    """IDs Mintsoft con ``Active == 'Y'`` (consulta en vivo a la API)."""
    ids: list[int] = []
    for row in fetch_all_clients(timeout=timeout):
        if str(row.get("Active", "")).strip().upper() == "Y":
            mid = row.get("ID")
            if mid is not None:
                ids.append(int(mid))
    return sorted(set(ids))


def get_active_client_ids(*, prefer_db: bool = True) -> list[int]:
    """
    IDs de clientes activos (``Active = 'Y'``).

    Por defecto lee desde PostgreSQL (``mintsoft_client``) tras el sync diario;
    si la tabla está vacía o falla la conexión, consulta la API en vivo.
    """
    if prefer_db:
        try:
            from services.etl.sync_mintsoft_clients import get_active_client_ids_from_db

            ids = get_active_client_ids_from_db()
            if ids:
                return ids
        except Exception:
            pass
    return fetch_active_client_ids()
