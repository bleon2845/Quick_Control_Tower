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
    spanish_month_abbr,
)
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


def _format_pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:+.1f}%"


def _aggregate_detail(detail: pd.DataFrame) -> dict[str, dict[str, float | int]]:
    if detail.empty:
        return {}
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

    return pd.DataFrame(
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


def build_newcustomer_summary_ytd_table(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Matriz ancha por BDM con count, amount y Δ% por mes."""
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
            if month_row.empty:
                row[f"{label} Count"] = 0
                row[f"{label} Amount"] = 0.0
                row[f"{label} Cust Δ%"] = None
                row[f"{label} Amt Δ%"] = None
            else:
                item = month_row.iloc[0]
                row[f"{label} Count"] = int(item["new_customers_count"])
                row[f"{label} Amount"] = float(item["amount"])
                row[f"{label} Cust Δ%"] = item["customers_pct_mom"]
                row[f"{label} Amt Δ%"] = item["amount_pct_mom"]
        rows.append(row)

    return filter_valid_commercial_ytd(pd.DataFrame(rows))


def newcustomer_summary_table_for_display(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return table

    display = table.copy()
    for col in display.columns:
        if col == COL_COMMERCIAL:
            continue
        if col.endswith("Cust Δ%") or col.endswith("Amt Δ%"):
            display[col] = display[col].map(_format_pct)
        elif col.endswith("Count"):
            display[col] = display[col].map(
                lambda v: format_number(int(v or 0), decimals=0)
            )
        else:
            display[col] = display[col].map(
                lambda v: format_number(float(v or 0), decimals=0)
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
        return pd.DataFrame(columns=["Month", COL_COMMERCIAL, "Amount", "AmountPctMoM"])

    filtered = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] <= int(through_month))
    ].copy()
    if filtered.empty:
        return pd.DataFrame(columns=["Month", COL_COMMERCIAL, "Amount", "AmountPctMoM"])

    filtered = filtered[filtered["bdm"].map(is_valid_commercial_bdm)]
    filtered["Month"] = filtered["month"].map(spanish_month_abbr)
    filtered["MonthOrder"] = filtered["month"]
    return filtered.rename(columns={"bdm": COL_COMMERCIAL})[
        [COL_COMMERCIAL, "Month", "MonthOrder", "amount", "amount_pct_mom"]
    ].rename(columns={"amount": "Amount", "amount_pct_mom": "AmountPctMoM"})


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
