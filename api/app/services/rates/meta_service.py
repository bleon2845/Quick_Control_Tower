"""Rates metadata — master row count and saved quote runs."""

from __future__ import annotations

from typing import Any

import pandas as pd

from services.easypost_rates_service import count_master_rates, format_run_label, list_quote_runs

CarrierFilter = str


def _serialize_run_row(row: pd.Series) -> dict[str, Any]:
    started = row.get("started_at")
    completed = row.get("completed_at")
    return {
        "id": int(row["id"]),
        "label": format_run_label(row),
        "runType": str(row.get("run_type") or ""),
        "carrierFilter": str(row.get("carrier_filter") or ""),
        "status": str(row.get("status") or ""),
        "inputRowCount": int(row.get("input_row_count") or 0),
        "quoteRowCount": int(row.get("quote_row_count") or 0),
        "startedAt": started.isoformat() if hasattr(started, "isoformat") else str(started),
        "completedAt": completed.isoformat() if hasattr(completed, "isoformat") else (
            str(completed) if completed is not None else None
        ),
        "errorMessage": row.get("error_message"),
    }


def build_rates_meta(*, runs_limit: int = 100) -> dict[str, Any]:
    master_count = count_master_rates()
    runs_df = list_quote_runs(limit=runs_limit)
    runs = [_serialize_run_row(row) for _, row in runs_df.iterrows()]
    return {
        "masterRowCount": master_count,
        "runs": runs,
    }
