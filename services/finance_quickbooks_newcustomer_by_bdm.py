"""Clientes nuevos por BDM desde ``quickbooks_customer_analytics``."""

from __future__ import annotations

import calendar
from collections.abc import Iterable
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
from services.finance_quickbooks_customer_analytics import load_customer_analytics_long
from utils.formatters import format_number

_TABLE = "quickbooks_newcustomer_by_bdm"
COL_NAME_CUSTOMER = "Name Customer"


def ensure_quickbooks_newcustomer_by_bdm_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    with db.begin() as conn:
        has_name_customer = conn.execute(
            text(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'quickbooks_newcustomer_by_bdm'
                      AND column_name = 'name_customer'
                )
                """
            )
        ).scalar()
        if not has_name_customer:
            conn.execute(text(f"DROP TABLE IF EXISTS {_TABLE}"))

    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "032_quickbooks_newcustomer_by_bdm.sql"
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


def _sort_periods(
    periods: Iterable[tuple[int, int]],
) -> list[tuple[int, int]]:
    return sorted({(int(y), int(m)) for y, m in periods}, key=lambda p: (p[0], p[1]))


def discover_customer_analytics_periods(
    *,
    eng: Engine | None = None,
) -> list[tuple[int, int]]:
    db = eng or engine
    sql = text(
        """
        SELECT DISTINCT year, month
        FROM quickbooks_customer_analytics
        ORDER BY year, month
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).all()
    except Exception:
        return []
    return [(int(year), int(month)) for year, month in rows]


def _customer_pairs_with_revenue(df: pd.DataFrame) -> set[tuple[str, str]]:
    if df.empty:
        return set()
    working = df.copy()
    working["_amount"] = pd.to_numeric(working["amount"], errors="coerce").fillna(0)
    working = working[working["_amount"] > 0]
    pairs: set[tuple[str, str]] = set()
    for _, row in working.iterrows():
        name = str(row.get("name_customer") or "").strip()
        bdm = str(row.get("bdm") or "").strip()
        if name and is_valid_commercial_bdm(bdm):
            pairs.add((name, bdm))
    return pairs


