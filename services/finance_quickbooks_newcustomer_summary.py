"""Resumen mensual de clientes nuevos por BDM (desde ``quickbooks_newcustomer_by_bdm``)."""

from __future__ import annotations

import calendar
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.database import engine
from services.finance_analytics_persist import (
    bulk_upsert_records,
    delete_analytics_months,
    finance_db_operational_hint,
)
from services.finance_db import ensure_finance_registers_schema
from services.finance_quickbooks_commercial_ytd import (
    COL_COMMERCIAL,
    filter_valid_commercial_ytd,
    is_valid_commercial_bdm,
)
from services.finance_customer_name_normalize import normalize_newcustomer_records_df
from services.finance_quickbooks_newcustomer_by_bdm import load_newcustomer_by_bdm_long
from utils.formatters import format_number

_TABLE = "quickbooks_newcustomer_summary_by_bdm"


def ensure_quickbooks_newcustomer_summary_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "033_quickbooks_newcustomer_summary_by_bdm.sql"
    )
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def _month_label(year: int, month: int) -> str:
    return f"{calendar.month_abbr[int(month)]} {int(year)}"


def _prior_period(year: int, month: int) -> tuple[int, int]:
    if int(month) == 1:
        return int(year) - 1, 12
    return int(year), int(month) - 1


def _pct_change(current: float, previous: float) -> float | None:
    if previous == 0:
        if current == 0:
            return 0.0
        return None
    return (current - previous) / previous * 100.0


def _aggregate_detail(detail: pd.DataFrame) -> dict[str, dict[str, float | int]]:
    if detail.empty:
        return {}
    detail = normalize_newcustomer_records_df(detail)
    grouped = (
        detail.groupby("bdm", dropna=False)
        .agg(
            new_customers_count=("name_customer", "count"),
            amount=("amount", "sum"),
        )
        .reset_index()
    )
    out: dict[str, dict[str, float | int]] = {}
    for _, row in grouped.iterrows():
        bdm = str(row["bdm"] or "").strip()
        if not is_valid_commercial_bdm(bdm):
            continue
        out[bdm] = {
            "new_customers_count": int(row["new_customers_count"]),
            "amount": float(row["amount"] or 0),
        }
    return out


