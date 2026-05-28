"""Carga y búsqueda de inventario por código de barras."""

from __future__ import annotations

import io
from typing import Any

import pandas as pd

from services.loader import load_csv, normalize_columns

_BARCODE_COLUMN_CANDIDATES = (
    "BARCODE",
    "CODIGO_BARRAS",
    "CODIGO_DE_BARRAS",
    "EAN",
    "UPC",
    "EAN_BARCODE",
    "UPC_BARCODE",
    "GTIN",
    "SKU",
    "ITEM_SKU",
    "PRODUCT_CODE",
    "CODIGO",
    "CODE",
)

_CODE_COLUMN_CANDIDATES = (
    "CODE",
    "CODIGO",
    "SKU",
    "ITEM_SKU",
    "PRODUCT_CODE",
    "PRODUCTO",
    "ITEM_CODE",
    "ARTICULO",
)

_QUANTITY_COLUMN_CANDIDATES = (
    "QUANTITY",
    "CANTIDAD",
    "QTY",
    "CANT",
    "STOCK",
    "ON_HAND",
    "ONHAND",
)


def load_inventory_file(file_bytes: bytes, file_name: str) -> pd.DataFrame:
    """Lee CSV o Excel y normaliza nombres de columnas."""
    lower_name = file_name.lower()
    if lower_name.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(file_bytes))
    elif lower_name.endswith(".csv"):
        df = load_csv(file_bytes)
    else:
        raise ValueError("Formato no soportado. Use CSV o Excel (.xlsx, .xls).")

    if df.empty:
        raise ValueError("El archivo está vacío.")

    return normalize_columns(df)


def _pick_column(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    col_set = set(columns)
    for candidate in candidates:
        if candidate in col_set:
            return candidate
    return None


def detect_inventory_columns(df: pd.DataFrame) -> dict[str, str | None]:
    """Sugiere columnas de código de barras, código de producto y cantidad."""
    columns = list(df.columns)
    barcode_col = _pick_column(columns, _BARCODE_COLUMN_CANDIDATES)
    code_col = _pick_column(columns, _CODE_COLUMN_CANDIDATES)
    qty_col = _pick_column(columns, _QUANTITY_COLUMN_CANDIDATES)

    if code_col is None and barcode_col is not None:
        code_col = barcode_col

    return {
        "barcode_column": barcode_col,
        "code_column": code_col,
        "quantity_column": qty_col,
    }


def _normalize_scan_value(value: object) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip()
    if text.endswith(".0") and text[:-2].isdigit():
        return text[:-2]
    return text


def lookup_barcode(
    df: pd.DataFrame,
    scanned: str,
    *,
    barcode_column: str,
) -> dict[str, Any] | None:
    """Busca una fila por código de barras (coincidencia exacta normalizada)."""
    if df.empty or not scanned.strip():
        return None

    needle = _normalize_scan_value(scanned)
    series = df[barcode_column].map(_normalize_scan_value)
    matches = df.loc[series == needle]

    if matches.empty:
        # Intento sin ceros a la izquierda
        needle_stripped = needle.lstrip("0") or needle
        matches = df.loc[series.str.lstrip("0").replace("", needle) == needle_stripped]

    if matches.empty:
        return None

    return matches.iloc[0].to_dict()
