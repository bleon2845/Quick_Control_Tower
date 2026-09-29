"""Resumen mensual por cliente desde ``quickbooks`` → ``quickbooks_customer_analytics``."""

from __future__ import annotations

import calendar
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_business_line import COL_NAME_CUSTOMER, assign_name_customer
from services.finance_customer_analysis import COL_AMOUNT, COL_ASSIGNED_BDM, COL_BDM
from services.finance_customer_quickbooks import (
    attach_assigned_bdm_to_records,
    load_customer_assigned_bdm_lookup,
    load_customer_bdm_lookup,
    lookup_catalog_value,
)
from services.finance_db import ensure_finance_registers_schema
from services.finance_analytics_persist import (
    bulk_upsert_records,
    delete_analytics_month,
    delete_analytics_months,
    finance_db_operational_hint,
    periods_to_arrays,
    quickbooks_period_filter_sql,
    quickbooks_income_transaction_filter_sql,
)
from services.finance_budget import (
    _apply_year_month_filters,
    _period_label,
    _period_sort_key,
)
from sqlalchemy.exc import OperationalError

_TABLE = "quickbooks_customer_analytics"


def ensure_quickbooks_customer_analytics_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "029_quickbooks_customer_analytics.sql"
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


def _quickbooks_register_dataframe(
    *,
    year: int | None = None,
    month: int | None = None,
    periods: list[tuple[int, int]] | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Carga ``quickbooks`` como registro con Name, Date y Amount."""
    db = eng or engine
    ensure_finance_registers_schema(db)
    sql = """
        SELECT date, amount, name
        FROM quickbooks
        WHERE date IS NOT NULL
    """ + quickbooks_income_transaction_filter_sql()
    params: dict[str, object] = {}
    if periods:
        years, months = periods_to_arrays(periods)
        sql += quickbooks_period_filter_sql()
        params = {"years": years, "months": months}
    elif year is not None and month is not None:
        sql += """
          AND EXTRACT(YEAR FROM date)::int = :year
          AND EXTRACT(MONTH FROM date)::int = :month
        """
        params = {"year": int(year), "month": int(month)}
    try:
        with db.connect() as conn:
            rows = conn.execute(text(sql), params).mappings().all()
    except Exception:
        rows = []

    if not rows:
        return pd.DataFrame(columns=["Name", "Date", "Amount"])

    raw = pd.DataFrame(
        [
            {
                "Name": row.get("name"),
                "Date": row.get("date"),
                "Amount": row.get("amount"),
            }
            for row in rows
        ]
    )
    return assign_name_customer(raw)


def build_customer_analytics_long_from_quickbooks(
    *,
    year: int | None = None,
    month: int | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Agrega Amount por Name Customer, BDM, mes y año desde la tabla ``quickbooks``."""
    register = _quickbooks_register_dataframe(year=year, month=month, eng=eng)
    if register.empty:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "assigned_bdm", "year", "month", "amount"]
        )

    lookup = load_customer_bdm_lookup(eng=eng)
    assigned_lookup = load_customer_assigned_bdm_lookup(eng=eng)
    working = register.copy()
    working[COL_BDM] = working[COL_NAME_CUSTOMER].map(
        lambda value: lookup_catalog_value(lookup, value)
    )
    working["_amount"] = pd.to_numeric(working.get(COL_AMOUNT), errors="coerce")
    working = working[working["_amount"].notna()].copy()
    working = working[working[COL_BDM].astype(str).str.strip() != ""]
    if working.empty:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "assigned_bdm", "year", "month", "amount"]
        )

    working["_date"] = pd.to_datetime(working["Date"], errors="coerce")
    working = working[working["_date"].notna()].copy()
    working["_year"] = working["_date"].dt.year.astype(int)
    working["_month"] = working["_date"].dt.month.astype(int)

    grouped = (
        working.groupby(
            [COL_NAME_CUSTOMER, COL_BDM, "_year", "_month"],
            dropna=False,
        )["_amount"]
        .sum(min_count=1)
        .reset_index()
    )
    return pd.DataFrame(
        {
            "name_customer": grouped[COL_NAME_CUSTOMER].astype(str).str.strip(),
            "bdm": grouped[COL_BDM].astype(str).str.strip(),
            "assigned_bdm": grouped[COL_NAME_CUSTOMER]
            .astype(str)
            .str.strip()
            .map(lambda value: lookup_catalog_value(assigned_lookup, value)),
            "year": grouped["_year"].astype(int),
            "month": grouped["_month"].astype(int),
            "amount": grouped["_amount"].astype(float),
        }
    )


