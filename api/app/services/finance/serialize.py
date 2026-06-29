"""Serialize pandas / service outputs to JSON-friendly payloads."""

from __future__ import annotations

from typing import Any

import pandas as pd


def _safe_float(value: object) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def df_page_payload(
    df: pd.DataFrame,
    *,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    if df is None or df.empty:
        return {
            "columns": [],
            "rows": [],
            "totalRows": 0,
            "page": page,
            "pageSize": page_size,
        }

    total = len(df)
    start = max(0, (page - 1) * page_size)
    end = start + page_size
    slice_df = df.iloc[start:end]

    rows: list[dict[str, str]] = []
    for _, row in slice_df.iterrows():
        rows.append({str(k): "" if pd.isna(v) else str(v) for k, v in row.items()})

    return {
        "columns": [str(c) for c in df.columns],
        "rows": rows,
        "totalRows": total,
        "page": page,
        "pageSize": page_size,
    }


def series_card_colors(colors: dict[str, str]) -> dict[str, str]:
    return {str(k): str(v) for k, v in colors.items()}
