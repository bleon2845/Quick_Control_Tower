"""Totales del registro contable (Amount × Business Line) → columna FACTURADO."""

from __future__ import annotations

import pandas as pd

from services.finance_business_line import (
    BUSINESS_LINE_DEDICATED,
    BUSINESS_LINE_DRAYAGE,
    BUSINESS_LINE_FTL,
    BUSINESS_LINE_LTL,
    BUSINESS_LINE_PENDING,
    BUSINESS_LINE_TRANSFER,
    BUSINESS_LINE_WAREHOUSE_QUICK,
)
from services.finance_bl_lines import (
    BL_DEDICATED,
    BL_DRAYAGE,
    BL_FTL,
    BL_LTL,
    BL_TRANSFER,
    BL_WH_QUICK,
)
from services.finance_services_summary import COL_FACTURADO, _append_total_row

COL_AMOUNT = "Amount"
COL_BUSINESS_LINE = "Business Line"
COL_TRANSACTION_TYPE = "Transaction Type"

INCOME_TRANSACTION_TYPES = frozenset(
    {
        "Invoice",
        "Credit Memo",
        "Sales Receipt",
    }
)


def is_income_transaction_type(value: object) -> bool:
    return str(value or "").strip() in INCOME_TRANSACTION_TYPES


def filter_income_register_rows(consolidated: pd.DataFrame) -> pd.DataFrame:
    """Deja solo tipos de ingreso (el P&L QBO también trae costos y gastos)."""
    if consolidated is None or consolidated.empty:
        return consolidated
    if COL_TRANSACTION_TYPE not in consolidated.columns:
        return consolidated
    types = consolidated[COL_TRANSACTION_TYPE].map(lambda value: str(value or "").strip())
    return consolidated.loc[types.isin(INCOME_TRANSACTION_TYPES)].copy()

# Business Line del registro → fila de la matriz de ingresos (columna FACTURADO).
BUSINESS_LINE_TO_INCOME_ROW: dict[str, str] = {
    BUSINESS_LINE_TRANSFER: BL_TRANSFER,
    BUSINESS_LINE_DEDICATED: BL_DEDICATED,
    BUSINESS_LINE_DRAYAGE: BL_DRAYAGE,
    BUSINESS_LINE_FTL: BL_FTL,
    BUSINESS_LINE_LTL: BL_LTL,
    BUSINESS_LINE_WAREHOUSE_QUICK: BL_WH_QUICK,
}


def _coerce_amount(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def filter_register_for_period(
    consolidated: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> pd.DataFrame:
    """Filtra el registro consolidado al mes/año del análisis (columna Date)."""
    if consolidated.empty or "Date" not in consolidated.columns:
        return consolidated
    working = consolidated.copy()
    working["_date"] = pd.to_datetime(working["Date"], errors="coerce")
    mask = (working["_date"].dt.year == year) & (working["_date"].dt.month == month)
    return working.loc[mask].drop(columns=["_date"])


def summarize_amount_by_business_line(consolidated: pd.DataFrame) -> pd.Series:
    """Suma Amount agrupado por Business Line."""
    if consolidated.empty:
        return pd.Series(dtype=float)
    if COL_AMOUNT not in consolidated.columns:
        raise ValueError(f"Falta la columna «{COL_AMOUNT}» en el registro consolidado.")
    if COL_BUSINESS_LINE not in consolidated.columns:
        raise ValueError(f"Falta la columna «{COL_BUSINESS_LINE}» en el registro consolidado.")

    working = consolidated.copy()
    working["_amount"] = _coerce_amount(working[COL_AMOUNT])
    return working.groupby(COL_BUSINESS_LINE, dropna=False)["_amount"].sum(min_count=1)


def build_register_facturado_detail(consolidated: pd.DataFrame) -> pd.DataFrame:
    """Tabla de validación: Business Line → fila resumen y total FACTURADO."""
    totals = summarize_amount_by_business_line(consolidated)
    if totals.empty:
        return pd.DataFrame(
            columns=[COL_BUSINESS_LINE, "Fila resumen (BL)", COL_FACTURADO]
        )

    rows: list[dict[str, object]] = []
    for business_line, amount in totals.items():
        bl_label = str(business_line)
        rows.append(
            {
                COL_BUSINESS_LINE: bl_label,
                "Fila resumen (BL)": BUSINESS_LINE_TO_INCOME_ROW.get(bl_label),
                COL_FACTURADO: float(amount) if pd.notna(amount) else float("nan"),
            }
        )
    return pd.DataFrame(rows)


def apply_register_facturado_to_matrix(
    matrix: pd.DataFrame,
    consolidated: pd.DataFrame,
) -> pd.DataFrame:
    """Registra sumas de Amount por Business Line en FACTURADO de cada fila de ingreso."""
    totals = summarize_amount_by_business_line(consolidated)
    body = matrix.drop(index=["TOTAL"], errors="ignore").copy()

    for business_line, amount in totals.items():
        income_row = BUSINESS_LINE_TO_INCOME_ROW.get(str(business_line))
        if income_row is None or income_row not in body.index:
            continue
        if pd.isna(amount):
            continue
        body.at[income_row, COL_FACTURADO] = float(amount)

    return _append_total_row(body)


PENDING_REVIEW_DISPLAY_COLUMNS: tuple[str, ...] = (
    "Num",
    "Name",
    "Memo/Description",
    "Amount",
    "Entity",
)


def pending_review_for_period(
    consolidated: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> pd.DataFrame:
    """Filas de ingreso del mes con Business Line = Pending Review."""
    period_df = filter_income_register_rows(
        filter_register_for_period(consolidated, year=year, month=month)
    )
    if period_df.empty or COL_BUSINESS_LINE not in period_df.columns:
        return pd.DataFrame(columns=list(PENDING_REVIEW_DISPLAY_COLUMNS))

    mask = (
        period_df[COL_BUSINESS_LINE].astype(str).str.strip() == BUSINESS_LINE_PENDING
    )
    pending = period_df.loc[mask].copy()
    if pending.empty:
        return pd.DataFrame(columns=list(PENDING_REVIEW_DISPLAY_COLUMNS))

    columns = [col for col in PENDING_REVIEW_DISPLAY_COLUMNS if col in pending.columns]
    return pending[columns].reset_index(drop=True)
