"""Clientes/BL que facturaron el mes anterior al de Analysis pero no en el mes de Analysis."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.database import engine
from services.finance_analytics_persist import (
    bulk_upsert_records,
    finance_db_operational_hint,
)
from services.finance_customer_quickbooks import (
    attach_assigned_bdm_to_records,
    fill_missing_assigned_bdm,
)
from services.finance_bl_lines import (
    canonical_bl_name,
    normalize_bl_name,
)
from services.finance_business_line import (
    BUSINESS_LINE_PENDING,
    BUSINESS_LINE_WAREHOUSE_LEASING,
)
from services.finance_db import ensure_finance_registers_schema
from services.finance_quickbooks_customer_bl_analytics import (
    ensure_customer_bl_analytics_populated,
    load_customer_bl_analytics_long,
)
from utils.formatters import format_number

_TABLE = "quickbooks_customer_inactive_bl_snapshot"
_EXCLUDED_BL = frozenset(
    {
        BUSINESS_LINE_PENDING,
        BUSINESS_LINE_WAREHOUSE_LEASING,
        normalize_bl_name(BUSINESS_LINE_PENDING),
        normalize_bl_name(BUSINESS_LINE_WAREHOUSE_LEASING),
    }
)


def ensure_customer_inactive_bl_snapshot_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "043_quickbooks_customer_inactive_bl_snapshot.sql"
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


def _prior_period(year: int, month: int) -> tuple[int, int]:
    if int(month) == 1:
        return int(year) - 1, 12
    return int(year), int(month) - 1


def _is_included_business_line(value: object) -> bool:
    line = str(value or "").strip()
    if not line:
        return False
    normalized = normalize_bl_name(line)
    if line in _EXCLUDED_BL or normalized in _EXCLUDED_BL:
        return False
    return True


def _active_bl_keys(df: pd.DataFrame) -> set[tuple[str, str, str]]:
    if df.empty:
        return set()
    working = df.copy()
    working["amount"] = pd.to_numeric(working["amount"], errors="coerce").fillna(0)
    working = working[working["amount"] > 0]
    working = working[working["business_line"].map(_is_included_business_line)]
    keys: set[tuple[str, str, str]] = set()
    for _, row in working.iterrows():
        name = str(row.get("name_customer") or "").strip()
        bdm = str(row.get("bdm") or "").strip()
        bl = canonical_bl_name(str(row.get("business_line") or ""))
        if name and bdm and bl:
            keys.add((name, bdm, bl))
    return keys


def _prior_bl_amounts(df: pd.DataFrame) -> dict[tuple[str, str, str], float]:
    if df.empty:
        return {}
    working = df.copy()
    working["amount"] = pd.to_numeric(working["amount"], errors="coerce").fillna(0)
    working = working[working["amount"] > 0]
    working = working[working["business_line"].map(_is_included_business_line)]
    amounts: dict[tuple[str, str, str], float] = {}
    for _, row in working.iterrows():
        name = str(row.get("name_customer") or "").strip()
        bdm = str(row.get("bdm") or "").strip()
        bl = canonical_bl_name(str(row.get("business_line") or ""))
        if not name or not bdm or not bl:
            continue
        key = (name, bdm, bl)
        amounts[key] = amounts.get(key, 0.0) + float(row["amount"])
    return amounts


def filter_customer_inactive_bl(
    df: pd.DataFrame,
    *,
    bdm: str | None = None,
    customer: str | None = None,
    business_line: str | None = None,
) -> pd.DataFrame:
    if df.empty:
        return df.copy()

    out = df.copy()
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


def enrich_inactive_bl_prior_amounts(
    df: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Completa montos del mes anterior desde analytics (corrige snapshots antiguos en cero)."""
    if df.empty:
        return df

    working = df.copy()
    ensure_customer_bl_analytics_populated(eng=eng)
    long_df = load_customer_bl_analytics_long(eng=eng)
    if long_df.empty:
        return working

    amounts: list[float] = []
    for _, row in working.iterrows():
        prior_year, prior_month = _prior_period(
            int(row["analysis_year"]),
            int(row["analysis_month"]),
        )
        prior_df = long_df[
            (long_df["year"] == prior_year) & (long_df["month"] == prior_month)
        ]
        prior_amounts = _prior_bl_amounts(prior_df)
        key = (
            str(row["name_customer"] or "").strip(),
            str(row["bdm"] or "").strip(),
            canonical_bl_name(str(row["business_line"] or "")),
        )
        amounts.append(float(prior_amounts.get(key, 0.0)))
    working["prior_month_amount"] = amounts
    return working


def build_customer_inactive_bl_records(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> list[dict[str, object]]:
    """Filas con facturación en el mes anterior y sin facturación en el mes de Analysis."""
    ensure_customer_bl_analytics_populated(eng=eng)
    long_df = load_customer_bl_analytics_long(eng=eng)
    if long_df.empty:
        return []

    prior_year, prior_month = _prior_period(year, month)
    prior_df = long_df[
        (long_df["year"] == prior_year) & (long_df["month"] == prior_month)
    ]
    current_df = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] == int(month))
    ]
    prior_keys = _active_bl_keys(prior_df)
    current_keys = _active_bl_keys(current_df)
    inactive_keys = sorted(prior_keys - current_keys)
    prior_amounts = _prior_bl_amounts(prior_df)

    records: list[dict[str, object]] = []
    for name, bdm, bl in inactive_keys:
        records.append(
            {
                "name_customer": name,
                "bdm": bdm,
                "assigned_bdm": "",
                "business_line": bl,
                "analysis_year": int(year),
                "analysis_month": int(month),
                "prior_month_amount": float(prior_amounts.get((name, bdm, bl), 0.0)),
            }
        )
    records.sort(
        key=lambda item: (
            -float(item["prior_month_amount"]),
            str(item["bdm"]),
            str(item["name_customer"]),
            str(item["business_line"]),
        )
    )
    return records


