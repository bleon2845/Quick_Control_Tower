"""Won Deals vs Finances Invoiced reconciliation."""

from __future__ import annotations

import calendar
import logging
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.commercial_kpi_matrix import _WON_KEYS_FOLD, _fold_accents, _norm_stage_str
from services.database import engine
from services.finance_customer_name_normalize import customer_name_lookup_key

logger = logging.getLogger("qct.commercial.won_invoiced")


def _load_invoiced_by_customer_month(eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    sql = text(
        """
        SELECT
            name_customer,
            year,
            month,
            MAX(NULLIF(btrim(assigned_bdm), '')) AS assigned_bdm,
            SUM(amount)::float AS invoiced_amount
        FROM quickbooks_customer_analytics
        GROUP BY name_customer, year, month
        """
    )
    try:
        with db.connect() as conn:
            df = pd.read_sql(sql, conn)
    except Exception:
        logger.exception("Failed to load quickbooks_customer_analytics for won vs invoiced")
        return pd.DataFrame(
            columns=["name_customer", "year", "month", "assigned_bdm", "invoiced_amount", "name_key"]
        )
    if df.empty:
        return df
    df["name_key"] = df["name_customer"].map(customer_name_lookup_key)
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    df["month"] = pd.to_numeric(df["month"], errors="coerce").astype("Int64")
    df["invoiced_amount"] = pd.to_numeric(df["invoiced_amount"], errors="coerce").fillna(0.0)
    return df


def build_won_vs_invoiced_rows(
    deals_df: pd.DataFrame,
    *,
    year: str = "Todos",
    month: str = "Todos",
    day: str = "Todos",
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    """
    Filas: mes/año del **cierre**, cliente, comercial, Amount CRM, Invoiced (mismo mes), % vs proyectado.

    El calendario (year/month/day) filtra por fecha de cierre — no por ``created_time`` —
    para alinear el filtro UI con la columna Month/Year y con QuickBooks del mes facturado.
    ``highlightNotInvoiced`` cuando no hay facturación en el mes del cierre.
    """
    if deals_df is None or deals_df.empty:
        return []

    d = deals_df.copy()
    sk = d["stage"].map(lambda v: _fold_accents(_norm_stage_str(v).casefold()))
    won = d.loc[sk.isin(_WON_KEYS_FOLD)].copy()
    if won.empty:
        return []

    def _series_or_empty(col: str) -> pd.Series:
        if col in won.columns:
            return won[col]
        return pd.Series(pd.NA, index=won.index)

    closing = pd.to_datetime(_series_or_empty("closing_date"), errors="coerce")
    # Fallback: stage_modified_time / created_time for month-year when closing_date missing.
    if closing.isna().any():
        sm = pd.to_datetime(_series_or_empty("stage_modified_time"), utc=True, errors="coerce")
        ct = pd.to_datetime(_series_or_empty("created_time"), utc=True, errors="coerce")
        # Align timezones: closing_date is often date-only (naive).
        if getattr(closing.dt, "tz", None) is None and getattr(sm.dt, "tz", None) is not None:
            sm = sm.dt.tz_localize(None)
            ct = ct.dt.tz_localize(None) if getattr(ct.dt, "tz", None) is not None else ct
        closing = closing.fillna(sm).fillna(ct)
    won = won.loc[closing.notna()].copy()
    closing = closing.loc[won.index]
    if won.empty:
        return []

    # Calendar filter on close date (matches displayed Month/Year + invoicing month).
    if year != "Todos":
        mask = closing.dt.year == int(year)
        won = won.loc[mask]
        closing = closing.loc[mask]
    if month != "Todos" and not won.empty:
        month_num = list(calendar.month_name).index(month)
        mask = closing.dt.month == month_num
        won = won.loc[mask]
        closing = closing.loc[mask]
    if day != "Todos" and not won.empty:
        mask = closing.dt.day == int(day)
        won = won.loc[mask]
        closing = closing.loc[mask]
    if won.empty:
        return []

    won["deal_year"] = closing.dt.year.astype(int)
    won["deal_month"] = closing.dt.month.astype(int)
    won["crm_amount"] = pd.to_numeric(
        won["amount"] if "amount" in won.columns else pd.Series(0.0, index=won.index),
        errors="coerce",
    ).fillna(0.0)
    won["account_name"] = (
        won["account_name"] if "account_name" in won.columns else pd.Series("", index=won.index)
    ).fillna("").astype(str).str.strip()
    won["owner_name"] = (
        won["owner_name"] if "owner_name" in won.columns else pd.Series("", index=won.index)
    ).fillna("").astype(str).str.strip()
    won = won.loc[won["account_name"] != ""].copy()
    if won.empty:
        return []
    won["name_key"] = won["account_name"].map(customer_name_lookup_key)

    invoiced = _load_invoiced_by_customer_month(eng=eng)
    if not invoiced.empty:
        inv = invoiced.rename(
            columns={
                "year": "deal_year",
                "month": "deal_month",
                "invoiced_amount": "invoiced_amount",
            }
        )
        merged = won.merge(
            inv[["name_key", "deal_year", "deal_month", "invoiced_amount", "assigned_bdm", "name_customer"]],
            on=["name_key", "deal_year", "deal_month"],
            how="left",
        )
    else:
        merged = won.copy()
        merged["invoiced_amount"] = 0.0
        merged["assigned_bdm"] = None
        merged["name_customer"] = None

    merged["invoiced_amount"] = pd.to_numeric(merged["invoiced_amount"], errors="coerce").fillna(0.0)
    rows: list[dict[str, Any]] = []
    for _, r in merged.sort_values(["deal_year", "deal_month", "account_name"], ascending=[False, False, True]).iterrows():
        crm = float(r["crm_amount"] or 0.0)
        inv_amt = float(r["invoiced_amount"] or 0.0)
        not_invoiced = inv_amt <= 0
        pct = round((inv_amt / crm) * 100.0, 1) if crm > 0 else None
        rows.append(
            {
                "dealYear": int(r["deal_year"]),
                "dealMonth": int(r["deal_month"]),
                "clientName": str(r["account_name"]),
                "commercial": str(r["owner_name"] or "") or "—",
                "crmAmount": crm,
                "invoicedAmount": inv_amt,
                "pctVsProjected": pct,
                "highlightNotInvoiced": not_invoiced,
            }
        )
    return rows
