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
    highlight_cols = [str(c) for c in df.columns if str(c).startswith("highlight")]
    display_cols = [str(c) for c in df.columns if str(c) not in highlight_cols and not str(c).startswith("_")]

    rows: list[dict[str, Any]] = []
    for _, row in slice_df.iterrows():
        payload = {col: "" if pd.isna(row.get(col)) else str(row.get(col)) for col in display_cols}
        for col in highlight_cols:
            raw = row.get(col)
            payload[col] = bool(raw) and str(raw).strip().lower() not in {"", "false", "0", "nan"}
        rows.append(payload)

    return {
        "columns": display_cols,
        "rows": rows,
        "totalRows": total,
        "page": page,
        "pageSize": page_size,
    }


def series_card_colors(colors: dict[str, str]) -> dict[str, str]:
    return {str(k): str(v) for k, v in colors.items()}
