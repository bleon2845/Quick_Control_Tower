"""Customers Summary desde ``quickbooks_customer_bl_analytics``."""

from __future__ import annotations

import pandas as pd
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.finance_analytics_persist import finance_db_operational_hint
from services.finance_bl_lines import INCOME_ROWS, canonical_bl_name, normalize_bl_name
from services.finance_business_line import (
    BUSINESS_LINE_PENDING,
    BUSINESS_LINE_WAREHOUSE_LEASING,
)
from services.finance_budget import _period_label, _period_sort_key
from services.finance_newcustomer_bl_distribution import (
    COL_BDM,
    COL_BUSINESS_LINE_COUNT,
    COL_BUSINESS_LINES,
    COL_NAME_CUSTOMER,
)
from services.finance_quickbooks_customer_bl_analytics import (
    ensure_customer_bl_analytics_populated,
    load_customer_bl_analytics_long,
)

MAX_BUSINESS_LINES = len(INCOME_ROWS)
_EXCLUDED_BL = frozenset(
    {
        BUSINESS_LINE_PENDING,
        BUSINESS_LINE_WAREHOUSE_LEASING,
        normalize_bl_name(BUSINESS_LINE_PENDING),
        normalize_bl_name(BUSINESS_LINE_WAREHOUSE_LEASING),
    }
)
COL_BUSINESS_LINE = "business_line"
COL_TOTAL_AMOUNT = "total_amount"


def _is_included_business_line(value: object) -> bool:
    line = str(value or "").strip()
    if not line:
        return False
    normalized = normalize_bl_name(line)
    if line in _EXCLUDED_BL or normalized in _EXCLUDED_BL:
        return False
    return True


def load_customer_summary_source(*, eng: Engine | None = None) -> pd.DataFrame:
    try:
        ensure_customer_bl_analytics_populated(eng=eng)
        return load_customer_bl_analytics_long(eng=eng)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error


def filter_customer_bl_analytics(
    df: pd.DataFrame,
    *,
    year: int | None = None,
    month: int | None = None,
    bdm: str | None = None,
    customer: str | None = None,
    business_line: str | None = None,
) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = df.copy()
    if year is not None:
        out = out[out["year"] == int(year)]
    if month is not None:
        out = out[out["month"] == int(month)]
    if bdm and str(bdm).strip() and str(bdm).strip().lower() != "all":
        out = out[out["bdm"] == str(bdm).strip()]
    if customer and str(customer).strip() and str(customer).strip().lower() != "all":
        out = out[out["name_customer"] == str(customer).strip()]
    if (
        business_line
        and str(business_line).strip()
        and str(business_line).strip().lower() != "all"
    ):
        bl = canonical_bl_name(str(business_line).strip())
        out = out[
            out["business_line"].map(
                lambda value: canonical_bl_name(str(value)) == bl
            )
        ]
    return out.reset_index(drop=True)


