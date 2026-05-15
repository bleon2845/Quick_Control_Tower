"""Valores seguros para serializar a JSON que PostgreSQL acepta como jsonb (sin NaN / inf)."""

from __future__ import annotations

import math
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pandas as pd


def sanitize_for_jsonb(obj: Any) -> Any:
    """Recursivo: NaN/NaT/inf → None; timestamps → ISO; tipos JSON nativos."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): sanitize_for_jsonb(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_for_jsonb(v) for v in obj]
    if isinstance(obj, bool):
        return obj
    try:
        if pd.api.types.is_scalar(obj) and pd.isna(obj):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(obj, pd.Timestamp):
        return None if pd.isna(obj) else obj.isoformat()
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, float):
        return None if math.isnan(obj) or math.isinf(obj) else obj
    if isinstance(obj, Decimal):
        if obj.is_nan():
            return None
        return float(obj)
    if isinstance(obj, (str, int)):
        return obj
    if isinstance(obj, (bytes, bytearray)):
        return obj.decode("utf-8", errors="replace")
    try:
        if hasattr(obj, "item"):
            return sanitize_for_jsonb(obj.item())
    except Exception:
        pass
    return str(obj)


def dumps_jsonb(row_dict: dict[str, Any]) -> str:
    """Serializa un dict de fila a texto JSON válido para ``CAST(... AS jsonb)``."""
    import json

    return json.dumps(sanitize_for_jsonb(row_dict), ensure_ascii=False, allow_nan=False)
