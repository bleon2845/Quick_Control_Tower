"""Agregación mensual FACTURADO por BL desde ``quickbooks`` → ``quickbooks_analytics``."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_business_line import classify_business_line
from services.finance_db import ensure_finance_registers_schema
from services.finance_analytics_persist import (
    bulk_upsert_records,
    delete_analytics_months,
    periods_to_arrays,
    quickbooks_income_transaction_filter_sql,
    quickbooks_period_filter_sql,
)
from services.finance_bl_lines import migrate_legacy_bl_in_database, normalize_bl_name
from services.finance_register_income import BUSINESS_LINE_TO_INCOME_ROW

_UPSERT_ANALYTICS_SQL = text(
    """
    INSERT INTO quickbooks_analytics (
        bl, year, month, facturado, pct_execution, updated_at
    )
    VALUES (:bl, :year, :month, :facturado, :pct_execution, now())
    ON CONFLICT (bl, year, month)
    DO UPDATE SET
        facturado = EXCLUDED.facturado,
        pct_execution = EXCLUDED.pct_execution,
        updated_at = now()
    """
)


def ensure_quickbooks_analytics_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / "027_quickbooks_analytics.sql"
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
    try:
        migrate_legacy_bl_in_database(eng=db)
    except Exception:
        pass


def _load_budget_lookup(*, eng: Engine) -> dict[tuple[str, int, int], float]:
    budget_lookup: dict[tuple[str, int, int], float] = {}
    try:
        with eng.connect() as conn:
            budget_rows = conn.execute(
                text("SELECT bl, year, month, budget FROM budget")
            ).mappings().all()
        for row in budget_rows:
            bl_key = str(row["bl"] or "").strip()
            if bl_key:
                budget_lookup[(bl_key, int(row["year"]), int(row["month"]))] = float(
                    row["budget"] or 0
                )
    except Exception:
        return {}
    return budget_lookup


def _income_bl_from_row(row) -> str | None:
    stored = row.get("business_line")
    if stored:
        mapped = BUSINESS_LINE_TO_INCOME_ROW.get(str(stored).strip())
        if mapped:
            return mapped
    business_line = classify_business_line(
        row.get("name"),
        row.get("memo_description"),
    )
    return BUSINESS_LINE_TO_INCOME_ROW.get(business_line)


def _aggregate_facturado_buckets(
    rows: list,
) -> dict[tuple[str, int, int], float]:
    buckets: dict[tuple[str, int, int], float] = {}
    for row in rows:
        amount = row.get("amount")
        if amount is None:
            continue
        try:
            amount_f = float(amount)
        except (TypeError, ValueError):
            continue

        dt = pd.to_datetime(row.get("date"), errors="coerce")
        if pd.isna(dt):
            continue

        income_bl = _income_bl_from_row(row)
        if not income_bl:
            continue

        key = (income_bl, int(dt.year), int(dt.month))
        buckets[key] = buckets.get(key, 0.0) + amount_f
    return buckets


def _analytics_records_from_buckets(
    buckets: dict[tuple[str, int, int], float],
    *,
    budget_lookup: dict[tuple[str, int, int], float],
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for (bl, year, month), facturado in buckets.items():
        budget_val = budget_lookup.get((bl, year, month), 0.0)
        pct_execution = (facturado / budget_val * 100) if budget_val > 0 else None
        records.append(
            {
                "bl": bl,
                "year": year,
                "month": month,
                "facturado": facturado,
                "pct_execution": pct_execution,
            }
        )
    return records


def refresh_quickbooks_analytics(
    *,
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]] | None = None,
    eng: Engine | None = None,
) -> int:
    """
    Recalcula ``quickbooks_analytics`` desde ``quickbooks``.
    Si ``affected_periods`` se indica, solo actualiza esos meses; si no, recalcula todo.
    """
    db = eng or engine
    ensure_quickbooks_analytics_schema(db)
    budget_lookup = _load_budget_lookup(eng=db)

    if affected_periods:
        periods = sorted({(int(y), int(m)) for y, m in affected_periods})
        if not periods:
            return 0

        years, months = periods_to_arrays(periods)
        period_filter = quickbooks_period_filter_sql()
        with db.begin() as conn:
            delete_analytics_months(conn, "quickbooks_analytics", periods)
            rows = conn.execute(
                text(
                    f"""
                    SELECT date, amount, name, memo_description, business_line
                    FROM quickbooks
                    WHERE date IS NOT NULL
                    {quickbooks_income_transaction_filter_sql()}
                    {period_filter}
                    """
                ),
                {"years": years, "months": months},
            ).mappings().all()
            buckets = _aggregate_facturado_buckets(list(rows))
            records = _analytics_records_from_buckets(
                buckets,
                budget_lookup=budget_lookup,
            )
            if records:
                bulk_upsert_records(conn, _UPSERT_ANALYTICS_SQL, records)
            return len(records)

    sql = text(
        """
        SELECT date, amount, name, memo_description, business_line
        FROM quickbooks
        WHERE date IS NOT NULL
        """
        + quickbooks_income_transaction_filter_sql()
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        rows = []

    buckets = _aggregate_facturado_buckets(list(rows))
    records = _analytics_records_from_buckets(buckets, budget_lookup=budget_lookup)

    with db.begin() as conn:
        conn.execute(text("DELETE FROM quickbooks_analytics"))
        if records:
            bulk_upsert_records(conn, _UPSERT_ANALYTICS_SQL, records)

    return len(records)


def load_facturado_analytics_long(*, eng: Engine | None = None) -> pd.DataFrame:
    """Devuelve BL, YEAR, MONTH, FACTURADO y PCT_EXECUTION desde ``quickbooks_analytics``."""
    db = eng or engine
    ensure_quickbooks_analytics_schema(db)
    sql = text(
        """
        SELECT bl, year, month, facturado, pct_execution
        FROM quickbooks_analytics
        ORDER BY year, month, bl
        """
    )
    columns = ["BL", "YEAR", "MONTH", "FACTURADO", "PCT_EXECUTION"]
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
                "BL": normalize_bl_name(str(r["bl"]).strip()),
                "YEAR": int(r["year"]),
                "MONTH": int(r["month"]),
                "FACTURADO": float(r["facturado"] or 0),
                "PCT_EXECUTION": (
                    None
                    if r["pct_execution"] is None
                    else float(r["pct_execution"])
                ),
            }
            for r in rows
        ]
    )
