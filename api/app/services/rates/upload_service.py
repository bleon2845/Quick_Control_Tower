"""Rates file upload — template, preview, master replace."""

from __future__ import annotations

import io
from typing import Any

import pandas as pd

from services.easypost_rates_service import (
    dataframe_to_excel_bytes,
    empty_template_dataframe,
    read_rates_file,
    replace_master_rates,
)

TEMPLATE_FILENAME = "easypost_rates_plantilla.xlsx"
TEMPLATE_SHEET = "Plantilla"


def get_template_bytes() -> tuple[bytes, str]:
    content = dataframe_to_excel_bytes(empty_template_dataframe(), sheet_name=TEMPLATE_SHEET)
    return content, TEMPLATE_FILENAME


def preview_rates_file(file_bytes: bytes, *, filename: str = "") -> dict[str, Any]:
    file_obj = io.BytesIO(file_bytes)
    file_obj.name = filename
    df = read_rates_file(file_obj)
    preview = df.head(10).replace({pd.NA: None})
    return {
        "rowCount": len(df),
        "preview": preview.to_dict(orient="records"),
        "columns": list(df.columns),
    }


def commit_master_rates(file_bytes: bytes, *, filename: str = "") -> dict[str, Any]:
    file_obj = io.BytesIO(file_bytes)
    file_obj.name = filename
    df = read_rates_file(file_obj)

    def progress(done: int, total: int) -> None:
        del done, total

    rows = replace_master_rates(df, progress=progress)
    return {"rows": rows, "rowCount": rows}