def compute_new_customer_metrics_for_period(
    customer_df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> list[dict[str, object]]:
    """
    Cliente nuevo en (year, month): tiene ingresos en ese mes y ningún ingreso
    en meses anteriores del histórico de ``quickbooks_customer_analytics``.
    """
    if customer_df.empty:
        return []

    current = customer_df[
        (customer_df["year"] == int(year)) & (customer_df["month"] == int(month))
    ].copy()
    prior = customer_df[
        (customer_df["year"] < int(year))
        | ((customer_df["year"] == int(year)) & (customer_df["month"] < int(month)))
    ]
    prior_pairs = _customer_pairs_with_revenue(prior)
    current["_amount"] = pd.to_numeric(current["amount"], errors="coerce").fillna(0)
    current = current[current["_amount"] > 0]

    records: list[dict[str, object]] = []
    for _, row in current.iterrows():
        name = str(row.get("name_customer") or "").strip()
        bdm = str(row.get("bdm") or "").strip()
        if not name or not is_valid_commercial_bdm(bdm):
            continue
        if (name, bdm) in prior_pairs:
            continue
        records.append(
            {
                "name_customer": name,
                "bdm": bdm,
                "year": int(year),
                "month": int(month),
                "amount": float(row["_amount"]),
            }
        )

    records.sort(key=lambda item: (str(item["bdm"]), str(item["name_customer"])))
    return records


def compute_new_customer_counts_for_period(
    customer_df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> list[dict[str, object]]:
    """Alias retrocompatible."""
    return compute_new_customer_metrics_for_period(
        customer_df,
        year=year,
        month=month,
    )


def build_newcustomer_by_bdm_records(
    customer_df: pd.DataFrame,
    *,
    periods: list[tuple[int, int]] | None = None,
) -> list[dict[str, object]]:
    """Calcula clientes nuevos para todos los meses posteriores al primer mes con datos."""
    all_periods = _sort_periods(
        periods
        if periods is not None
        else [
            (int(row["year"]), int(row["month"]))
            for _, row in customer_df.drop_duplicates(["year", "month"]).iterrows()
        ]
    )
    if len(all_periods) < 2:
        return []

    records: list[dict[str, object]] = []
    first_period = all_periods[0]
    for year, month in all_periods:
        if (year, month) == first_period:
            continue
        records.extend(
            compute_new_customer_metrics_for_period(
                customer_df,
                year=year,
                month=month,
            )
        )
    return records


_UPSERT_SQL = text(
    """
    INSERT INTO quickbooks_newcustomer_by_bdm (
        name_customer, bdm, year, month, amount, updated_at
    )
    VALUES (
        :name_customer, :bdm, :year, :month, :amount, now()
    )
    ON CONFLICT (name_customer, bdm, year, month)
    DO UPDATE SET
        amount = EXCLUDED.amount,
        updated_at = now()
    """
)


def save_newcustomer_by_bdm_records(
    records: list[dict[str, object]],
    *,
    eng: Engine | None = None,
) -> int:
    db = eng or engine
    ensure_quickbooks_newcustomer_by_bdm_schema(db)
    try:
        with db.begin() as conn:
            conn.execute(text(f"DELETE FROM {_TABLE}"))
            bulk_upsert_records(conn, _UPSERT_SQL, records)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def refresh_newcustomer_by_bdm_for_periods(
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    *,
    eng: Engine | None = None,
) -> int:
    periods = _sort_periods(affected_periods)
    if not periods:
        return 0

    customer_df = load_customer_analytics_long(eng=eng)
    all_periods = discover_customer_analytics_periods(eng=eng)
    if len(all_periods) < 2:
        return 0

    first_period = all_periods[0]
    target_periods = [p for p in periods if p != first_period]
    if not target_periods:
        return 0

    records: list[dict[str, object]] = []
    for year, month in target_periods:
        records.extend(
            compute_new_customer_metrics_for_period(
                customer_df,
                year=year,
                month=month,
            )
        )

    db = eng or engine
    ensure_quickbooks_newcustomer_by_bdm_schema(db)
    try:
        with db.begin() as conn:
            delete_analytics_months(conn, _TABLE, target_periods)
            bulk_upsert_records(conn, _UPSERT_SQL, records)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def refresh_newcustomer_by_bdm_from_scratch(*, eng: Engine | None = None) -> int:
    customer_df = load_customer_analytics_long(eng=eng)
    records = build_newcustomer_by_bdm_records(customer_df)
    return save_newcustomer_by_bdm_records(records, eng=eng)


def load_newcustomer_by_bdm_long(*, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_quickbooks_newcustomer_by_bdm_schema(db)
    sql = text(
        """
        SELECT name_customer, bdm, year, month, amount
        FROM quickbooks_newcustomer_by_bdm
        ORDER BY year, month, bdm, name_customer
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "year", "month", "amount"]
        )

    if not rows:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "year", "month", "amount"]
        )

    return pd.DataFrame(
        [
            {
                "name_customer": str(r["name_customer"] or "").strip(),
                "bdm": str(r["bdm"] or "").strip(),
                "year": int(r["year"]),
                "month": int(r["month"]),
                "amount": float(r["amount"] or 0),
            }
            for r in rows
        ]
    )


def build_newcustomer_by_bdm_ytd(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Matriz ancha: filas BDM, columnas mes con monto de clientes nuevos."""
    long_df = load_newcustomer_by_bdm_long(eng=eng)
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

    columns: list[str] = []
    data: dict[str, list[float]] = {bdm: [] for bdm in bdms}

    for month in range(1, through_month + 1):
        label = _month_label(year, month)
        columns.append(label)
        month_slice = filtered[filtered["month"] == month]
        for bdm in bdms:
            bdm_rows = month_slice[month_slice["bdm"] == bdm]
            if bdm_rows.empty:
                data[bdm].append(0.0)
            else:
                data[bdm].append(float(bdm_rows["amount"].sum()))

    out = pd.DataFrame(data, index=columns).T
    out.index.name = COL_COMMERCIAL
    return filter_valid_commercial_ytd(out.reset_index())


def build_newcustomer_detail_for_display(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Detalle por cliente nuevo: Name Customer, BDM, mes y amount."""
    long_df = load_newcustomer_by_bdm_long(eng=eng)
    if long_df.empty:
        return pd.DataFrame()

    filtered = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] <= int(through_month))
    ].copy()
    if filtered.empty:
        return pd.DataFrame()

    filtered = filtered[filtered["bdm"].map(is_valid_commercial_bdm)]
    if filtered.empty:
        return pd.DataFrame()

    filtered["Period"] = filtered.apply(
        lambda row: _month_label(int(row["year"]), int(row["month"])),
        axis=1,
    )
    detail = filtered.rename(
        columns={
            "name_customer": COL_NAME_CUSTOMER,
            "bdm": COL_COMMERCIAL,
            "amount": "Amount",
        }
    )
    return detail[
        [COL_NAME_CUSTOMER, COL_COMMERCIAL, "Period", "Amount"]
    ].sort_values([COL_COMMERCIAL, "Period", COL_NAME_CUSTOMER]).reset_index(drop=True)


def newcustomer_by_bdm_for_display(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return table
    display = table.copy()
    label_cols = {COL_COMMERCIAL, COL_NAME_CUSTOMER, "Period"}
    value_cols = [c for c in display.columns if c not in label_cols]
    for col in value_cols:
        if col == "Amount":
            display[col] = display[col].map(
                lambda v: format_number(float(v or 0), decimals=0)
            )
        else:
            display[col] = display[col].map(
                lambda v: format_number(float(v or 0), decimals=0)
            )
    if value_cols and COL_COMMERCIAL in table.columns and COL_NAME_CUSTOMER not in table.columns:
        display["Total"] = table[value_cols].sum(axis=1).map(
            lambda v: format_number(float(v or 0), decimals=0)
        )
    return display
