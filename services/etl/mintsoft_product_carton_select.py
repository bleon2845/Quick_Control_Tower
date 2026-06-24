"""Selección del cartón más reciente por ``LastUpdated`` y campos de producto."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd

from services.etl.json_safe import sanitize_for_jsonb


def _normalize_keys(row: dict[str, Any]) -> dict[str, Any]:
    return {
        str(k).strip().replace(".", "_").upper(): v
        for k, v in row.items()
    }


def _first_present(norm: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        val = norm.get(key)
        if val is not None and not (isinstance(val, float) and pd.isna(val)):
            return val
    return None


def carton_last_updated_ts(carton: dict[str, Any]) -> pd.Timestamp:
    norm = _normalize_keys(carton)
    raw = _first_present(norm, "LASTUPDATED", "LAST_UPDATED", "UPDATED", "MODIFIED")
    ts = pd.to_datetime(raw, utc=True, errors="coerce")
    if pd.isna(ts):
        return pd.Timestamp("1970-01-01", tz="UTC")
    return ts


def pick_latest_carton(cartons: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Devuelve el cartón con ``LastUpdated`` más reciente."""
    if not cartons:
        return None
    return max(cartons, key=carton_last_updated_ts)


def _sql_value(val: object) -> object:
    if val is None:
        return None
    try:
        if pd.isna(val):
            return None
    except TypeError:
        pass
    return val


def _dumps_json_value(val: object) -> str | None:
    if val is None:
        return None
    return json.dumps(sanitize_for_jsonb(val), ensure_ascii=False, allow_nan=False)


def extract_pallet_sizes(product: dict[str, Any]) -> str | None:
    """``PalletSizes`` tal como viene de ``/api/Product/List`` (JSON para columna jsonb)."""
    raw = None
    for key in ("PalletSizes", "palletSizes", "PALLETSIZES"):
        if key in product and _sql_value(product[key]) is not None:
            raw = product[key]
            break
    if raw is None:
        pnorm = _normalize_keys(product)
        raw = _first_present(pnorm, "PALLETSIZES")
    return _dumps_json_value(raw)