def customer_summary_to_long(
    summary: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> pd.DataFrame:
    """Convierte el resumen del análisis (ancho) a filas para persistencia."""
    empty = pd.DataFrame(
        columns=["name_customer", "bdm", "assigned_bdm", "year", "month", "amount"]
    )
    if summary is None or summary.empty:
        return empty

    period_label = _period_label(year, month)
    value_col = period_label
    if value_col not in summary.columns:
        value_cols = [
            c
            for c in summary.columns
            if c not in (COL_NAME_CUSTOMER, COL_BDM, COL_ASSIGNED_BDM)
        ]
        if not value_cols:
            return empty
        value_col = value_cols[0]

    rows = summary[summary[COL_NAME_CUSTOMER].astype(str) != "TOTAL"].copy()
    if rows.empty:
        return empty

    amounts = pd.to_numeric(rows[value_col], errors="coerce").fillna(0)
    return pd.DataFrame(
        {
            "name_customer": rows[COL_NAME_CUSTOMER].astype(str).str.strip(),
            "bdm": rows[COL_BDM].astype(str).str.strip(),
            "assigned_bdm": (
                rows[COL_ASSIGNED_BDM].astype(str).str.strip()
                if COL_ASSIGNED_BDM in rows.columns
                else ""
            ),
            "year": int(year),
            "month": int(month),
            "amount": amounts.astype(float),
        }
    )


def save_customer_analytics_long(
    long_df: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> int:
    """Reemplaza el contenido de ``quickbooks_customer_analytics``."""
    db = eng or engine
    ensure_quickbooks_customer_analytics_schema(db)

    upsert_sql = text(
        """
        INSERT INTO quickbooks_customer_analytics (
            name_customer, bdm, assigned_bdm, year, month, amount, updated_at
        )
        VALUES (
            :name_customer, :bdm, :assigned_bdm, :year, :month, :amount, now()
        )
        ON CONFLICT (name_customer, bdm, year, month)
        DO UPDATE SET
            assigned_bdm = EXCLUDED.assigned_bdm,
            amount = EXCLUDED.amount,
            updated_at = now()
        """
    )

    records: list[dict[str, object]] = []
    if long_df is not None and not long_df.empty:
        for _, row in long_df.iterrows():
            name = str(row.get("name_customer") or "").strip()
            if not name:
                continue
            records.append(
                {
                    "name_customer": name,
                    "bdm": str(row.get("bdm") or "").strip(),
                    "assigned_bdm": str(row.get("assigned_bdm") or "").strip(),
                    "year": int(row["year"]),
                    "month": int(row["month"]),
                    "amount": float(row.get("amount") or 0),
                }
            )

    payload = attach_assigned_bdm_to_records(records, eng=eng)
    try:
        with db.begin() as conn:
            conn.execute(text(f"DELETE FROM {_TABLE}"))
            bulk_upsert_records(conn, upsert_sql, payload)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error

    return len(records)


def _customer_analytics_records(long_df: pd.DataFrame) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    if long_df is None or long_df.empty:
        return records
    for _, row in long_df.iterrows():
        name = str(row.get("name_customer") or "").strip()
        if not name:
            continue
        records.append(
            {
                "name_customer": name,
                "bdm": str(row.get("bdm") or "").strip(),
                "assigned_bdm": str(row.get("assigned_bdm") or "").strip(),
                "year": int(row["year"]),
                "month": int(row["month"]),
                "amount": float(row.get("amount") or 0),
            }
        )
    return records


def refresh_customer_analytics_for_periods(
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    *,
    eng: Engine | None = None,
) -> int:
    """Recalcula meses concretos en ``quickbooks_customer_analytics`` desde ``quickbooks``."""
    periods = sorted({(int(y), int(m)) for y, m in affected_periods})
    if not periods:
        return 0

    db = eng or engine
    ensure_quickbooks_customer_analytics_schema(db)
    upsert_sql = text(
        """
        INSERT INTO quickbooks_customer_analytics (
            name_customer, bdm, assigned_bdm, year, month, amount, updated_at
        )
        VALUES (
            :name_customer, :bdm, :assigned_bdm, :year, :month, :amount, now()
        )
        ON CONFLICT (name_customer, bdm, year, month)
        DO UPDATE SET
            assigned_bdm = EXCLUDED.assigned_bdm,
            amount = EXCLUDED.amount,
            updated_at = now()
        """
    )

    register = _quickbooks_register_dataframe(periods=periods, eng=eng)
    lookup = load_customer_bdm_lookup()
    assigned_lookup = load_customer_assigned_bdm_lookup()
    working = register.copy()
    if working.empty:
        records: list[dict[str, object]] = []
    else:
        working[COL_BDM] = working[COL_NAME_CUSTOMER].map(
            lambda value: lookup_catalog_value(lookup, value)
        )
        working["_amount"] = pd.to_numeric(working.get(COL_AMOUNT), errors="coerce")
        working = working[working["_amount"].notna()].copy()
        working = working[working[COL_BDM].astype(str).str.strip() != ""]
        working["_date"] = pd.to_datetime(working["Date"], errors="coerce")
        working = working[working["_date"].notna()].copy()
        working["_year"] = working["_date"].dt.year.astype(int)
        working["_month"] = working["_date"].dt.month.astype(int)
        grouped = (
            working.groupby(
                [COL_NAME_CUSTOMER, COL_BDM, "_year", "_month"],
                dropna=False,
            )["_amount"]
            .sum(min_count=1)
            .reset_index()
        )
        records = [
            {
                "name_customer": str(row[COL_NAME_CUSTOMER]).strip(),
                "bdm": str(row[COL_BDM]).strip(),
                "assigned_bdm": lookup_catalog_value(
                    assigned_lookup, row[COL_NAME_CUSTOMER]
                ),
                "year": int(row["_year"]),
                "month": int(row["_month"]),
                "amount": float(row["_amount"]),
            }
            for _, row in grouped.iterrows()
            if str(row[COL_NAME_CUSTOMER]).strip()
        ]

    payload = attach_assigned_bdm_to_records(records, eng=eng)
    try:
        with db.begin() as conn:
            delete_analytics_months(conn, _TABLE, periods)
            bulk_upsert_records(conn, upsert_sql, payload)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def merge_analysis_month_into_customer_analytics(
    *,
    year: int,
    month: int,
    file_summary: pd.DataFrame,
    eng: Engine | None = None,
) -> int:
    """
    Reemplaza en ``quickbooks_customer_analytics`` solo el mes/año del análisis
    con el resumen de archivos (sin reescribir el histórico completo).
    """
    ensure_customer_analytics_populated(eng=eng)
    file_rows = customer_summary_to_long(file_summary, year=year, month=month)
    records: list[dict[str, object]] = []
    if file_rows is not None and not file_rows.empty:
        for _, row in file_rows.iterrows():
            name = str(row.get("name_customer") or "").strip()
            if not name:
                continue
            records.append(
                {
                    "name_customer": name,
                    "bdm": str(row.get("bdm") or "").strip(),
                    "assigned_bdm": str(row.get("assigned_bdm") or "").strip(),
                    "year": int(row["year"]),
                    "month": int(row["month"]),
                    "amount": float(row.get("amount") or 0),
                }
            )

    db = eng or engine
    ensure_quickbooks_customer_analytics_schema(db)
    upsert_sql = text(
        """
        INSERT INTO quickbooks_customer_analytics (
            name_customer, bdm, assigned_bdm, year, month, amount, updated_at
        )
        VALUES (
            :name_customer, :bdm, :assigned_bdm, :year, :month, :amount, now()
        )
        ON CONFLICT (name_customer, bdm, year, month)
        DO UPDATE SET
            assigned_bdm = EXCLUDED.assigned_bdm,
            amount = EXCLUDED.amount,
            updated_at = now()
        """
    )
    payload = attach_assigned_bdm_to_records(records, eng=eng)
    try:
        with db.begin() as conn:
            delete_analytics_month(conn, _TABLE, year=year, month=month)
            bulk_upsert_records(conn, upsert_sql, payload)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def ensure_customer_analytics_populated(*, eng: Engine | None = None) -> int:
    """Si la tabla está vacía, la llena desde ``quickbooks``."""
    existing = load_customer_analytics_long(eng=eng)
    if not existing.empty:
        return 0
    baseline = build_customer_analytics_long_from_quickbooks(eng=eng)
    return save_customer_analytics_long(baseline, eng=eng)


def load_customer_analytics_long(*, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_quickbooks_customer_analytics_schema(db)
    sql = text(
        """
        SELECT name_customer, bdm, assigned_bdm, year, month, amount
        FROM quickbooks_customer_analytics
        ORDER BY year, month, name_customer, bdm
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "assigned_bdm", "year", "month", "amount"]
        )

    if not rows:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "assigned_bdm", "year", "month", "amount"]
        )

    return pd.DataFrame(
        [
            {
                "name_customer": str(r["name_customer"] or "").strip(),
                "bdm": str(r["bdm"] or "").strip(),
                "assigned_bdm": str(r["assigned_bdm"] or "").strip(),
                "year": int(r["year"]),
                "month": int(r["month"]),
                "amount": float(r["amount"] or 0),
            }
            for r in rows
        ]
    )


def append_customer_pivot_totals(pivot: pd.DataFrame) -> pd.DataFrame:
    """Añade fila TOTAL con suma por periodo."""
    if pivot.empty:
        return pivot

    label_cols = {COL_NAME_CUSTOMER, COL_BDM, COL_ASSIGNED_BDM}
    value_cols = [c for c in pivot.columns if c not in label_cols]
    if not value_cols:
        return pivot

    out = pivot.copy()
    for col in value_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)

    totals = out[value_cols].sum(numeric_only=True, min_count=1)
    total_row: dict[str, object] = {
        COL_NAME_CUSTOMER: "TOTAL",
        COL_BDM: "",
        COL_ASSIGNED_BDM: "",
    }
    for col in value_cols:
        total_row[col] = float(totals[col])
    return pd.concat([out, pd.DataFrame([total_row])], ignore_index=True)


def format_customer_pivot_display(pivot: pd.DataFrame) -> pd.DataFrame:
    from utils.formatters import format_number

    if pivot.empty:
        return pivot

    out = pivot.copy()
    label_cols = {COL_NAME_CUSTOMER, COL_BDM, COL_ASSIGNED_BDM}
    for col in out.columns:
        if col in label_cols:
            continue
        out[col] = out[col].map(
            lambda v: format_number(float(v or 0), decimals=0)
            if pd.notna(v)
            else "0"
        )
    return out


def build_customer_summary_ytd_display(
    *,
    year: int,
    through_month: int,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Resumen ancho desde ``quickbooks_customer_analytics`` (YTD del año de análisis)."""
    try:
        ensure_customer_analytics_populated(eng=eng)
        df = load_customer_analytics_long(eng=eng)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    if df.empty:
        return pd.DataFrame()

    working = df.rename(
        columns={
            "name_customer": COL_NAME_CUSTOMER,
            "bdm": COL_BDM,
            "year": "YEAR",
            "month": "MONTH",
            "amount": "AMOUNT",
        }
    )
    working = working[
        (working["YEAR"] == int(year)) & (working["MONTH"] <= int(through_month))
    ].copy()
    if working.empty:
        return pd.DataFrame()

    working["_period"] = working.apply(
        lambda r: _period_label(int(r["YEAR"]), int(r["MONTH"])),
        axis=1,
    )
    pivot = working.pivot_table(
        index=[COL_NAME_CUSTOMER, COL_BDM],
        columns="_period",
        values="AMOUNT",
        aggfunc="sum",
        fill_value=0.0,
    )
    pivot = pivot.reindex(sorted(pivot.columns, key=_period_sort_key), axis=1)
    pivot = pivot.reset_index()
    pivot = pivot.sort_values([COL_BDM, COL_NAME_CUSTOMER]).reset_index(drop=True)
    return format_customer_pivot_display(append_customer_pivot_totals(pivot))


def build_customer_history_display(
    *,
    year_filter: str = "All",
    month_filter: str = "All",
    period_filter: str = "All",
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Historial ancho: Name Customer, BDM y montos por mes (como HISTORY BUDGET)."""
    try:
        ensure_customer_analytics_populated(eng=eng)
        df = load_customer_analytics_long(eng=eng)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    if df.empty:
        return pd.DataFrame()

    working = df.rename(
        columns={
            "name_customer": COL_NAME_CUSTOMER,
            "bdm": COL_BDM,
            "year": "YEAR",
            "month": "MONTH",
            "amount": "AMOUNT",
        }
    )
    working = _apply_year_month_filters(
        working,
        year_filter=year_filter,
        month_filter=month_filter,
        period_filter=period_filter,
    )
    if working.empty:
        return pd.DataFrame()

    working["_period"] = working.apply(
        lambda r: _period_label(int(r["YEAR"]), int(r["MONTH"])),
        axis=1,
    )
    pivot = working.pivot_table(
        index=[COL_NAME_CUSTOMER, COL_BDM],
        columns="_period",
        values="AMOUNT",
        aggfunc="sum",
    )
    pivot = pivot.reindex(sorted(pivot.columns, key=_period_sort_key), axis=1)
    pivot = pivot.reset_index()
    pivot = pivot.sort_values([COL_BDM, COL_NAME_CUSTOMER]).reset_index(drop=True)
    return format_customer_pivot_display(append_customer_pivot_totals(pivot))

