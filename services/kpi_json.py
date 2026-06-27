"""JSON-safe serialization for KPI API responses."""

from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd


def _clean_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (np.floating, float)):
        if math.isnan(value) or math.isinf(value):
            return None
        return float(value)
    if isinstance(value, (np.integer, int)):
        return int(value)
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat() if hasattr(value, "isoformat") else str(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, str):
        return value
    return value


def dataframe_to_records(df: pd.DataFrame | None, *, limit: int | None = 2000) -> list[dict[str, Any]]:
    if df is None or df.empty:
        return []
    view = df.head(limit) if limit else df
    records: list[dict[str, Any]] = []
    for row in view.to_dict(orient="records"):
        records.append({str(k): _clean_value(v) for k, v in row.items()})
    return records


def summary_dict(data: dict[str, Any]) -> dict[str, Any]:
    return {k: _clean_value(v) for k, v in data.items()}
