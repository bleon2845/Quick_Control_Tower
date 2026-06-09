"""Consolidación de registros financieros y clasificación Business Line."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

ENTITY_BLUE_JAY = "Blue Jay Trucking"
ENTITY_QUICK_LOGISTICS = "Quick Logistics"

BUSINESS_LINE_TRANSFER = "Transfer"
BUSINESS_LINE_WAREHOUSE_QUICK = "Warehouse Quick"
BUSINESS_LINE_WAREHOUSE_LEASING = "Warehouse Leasing"
BUSINESS_LINE_DEDICATED = "Dedicated"
BUSINESS_LINE_DRAYAGE = "Drayage"
BUSINESS_LINE_LTL = "LTL"
BUSINESS_LINE_FTL = "FTL"
BUSINESS_LINE_PENDING = "Pending Review"


def _text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value)


def name_has_cost_center_prefix(name: Any, prefix: str) -> bool:
    """True si Name contiene un número que inicia con el prefijo del centro de costos."""
    for match in re.finditer(r"\d+", _text(name)):
        if match.group(0).startswith(prefix):
            return True
    return False


def name_has_ilogistics_or_bolt(name: Any) -> bool:
    upper = _text(name).upper()
    return "I LOGISTICS" in upper or "BOLT" in upper


def memo_contains(memo: Any, keyword: str) -> bool:
    return keyword.lower() in _text(memo).lower()


def classify_business_line_primary(name: Any, memo: Any) -> str | None:
    """
    Reglas por centro de costos en Name (y Memo cuando aplica).
    Devuelve None si ninguna regla aplica (antes del fallback LTL/FTL y Pending Review).
    """
    if name_has_cost_center_prefix(name, "501010"):
        return BUSINESS_LINE_TRANSFER

    if name_has_cost_center_prefix(name, "502010"):
        has_ib = name_has_ilogistics_or_bolt(name)
        if has_ib and memo_contains(memo, "feet"):
            return BUSINESS_LINE_WAREHOUSE_QUICK
        if has_ib:
            return BUSINESS_LINE_WAREHOUSE_LEASING
        return BUSINESS_LINE_WAREHOUSE_QUICK

    if name_has_cost_center_prefix(name, "505010"):
        return BUSINESS_LINE_DEDICATED

    if name_has_cost_center_prefix(name, "506010"):
        return BUSINESS_LINE_DRAYAGE

    if name_has_cost_center_prefix(name, "507010"):
        if memo_contains(memo, "LTL"):
            return BUSINESS_LINE_LTL
        if memo_contains(memo, "FTL"):
            return BUSINESS_LINE_FTL

    return None


def classify_business_line_from_memo(memo: Any) -> str | None:
    """Fallback: LTL o FTL solo por Memo/Description (sin Pending Review)."""
    if memo_contains(memo, "LTL"):
        return BUSINESS_LINE_LTL
    if memo_contains(memo, "FTL"):
        return BUSINESS_LINE_FTL
    return None


def classify_business_line(name: Any, memo: Any) -> str:
    """
    1) Reglas de centro de costos en Name.
    2) Sin clasificar: Memo con LTL o FTL.
    3) Resto: Pending Review.
    """
    primary = classify_business_line_primary(name, memo)
    if primary is not None:
        return primary

    memo_line = classify_business_line_from_memo(memo)
    if memo_line is not None:
        return memo_line

    return BUSINESS_LINE_PENDING


COL_NAME_CUSTOMER = "Name Customer"


def extract_name_customer(name: Any) -> str:
    """Texto de ``Name`` antes de ``:``; si no hay separador, el valor completo."""
    text = _text(name).strip()
    if ":" in text:
        return text.split(":", 1)[0].strip()
    return text


def assign_name_customer(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Añade columna ``Name Customer`` derivada de ``Name``."""
    df = dataframe.copy()
    if "Name" in df.columns:
        df[COL_NAME_CUSTOMER] = df["Name"].map(extract_name_customer)
    else:
        df[COL_NAME_CUSTOMER] = ""
    return df


def assign_business_line(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Añade columna ``Business Line`` al DataFrame de registro."""
    df = dataframe.copy()
    if df.empty:
        df["Business Line"] = pd.Series(dtype=str)
        return df
    names = df["Name"] if "Name" in df.columns else pd.Series([""] * len(df))
    memos = (
        df["Memo/Description"]
        if "Memo/Description" in df.columns
        else pd.Series([""] * len(df))
    )
    df["Business Line"] = [
        classify_business_line(name, memo)
        for name, memo in zip(names.tolist(), memos.tolist(), strict=False)
    ]
    return df


def consolidate_finance_registers(
    blue_jay: pd.DataFrame,
    quick_logistics: pd.DataFrame,
) -> pd.DataFrame:
    """Une ambos archivos y etiqueta la entidad de origen."""
    bj = blue_jay.copy()
    bj["Entity"] = ENTITY_BLUE_JAY
    ql = quick_logistics.copy()
    ql["Entity"] = ENTITY_QUICK_LOGISTICS
    return pd.concat([bj, ql], ignore_index=True)


def run_finance_analysis(
    blue_jay: pd.DataFrame,
    quick_logistics: pd.DataFrame,
) -> pd.DataFrame:
    """Consolida los dos registros, clasifica Business Line y Name Customer."""
    consolidated = consolidate_finance_registers(blue_jay, quick_logistics)
    return assign_name_customer(assign_business_line(consolidated))
