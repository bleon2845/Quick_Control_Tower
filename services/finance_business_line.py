"""Consolidación de registros financieros y clasificación Business Line."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from services.finance_customer_name_normalize import canonicalize_customer_name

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

_SPECIAL_CLIENT_SERIES_USA = "SERIES USA LLC"
_SPECIAL_CLIENT_ALL_WAYS = "ALL-WAYS FORWARDING"
_CM_FIVE_DIGITS_RE = re.compile(r"CM\s*\d{5}", re.IGNORECASE)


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


def name_matches_special_client(name: Any) -> bool:
    """SERIES USA LLC o All-Ways Forwarding Int'l (y variantes de apóstrofo)."""
    upper = _text(name).upper()
    if _SPECIAL_CLIENT_SERIES_USA in upper:
        return True
    normalized = upper.replace("'", "'").replace("`", "'")
    return _SPECIAL_CLIENT_ALL_WAYS in normalized


def classify_special_client_from_memo(memo: Any) -> str | None:
    """
    Reglas por Memo/Description para SERIES USA LLC y All-Ways Forwarding Int'l.
    Orden: Warehouse → FTL/CM → Drayage.
    """
    if memo_contains(memo, "WAREHAUSE") or memo_contains(memo, "WAREHOUSE"):
        return BUSINESS_LINE_WAREHOUSE_QUICK
    if memo_contains(memo, "FTL") or memo_contains(memo, "CM"):
        return BUSINESS_LINE_FTL
    if memo_contains(memo, "DRAYAGE"):
        return BUSINESS_LINE_DRAYAGE
    return None


def memo_has_cm_five_digits(memo: Any) -> bool:
    """True si Memo contiene CM seguido (opcional espacio) de exactamente 5 dígitos."""
    return bool(_CM_FIVE_DIGITS_RE.search(_text(memo)))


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
    2) Clientes SERIES USA LLC / All-Ways Forwarding Int'l por Memo.
    3) Sin clasificar: Memo con LTL o FTL.
    4) Memo con CM + 5 dígitos → FTL.
    5) Resto: Pending Review.
    """
    primary = classify_business_line_primary(name, memo)
    if primary is not None:
        return primary

    if name_matches_special_client(name):
        special = classify_special_client_from_memo(memo)
        if special is not None:
            return special

    memo_line = classify_business_line_from_memo(memo)
    if memo_line is not None:
        return memo_line

    if memo_has_cm_five_digits(memo):
        return BUSINESS_LINE_FTL

    return BUSINESS_LINE_PENDING


COL_NAME_CUSTOMER = "Name Customer"


def extract_name_customer(name: Any) -> str:
    """Texto de ``Name`` antes de ``:``; si no hay separador, el valor completo."""
    text = _text(name).strip()
    if ":" in text:
        text = text.split(":", 1)[0].strip()
    return canonicalize_customer_name(text)


def assign_name_customer(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Añade columna ``Name Customer`` derivada de ``Name``."""
    df = dataframe.copy()
    if "Name" in df.columns:
        df[COL_NAME_CUSTOMER] = df["Name"].map(extract_name_customer)
    else:
        df[COL_NAME_CUSTOMER] = ""
    return df


def _apply_business_line_from_duplicate_num(df: pd.DataFrame) -> pd.DataFrame:
    """
    Si una fila quedaría en Pending Review, usa la Business Line de otro registro
    con el mismo ``Num`` que sí clasificó.
    """
    if df.empty or "Num" not in df.columns or "Business Line" not in df.columns:
        return df

    out = df.copy()
    nums = out["Num"].map(lambda value: _text(value).strip())
    lines = out["Business Line"].astype(str).tolist()
    num_list = nums.tolist()

    num_to_bl: dict[str, str] = {}
    for num, bl in zip(num_list, lines, strict=False):
        if not num or bl == BUSINESS_LINE_PENDING:
            continue
        num_to_bl.setdefault(num, bl)

    updated: list[str] = []
    for num, bl in zip(num_list, lines, strict=False):
        if bl == BUSINESS_LINE_PENDING and num and num in num_to_bl:
            updated.append(num_to_bl[num])
        else:
            updated.append(bl)
    out["Business Line"] = updated
    return out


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
    return _apply_business_line_from_duplicate_num(df)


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