def business_line_filter_options(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return ["All"]
    values = {
        canonical_bl_name(str(value))
        for value in df["business_line"].dropna().unique()
        if _is_included_business_line(value)
    }
    return ["All", *sorted(values)]


def _month_growth_pct(current: float, previous: float) -> float | None:
    if previous == 0:
        return 0.0 if current == 0 else None
    return (current - previous) / previous * 100.0


def build_customer_count_heatmap(
    df: pd.DataFrame,
    *,
    year: int,
    through_month: int,
) -> tuple[list[str], list[str], list[list[int]], list[list[float | None]], list[list[float]]]:
    """Matriz BL × mes: clientes distintos, Δ% vs mes anterior e ingreso facturado."""
    month_cap = max(1, min(int(through_month), 12))
    months = [_period_label(int(year), month) for month in range(1, month_cap + 1)]
    working = _included_rows(df)
    if working.empty:
        return [], months, [], [], []

    working["year"] = pd.to_numeric(working["year"], errors="coerce").fillna(0).astype(int)
    working["month"] = pd.to_numeric(working["month"], errors="coerce").fillna(0).astype(int)
    working = working[
        (working["year"] == int(year)) & (working["month"] <= month_cap)
    ].copy()
    if working.empty:
        return [], months, [], [], []

    grouped_count = working.groupby(["business_line", "month"], dropna=False)[
        "name_customer"
    ].nunique()
    grouped_amount = working.groupby(["business_line", "month"], dropna=False)["amount"].sum()

    bl_labels = [
        bl
        for bl in INCOME_ROWS
        if any(int(grouped_count.get((bl, month), 0) or 0) > 0 for month in range(1, month_cap + 1))
    ]
    counts: list[list[int]] = []
    growth: list[list[float | None]] = []
    amounts: list[list[float]] = []
    for bl in bl_labels:
        row_counts: list[int] = []
        row_growth: list[float | None] = []
        row_amounts: list[float] = []
        previous: int | None = None
        for month in range(1, month_cap + 1):
            value = int(grouped_count.get((bl, month), 0) or 0)
            amount = float(grouped_amount.get((bl, month), 0) or 0)
            row_counts.append(value)
            row_amounts.append(amount)
            if previous is None:
                row_growth.append(None)
            else:
                row_growth.append(_month_growth_pct(float(value), float(previous)))
            previous = value
        counts.append(row_counts)
        growth.append(row_growth)
        amounts.append(row_amounts)
    return bl_labels, months, counts, growth, amounts


def align_heatmap_matrix(
    *,
    bl_labels: list[str],
    months: list[str],
    source_bls: list[str],
    source_months: list[str],
    matrix: list[list[float]],
) -> list[list[float]]:
    """Alinea una matriz BL × mes a los ejes de otro heatmap."""
    bl_index = {bl: idx for idx, bl in enumerate(source_bls)}
    month_index = {label: idx for idx, label in enumerate(source_months)}
    aligned: list[list[float]] = []
    for bl in bl_labels:
        row: list[float] = []
        src_bl = bl_index.get(bl)
        for month in months:
            src_month = month_index.get(month)
            if src_bl is None or src_month is None:
                row.append(0.0)
            else:
                row.append(float(matrix[src_bl][src_month]))
        aligned.append(row)
    return aligned


def align_customer_counts(
    *,
    bl_labels: list[str],
    months: list[str],
    count_bls: list[str],
    count_months: list[str],
    count_matrix: list[list[int]],
) -> list[list[int]]:
    """Alinea conteos de clientes a las filas/columnas del heatmap de facturación."""
    aligned = align_heatmap_matrix(
        bl_labels=bl_labels,
        months=months,
        source_bls=count_bls,
        source_months=count_months,
        matrix=[[float(value) for value in row] for row in count_matrix],
    )
    return [[int(value) for value in row] for row in aligned]


def avg_revenue_matrix(
    amounts: list[list[float]],
    counts: list[list[int]],
) -> list[list[float | None]]:
    avgs: list[list[float | None]] = []
    for i, row in enumerate(amounts):
        avg_row: list[float | None] = []
        for j, amount in enumerate(row):
            n = counts[i][j] if i < len(counts) and j < len(counts[i]) else 0
            avg_row.append(amount / n if n else None)
        avgs.append(avg_row)
    return avgs


def _included_rows(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    working = df.copy()
    working["amount"] = pd.to_numeric(working["amount"], errors="coerce").fillna(0)
    working = working[working["amount"] > 0]
    working = working[working["business_line"].map(_is_included_business_line)]
    if working.empty:
        return working
    working[COL_BUSINESS_LINE] = working["business_line"].map(
        lambda value: canonical_bl_name(str(value))
    )
    return working


def build_customer_summary_table_df(df: pd.DataFrame) -> pd.DataFrame:
    """Tabla ancha: cliente, BDM, BL, columnas por mes y total."""
    return build_customer_summary_pivot_df(df)


def build_customer_summary_pivot_df(df: pd.DataFrame) -> pd.DataFrame:
    working = _included_rows(df)
    if working.empty:
        return pd.DataFrame()
    from services.finance_customer_quickbooks import fill_missing_assigned_bdm

    working = fill_missing_assigned_bdm(working)

    monthly = (
        working.groupby(
            ["name_customer", "bdm", "assigned_bdm", COL_BUSINESS_LINE, "year", "month"],
            dropna=False,
        )["amount"]
        .sum()
        .reset_index()
    )
    monthly["_period"] = monthly.apply(
        lambda row: _period_label(int(row["year"]), int(row["month"])),
        axis=1,
    )
    pivot = monthly.pivot_table(
        index=["name_customer", "bdm", "assigned_bdm", COL_BUSINESS_LINE],
        columns="_period",
        values="amount",
        aggfunc="sum",
        fill_value=0,
    )
    period_columns = sorted(pivot.columns.tolist(), key=_period_sort_key)
    pivot = pivot.reindex(columns=period_columns).reset_index().rename(
        columns={
            "name_customer": "Name Customer",
            "bdm": "BDM",
            "assigned_bdm": "ASSIGNED BDM",
            COL_BUSINESS_LINE: "Business Line",
        }
    )
    month_cols = [
        col
        for col in pivot.columns
        if col not in {"Name Customer", "BDM", "ASSIGNED BDM", "Business Line"}
    ]
    pivot["Total"] = pivot[month_cols].sum(axis=1, numeric_only=True)
    ordered = [
        "Name Customer",
        "BDM",
        "ASSIGNED BDM",
        "Business Line",
        *month_cols,
        "Total",
    ]
    return pivot.loc[:, ordered].sort_values(
        ["BDM", "ASSIGNED BDM", "Name Customer", "Business Line"],
        ignore_index=True,
    )


def customer_summary_pivot_for_display(pivot: pd.DataFrame) -> pd.DataFrame:
    """Formatea montos con prefijo $ para la tabla de detalle."""
    from utils.formatters import format_number

    if pivot.empty:
        return pivot

    label_cols = {"Name Customer", "BDM", "ASSIGNED BDM", "Business Line"}
    display = pivot.copy()
    for col in display.columns:
        if col in label_cols:
            continue
        display[col] = display[col].map(
            lambda v: f"$ {format_number(float(v or 0), decimals=0)}"
        )
    return display


def _bl_count_card_title(count: int) -> str:
    if count == 1:
        return "1 Business Line"
    return f"{count} Business Lines"


def customer_bl_count_card_metrics(df: pd.DataFrame) -> pd.Series:
    """Conteo de clientes por cantidad distinta de BL (1..6) para tarjetas.

    Agrupa por Name Customer y cuenta Business Lines distintas (misma lógica
    que la tabla de resumen en la sección Customers Summary).
    """
    working = _included_rows(df)
    if working.empty:
        return pd.Series(dtype=float)

    bl_per_customer = (
        working.groupby("name_customer", dropna=False)[COL_BUSINESS_LINE]
        .nunique()
        .clip(lower=1, upper=MAX_BUSINESS_LINES)
        .astype(int)
    )
    bucket_counts = bl_per_customer.value_counts()
    counts = pd.Series(
        {
            _bl_count_card_title(int(bl_count)): int(customer_count)
            for bl_count, customer_count in bucket_counts.items()
            if int(customer_count) > 0
        },
        dtype=float,
    )
    full_index = [_bl_count_card_title(n) for n in range(1, MAX_BUSINESS_LINES + 1)]
    return pd.Series(
        {label: float(counts.get(label, 0.0)) for label in full_index},
        dtype=float,
    )


def build_customer_bl_count_heatmap(
    df: pd.DataFrame,
    *,
    year: int,
    through_month: int,
) -> tuple[list[str], list[str], list[list[int]], list[list[float | None]]]:
    """Matriz 1..N Business Lines × mes + fila Total (suma de clientes facturados)."""
    month_cap = max(1, min(int(through_month), 12))
    months = [_period_label(int(year), month) for month in range(1, month_cap + 1)]
    labels = [_bl_count_card_title(n) for n in range(1, MAX_BUSINESS_LINES + 1)]
    working = _included_rows(df)
    if working.empty:
        return [], months, [], []

    working["year"] = pd.to_numeric(working["year"], errors="coerce").fillna(0).astype(int)
    working["month"] = pd.to_numeric(working["month"], errors="coerce").fillna(0).astype(int)
    working = working[
        (working["year"] == int(year)) & (working["month"] <= month_cap)
    ].copy()
    if working.empty:
        return [], months, [], []

    per_customer = (
        working.groupby(["name_customer", "month"], dropna=False)[COL_BUSINESS_LINE]
        .nunique()
        .clip(lower=1, upper=MAX_BUSINESS_LINES)
        .astype(int)
        .rename("bl_count")
        .reset_index()
    )
    grouped = per_customer.groupby(["bl_count", "month"], dropna=False)["name_customer"].nunique()

    counts: list[list[int]] = []
    growth: list[list[float | None]] = []
    for bl_count in range(1, MAX_BUSINESS_LINES + 1):
        row_counts: list[int] = []
        row_growth: list[float | None] = []
        previous: int | None = None
        for month in range(1, month_cap + 1):
            value = int(grouped.get((bl_count, month), 0) or 0)
            row_counts.append(value)
            if previous is None:
                row_growth.append(None)
            else:
                row_growth.append(_month_growth_pct(float(value), float(previous)))
            previous = value
        counts.append(row_counts)
        growth.append(row_growth)
    if counts:
        col_totals = [
            int(sum(row[month_idx] for row in counts))
            for month_idx in range(len(months))
        ]
        total_growth: list[float | None] = []
        previous_total: int | None = None
        for value in col_totals:
            if previous_total is None:
                total_growth.append(None)
            else:
                total_growth.append(_month_growth_pct(float(value), float(previous_total)))
            previous_total = value
        labels.append("Total")
        counts.append(col_totals)
        growth.append(total_growth)
    return labels, months, counts, growth


def build_customer_bl_distribution_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Un registro por cliente/BDM/mes con conteo de BL y monto total."""
    columns = [
        COL_NAME_CUSTOMER,
        COL_BDM,
        "year",
        "month",
        COL_BUSINESS_LINE_COUNT,
        COL_BUSINESS_LINES,
        COL_TOTAL_AMOUNT,
    ]
    working = _included_rows(df)
    if working.empty:
        return pd.DataFrame(columns=columns)

    records: list[dict[str, object]] = []
    grouped = working.groupby(
        ["name_customer", "bdm", "year", "month"],
        dropna=False,
    )
    for (name_customer, bdm, year, month), group in grouped:
        name = str(name_customer or "").strip()
        bdm_text = str(bdm or "").strip()
        if not name or not bdm_text:
            continue
        lines = sorted({str(v).strip() for v in group[COL_BUSINESS_LINE].dropna() if str(v).strip()})
        bl_count = min(max(len(lines), 0), MAX_BUSINESS_LINES)
        records.append(
            {
                COL_NAME_CUSTOMER: name,
                COL_BDM: bdm_text,
                "year": int(year),
                "month": int(month),
                COL_BUSINESS_LINE_COUNT: bl_count if bl_count > 0 else 1,
                COL_BUSINESS_LINES: ", ".join(lines),
                COL_TOTAL_AMOUNT: float(group["amount"].sum()),
            }
        )

    if not records:
        return pd.DataFrame(columns=columns)

    out = pd.DataFrame(records)
    return out.sort_values(
        ["year", "month", COL_BDM, COL_NAME_CUSTOMER],
        ignore_index=True,
    )
