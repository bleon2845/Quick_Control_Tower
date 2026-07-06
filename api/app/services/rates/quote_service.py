"""Rates quoting — immediate, weekly, export, FedEx validation."""

from __future__ import annotations

import io
from typing import Any, Callable

import pandas as pd

from services.constants.easypost_constants import RUN_TYPE_IMMEDIATE, RUN_TYPE_WEEKLY
from services.easypost_rates_service import (
    dataframe_to_excel_bytes,
    load_quotes_for_run,
    persist_quote_run,
    quote_dataframe,
    quotes_to_export_dataframe,
    read_rates_file,
    run_weekly_master_quotes,
    validate_fedex_account,
)

ProgressCallback = Callable[[int, int], None]
CarrierFilter = str

EXPORT_SHEET = "Cotizacion"


def normalize_carrier_filter(carrier_filter: str) -> str:
    value = (carrier_filter or "Todos").strip()
    if value not in ("Todos", "FedEx"):
        raise ValueError('carrierFilter debe ser "Todos" o "FedEx"')
    return value


def validate_fedex() -> dict[str, Any]:
    return validate_fedex_account()


def quote_immediate_from_bytes(
    file_bytes: bytes,
    *,
    filename: str = "",
    carrier_filter: str = "Todos",
    progress: ProgressCallback | None = None,
) -> dict[str, Any]:
    carrier = normalize_carrier_filter(carrier_filter)
    file_obj = io.BytesIO(file_bytes)
    file_obj.name = filename
    df = read_rates_file(file_obj)
    records = quote_dataframe(df, carrier_filter=carrier, progress=progress)
    run_id = persist_quote_run(
        records,
        run_type=RUN_TYPE_IMMEDIATE,
        carrier_filter=carrier,
        input_row_count=len(df),
    )
    export_df = quotes_to_export_dataframe(records)
    preview = export_df.head(50).replace({pd.NA: None})
    return {
        "runId": run_id,
        "inputRowCount": len(df),
        "quoteRowCount": len(records),
        "preview": preview.to_dict(orient="records"),
        "exportFilename": "easypost_cotizacion_inmediata.xlsx",
    }


def run_weekly_quotes(
    *,
    carrier_filter: str = "FedEx",
    progress: ProgressCallback | None = None,
) -> dict[str, Any]:
    carrier = normalize_carrier_filter(carrier_filter)
    result = run_weekly_master_quotes(carrier_filter=carrier, progress=progress)
    return {
        "runId": result["run_id"],
        "inputRowCount": result["input_row_count"],
        "quoteRowCount": result["quote_row_count"],
    }


def export_run_quotes(run_id: int) -> tuple[bytes, str]:
    quotes_df = load_quotes_for_run(run_id)
    if quotes_df.empty:
        raise ValueError("La corrida no tiene filas de cotización.")
    content = dataframe_to_excel_bytes(quotes_df, sheet_name=EXPORT_SHEET)
    return content, f"easypost_cotizacion_run_{run_id}.xlsx"


def export_immediate_preview_records(records: list[dict[str, Any]]) -> bytes:
    export_df = quotes_to_export_dataframe(records)
    return dataframe_to_excel_bytes(export_df, sheet_name=EXPORT_SHEET)