def build_summary_records_for_period(
    detail_df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> list[dict[str, object]]:
    """Agrega clientes nuevos por BDM y calcula variación vs mes anterior."""
    current = detail_df[
        (detail_df["year"] == int(year)) & (detail_df["month"] == int(month))
    ]
    prior_year, prior_month = _prior_period(year, month)
    prior = detail_df[
        (detail_df["year"] == prior_year) & (detail_df["month"] == prior_month)
    ]
    current_agg = _aggregate_detail(current)
    prior_agg = _aggregate_detail(prior)

    bdms = sorted(set(current_agg) | set(prior_agg))
    records: list[dict[str, object]] = []
    for bdm in bdms:
        current_count = int(current_agg.get(bdm, {}).get("new_customers_count", 0))
        current_amount = float(current_agg.get(bdm, {}).get("amount", 0))
        prior_count = int(prior_agg.get(bdm, {}).get("new_customers_count", 0))
        prior_amount = float(prior_agg.get(bdm, {}).get("amount", 0))
        records.append(
            {
                "bdm": bdm,
                "year": int(year),
                "month": int(month),
                "new_customers_count": current_count,
                "amount": current_amount,
                "customers_pct_mom": _pct_change(float(current_count), float(prior_count)),
                "amount_pct_mom": _pct_change(current_amount, prior_amount),
            }
        )
    return records


def build_summary_records_from_detail(
    detail_df: pd.DataFrame,
) -> list[dict[str, object]]:
    if detail_df.empty:
        return []
    periods = sorted(
        {
            (int(row["year"]), int(row["month"]))
            for _, row in detail_df.drop_duplicates(["year", "month"]).iterrows()
        }
    )
    records: list[dict[str, object]] = []
    for year, month in periods:
        records.extend(
            build_summary_records_for_period(
                detail_df,
                year=year,
                month=month,
            )
        )
    return records


_UPSERT_SQL = text(
    """
    INSERT INTO quickbooks_newcustomer_summary_by_bdm (
        bdm, year, month, new_customers_count, amount,
        customers_pct_mom, amount_pct_mom, updated_at
    )
    VALUES (
        :bdm, :year, :month, :new_customers_count, :amount,
        :customers_pct_mom, :amount_pct_mom, now()
    )
    ON CONFLICT (bdm, year, month)
    DO UPDATE SET
        new_customers_count = EXCLUDED.new_customers_count,
        amount = EXCLUDED.amount,
        customers_pct_mom = EXCLUDED.customers_pct_mom,
        amount_pct_mom = EXCLUDED.amount_pct_mom,
        updated_at = now()
    """
)


def refresh_newcustomer_summary_for_periods(
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    *,
    eng: Engine | None = None,
) -> int:
    periods = sorted({(int(y), int(m)) for y, m in affected_periods})
    if not periods:
        return 0

    detail_df = load_newcustomer_by_bdm_long(eng=eng)
    records: list[dict[str, object]] = []
    for year, month in periods:
        records.extend(
            build_summary_records_for_period(
                detail_df,
                year=year,
                month=month,
            )
        )

    db = eng or engine
    ensure_quickbooks_newcustomer_summary_schema(db)
    try:
        with db.begin() as conn:
            delete_analytics_months(conn, _TABLE, periods)
            bulk_upsert_records(conn, _UPSERT_SQL, records)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def refresh_newcustomer_summary_from_scratch(*, eng: Engine | None = None) -> int:
    detail_df = load_newcustomer_by_bdm_long(eng=eng)
    records = build_summary_records_from_detail(detail_df)
    db = eng or engine
    ensure_quickbooks_newcustomer_summary_schema(db)
    try:
        with db.begin() as conn:
            conn.execute(text(f"DELETE FROM {_TABLE}"))
            bulk_upsert_records(conn, _UPSERT_SQL, records)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def load_newcustomer_summary_long(*, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_quickbooks_newcustomer_summary_schema(db)
    sql = text(
        """
        SELECT
            bdm,
            year,
            month,
            new_customers_count,
            amount,
            customers_pct_mom,
            amount_pct_mom
        FROM quickbooks_newcustomer_summary_by_bdm
        ORDER BY year, month, bdm
        """
    )
    columns = [
        "bdm",
        "year",
        "month",
        "new_customers_count",
        "amount",
        "customers_pct_mom",
        "amount_pct_mom",
    ]
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return pd.DataFrame(columns=columns)

    if not rows:
        return pd.DataFrame(columns=columns)

    loaded = pd.DataFrame(
        [
            {
                "bdm": str(r["bdm"] or "").strip(),
                "year": int(r["year"]),
                "month": int(r["month"]),
                "new_customers_count": int(r["new_customers_count"] or 0),
                "amount": float(r["amount"] or 0),
                "customers_pct_mom": (
                    None
                    if r["customers_pct_mom"] is None
                    else float(r["customers_pct_mom"])
                ),
                "amount_pct_mom": (
                    None
                    if r["amount_pct_mom"] is None
                    else float(r["amount_pct_mom"])
                ),
            }
            for r in rows
        ]
    )
    return normalize_newcustomer_records_df(loaded)


def build_newcustomer_amount_ytd_by_bdm(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Matriz ancha por BDM con montos de venta nueva por mes (solo Amount)."""
    long_df = load_newcustomer_summary_long(eng=eng)
    if long_df.empty:
        return pd.DataFrame()

    filtered = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] <= int(through_month))
    ]
    if filtered.empty:
        return pd.DataFrame()

    bdms = sorted(
        {
            bdm
            for bdm in filtered["bdm"].astype(str).tolist()
            if is_valid_commercial_bdm(bdm)
        }
    )
    if not bdms:
        return pd.DataFrame()

    rows: list[dict[str, object]] = []
    for bdm in bdms:
        row: dict[str, object] = {COL_COMMERCIAL: bdm}
        bdm_rows = filtered[filtered["bdm"] == bdm]
        for month in range(1, through_month + 1):
            label = _month_label(year, month)
            month_row = bdm_rows[bdm_rows["month"] == month]
            amount = (
                float(month_row.iloc[0]["amount"])
                if not month_row.empty
                else 0.0
            )
            row[label] = amount
        rows.append(row)

    result = filter_valid_commercial_ytd(pd.DataFrame(rows))
    ordered = [COL_COMMERCIAL] + [
        _month_label(year, month) for month in range(1, through_month + 1)
    ]
    return result[[c for c in ordered if c in result.columns]]


def _numeric_cell(value: object) -> float:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _format_pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:+.1f}%"


def build_newcustomer_ytd_table_with_growth(ytd: pd.DataFrame) -> pd.DataFrame:
    """Montos mensuales de venta nueva con Δ% MoM (sin Δ% en mes de Analysis)."""
    if ytd.empty:
        return pd.DataFrame()

    value_cols = [c for c in ytd.columns if c != COL_COMMERCIAL]
    if not value_cols:
        return pd.DataFrame()

    analysis_col = value_cols[-1]
    avg_col = "Avg Growth %"
    rows: list[dict[str, object]] = []

    for _, row in ytd.iterrows():
        out_row: dict[str, object] = {COL_COMMERCIAL: row[COL_COMMERCIAL]}
        values = [_numeric_cell(row.get(col)) for col in value_cols]

        for idx, col in enumerate(value_cols[:-1]):
            out_row[col] = values[idx]
            if idx > 0:
                out_row[f"{col} Δ%"] = _pct_change(values[idx], values[idx - 1])

        if len(values) > 1:
            pcts: list[float] = []
            for idx in range(1, len(values) - 1):
                pct = _pct_change(values[idx], values[idx - 1])
                if pct is not None:
                    pcts.append(pct)
            out_row[avg_col] = (sum(pcts) / len(pcts)) if pcts else None
            out_row[analysis_col] = values[-1]
        else:
            out_row[value_cols[0]] = values[0]

        rows.append(out_row)

    result = pd.DataFrame(rows)
    ordered: list[str] = [COL_COMMERCIAL]
    for idx, col in enumerate(value_cols[:-1]):
        ordered.append(col)
        if idx > 0:
            ordered.append(f"{col} Δ%")
    if len(value_cols) > 1:
        ordered.extend([avg_col, analysis_col])
    return result[[c for c in ordered if c in result.columns]]


def newcustomer_ytd_table_for_display(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return table

    display = table.copy()
    for col in display.columns:
        if col == COL_COMMERCIAL:
            continue
        if col.endswith("Δ%") or col == "Avg Growth %":
            display[col] = display[col].map(
                lambda v: (
                    "—"
                    if v is None or (isinstance(v, float) and pd.isna(v))
                    else _format_pct(float(v))
                )
            )
        else:
            display[col] = display[col].map(
                lambda v: (
                    "—"
                    if _display_blank(v)
                    else f"$ {format_number(_numeric_cell(v), decimals=0)}"
                )
            )
    return display


def build_newcustomer_summary_ytd_table(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Matriz ancha por BDM con count/amount por mes y resumen histórico previo al mes de Analysis."""
    long_df = load_newcustomer_summary_long(eng=eng)
    if long_df.empty:
        return pd.DataFrame()

    filtered = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] <= int(through_month))
    ]
    if filtered.empty:
        return pd.DataFrame()

    bdms = sorted(
        {
            bdm
            for bdm in filtered["bdm"].astype(str).tolist()
            if is_valid_commercial_bdm(bdm)
        }
    )
    if not bdms:
        return pd.DataFrame()

    hist_months = max(0, int(through_month) - 1)
    rows: list[dict[str, object]] = []
    for bdm in bdms:
        row: dict[str, object] = {COL_COMMERCIAL: bdm}
        bdm_rows = filtered[filtered["bdm"] == bdm]
        hist_counts: list[int] = []
        hist_amounts: list[float] = []
        for month in range(1, through_month + 1):
            label = _month_label(year, month)
            month_row = bdm_rows[bdm_rows["month"] == month]
            if month_row.empty:
                count = 0
                amount = 0.0
            else:
                item = month_row.iloc[0]
                count = int(item["new_customers_count"])
                amount = float(item["amount"])
            row[f"{label} Count"] = count
            row[f"{label} Amount"] = amount
            if month < int(through_month):
                hist_counts.append(count)
                hist_amounts.append(amount)
        if hist_months > 0:
            row["Avg Monthly Count"] = sum(hist_counts) / hist_months
            row["Avg Monthly Amount"] = sum(hist_amounts) / hist_months
            row["Accum Count"] = sum(hist_counts)
            row["Accum Amount"] = sum(hist_amounts)
        else:
            row["Avg Monthly Count"] = 0.0
            row["Avg Monthly Amount"] = 0.0
            row["Accum Count"] = 0
            row["Accum Amount"] = 0.0
        rows.append(row)

    result = filter_valid_commercial_ytd(pd.DataFrame(rows))
    ordered = [COL_COMMERCIAL]
    for month in range(1, through_month + 1):
        label = _month_label(year, month)
        ordered.extend([f"{label} Count", f"{label} Amount"])
    ordered.extend(
        ["Avg Monthly Count", "Avg Monthly Amount", "Accum Count", "Accum Amount"]
    )
    return result[[c for c in ordered if c in result.columns]]