_UPSERT_SQL = text(
    """
    INSERT INTO quickbooks_customer_inactive_bl_snapshot (
        name_customer,
        bdm,
        assigned_bdm,
        business_line,
        analysis_year,
        analysis_month,
        prior_month_amount,
        updated_at
    )
    VALUES (
        :name_customer,
        :bdm,
        :assigned_bdm,
        :business_line,
        :analysis_year,
        :analysis_month,
        :prior_month_amount,
        now()
    )
    ON CONFLICT (name_customer, bdm, business_line)
    DO UPDATE SET
        assigned_bdm = EXCLUDED.assigned_bdm,
        analysis_year = EXCLUDED.analysis_year,
        analysis_month = EXCLUDED.analysis_month,
        prior_month_amount = EXCLUDED.prior_month_amount,
        updated_at = now()
    """
)


def refresh_customer_inactive_bl_snapshot(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> int:
    """Reemplaza el snapshot para el mes de Analysis indicado."""
    records = build_customer_inactive_bl_records(year=year, month=month, eng=eng)
    db = eng or engine
    ensure_customer_inactive_bl_snapshot_schema(db)
    payload = attach_assigned_bdm_to_records(records, eng=eng) if records else []
    try:
        with db.begin() as conn:
            conn.execute(
                text(
                    f"""
                    DELETE FROM {_TABLE}
                    WHERE analysis_year = :year AND analysis_month = :month
                    """
                ),
                {"year": int(year), "month": int(month)},
            )
            if payload:
                bulk_upsert_records(conn, _UPSERT_SQL, payload)
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def inactive_snapshot_periods_for_sync(
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]] | None = None,
    *,
    eng: Engine | None = None,
) -> frozenset[tuple[int, int]]:
    """Meses a reconstruir en el ETL: afectados + mes abierto + default día 10."""
    periods = {(int(year), int(month)) for year, month in (affected_periods or ())}
    try:
        from services.finance_closed_month import open_finance_month

        periods.add(open_finance_month(eng=eng))
    except Exception:
        pass
    try:
        from services.finance_view_context import calendar_default_analysis_period

        periods.add(calendar_default_analysis_period())
    except Exception:
        pass
    return frozenset(periods)


def refresh_customer_inactive_bl_snapshot_for_periods(
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    *,
    eng: Engine | None = None,
) -> int:
    periods = sorted({(int(year), int(month)) for year, month in affected_periods})
    if not periods:
        return 0
    total = 0
    for year, month in periods:
        total += refresh_customer_inactive_bl_snapshot(year=year, month=month, eng=eng)
    return total


def load_customer_inactive_bl_snapshot(*, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_customer_inactive_bl_snapshot_schema(db)
    sql = text(
        """
        SELECT
            name_customer,
            bdm,
            assigned_bdm,
            business_line,
            analysis_year,
            analysis_month,
            prior_month_amount
        FROM quickbooks_customer_inactive_bl_snapshot
        ORDER BY prior_month_amount DESC, bdm, name_customer, business_line
        """
    )
    columns = [
        "name_customer",
        "bdm",
        "assigned_bdm",
        "business_line",
        "analysis_year",
        "analysis_month",
        "prior_month_amount",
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
                "name_customer": str(r["name_customer"] or "").strip(),
                "bdm": str(r["bdm"] or "").strip(),
                "assigned_bdm": str(r["assigned_bdm"] or "").strip(),
                "business_line": str(r["business_line"] or "").strip(),
                "analysis_year": int(r["analysis_year"]),
                "analysis_month": int(r["analysis_month"]),
                "prior_month_amount": float(r.get("prior_month_amount") or 0),
            }
            for r in rows
        ]
    )


def customer_inactive_bl_for_display(
    df: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    if df.empty:
        return df

    working = enrich_inactive_bl_prior_amounts(df, eng=eng)
    working = fill_missing_assigned_bdm(working, eng=eng)
    working["prior_month_amount"] = pd.to_numeric(
        working.get("prior_month_amount"),
        errors="coerce",
    ).fillna(0.0)
    working = working.sort_values(
        ["prior_month_amount", "bdm", "name_customer", "business_line"],
        ascending=[False, True, True, True],
        ignore_index=True,
    )
    working["priority"] = range(1, len(working) + 1)

    display = working.rename(
        columns={
            "priority": "Priority",
            "name_customer": "Name Customer",
            "bdm": "BDM",
            "assigned_bdm": "ASSIGNED BDM",
            "business_line": "Business Line",
            "prior_month_amount": "Prior Month Amount",
        }
    )
    display["Prior Month Amount"] = display["Prior Month Amount"].map(
        lambda value: format_number(float(value or 0), decimals=0)
    )
    return display[
        ["Priority", "Name Customer", "BDM", "ASSIGNED BDM", "Business Line", "Prior Month Amount"]
    ]