def _display_blank(value: object) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return True
    return str(value).strip() == "—"


def newcustomer_summary_table_for_display(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return table

    display = table.copy()
    for col in display.columns:
        if col == COL_COMMERCIAL:
            continue
        if col.endswith("Count") or col == "Accum Count":
            display[col] = display[col].map(
                lambda v: (
                    "—"
                    if _display_blank(v)
                    else format_number(int(v or 0), decimals=0)
                )
            )
        elif col == "Avg Monthly Count":
            display[col] = display[col].map(
                lambda v: (
                    "—"
                    if _display_blank(v)
                    else format_number(float(v or 0), decimals=1)
                )
            )
        else:
            display[col] = display[col].map(
                lambda v: (
                    "—"
                    if _display_blank(v)
                    else format_number(float(v or 0), decimals=0)
                )
            )
    return display


def newcustomer_summary_long_for_chart(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    long_df = load_newcustomer_summary_long(eng=eng)
    if long_df.empty:
        return pd.DataFrame(
            columns=[
                COL_COMMERCIAL,
                "Month",
                "MonthOrder",
                "Amount",
                "NewCustomersCount",
                "AmountPctMoM",
            ]
        )

    filtered = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] <= int(through_month))
    ].copy()
    if filtered.empty:
        return pd.DataFrame(
            columns=[
                COL_COMMERCIAL,
                "Month",
                "MonthOrder",
                "Amount",
                "NewCustomersCount",
                "AmountPctMoM",
            ]
        )

    filtered = filtered[filtered["bdm"].map(is_valid_commercial_bdm)]
    filtered["Month"] = filtered["month"].map(
        lambda m: calendar.month_abbr[int(m)]
    )
    filtered["MonthOrder"] = filtered["month"]
    return filtered.rename(columns={"bdm": COL_COMMERCIAL})[
        [
            COL_COMMERCIAL,
            "Month",
            "MonthOrder",
            "amount",
            "new_customers_count",
            "amount_pct_mom",
        ]
    ].rename(
        columns={
            "amount": "Amount",
            "new_customers_count": "NewCustomersCount",
            "amount_pct_mom": "AmountPctMoM",
        }
    )


def newcustomer_summary_amount_mom_by_bdm(
    chart_df: pd.DataFrame,
    *,
    through_month: int,
) -> dict[str, float | None]:
    if chart_df.empty:
        return {}
    last = chart_df[chart_df["MonthOrder"] == int(through_month)]
    return {
        str(row[COL_COMMERCIAL]): (
            None
            if row["AmountPctMoM"] is None or pd.isna(row["AmountPctMoM"])
            else float(row["AmountPctMoM"])
        )
        for _, row in last.iterrows()
    }
