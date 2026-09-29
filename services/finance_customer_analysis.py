"""Enriquecimiento del registro consolidado con clientes QuickBooks."""

from __future__ import annotations

import calendar

import pandas as pd

from services.finance_business_line import COL_NAME_CUSTOMER
from services.finance_customer_quickbooks import (
    load_customer_assigned_bdm_lookup,
    load_customer_bdm_lookup,
    lookup_catalog_value,
)
from services.finance_customer_name_normalize import customer_name_lookup_key
from services.finance_register_income import (
    COL_BUSINESS_LINE,
    filter_income_register_rows,
    filter_register_for_period,
)

COL_BDM = "BDM"
COL_ASSIGNED_BDM = "ASSIGNED BDM"
COL_AMOUNT = "Amount"


def enrich_consolidated_with_customers(
    consolidated: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> tuple[pd.DataFrame, list[str], pd.DataFrame, pd.DataFrame]:
    """
    Join ``Name Customer`` → ``customer_quickbooks`` (BDM).

    Returns:
        enriched register, missing customer names, customer summary, BL summary.
    """
    if consolidated is None or consolidated.empty:
        return consolidated, [], pd.DataFrame(), pd.DataFrame()

    lookup = load_customer_bdm_lookup()
    assigned_lookup = load_customer_assigned_bdm_lookup()
    enriched = consolidated.copy()

    if COL_NAME_CUSTOMER not in enriched.columns:
        enriched[COL_NAME_CUSTOMER] = ""

    enriched[COL_BDM] = enriched[COL_NAME_CUSTOMER].map(
        lambda value: lookup_catalog_value(lookup, value)
    )
    enriched[COL_ASSIGNED_BDM] = enriched[COL_NAME_CUSTOMER].map(
        lambda value: lookup_catalog_value(assigned_lookup, value)
    )

    period_df = filter_income_register_rows(
        filter_register_for_period(enriched, year=year, month=month)
    )
    income_names = {
        str(name).strip()
        for name in period_df[COL_NAME_CUSTOMER].dropna().unique()
        if str(name).strip()
    } if COL_NAME_CUSTOMER in period_df.columns else set()
    missing = sorted(
        name for name in income_names if customer_name_lookup_key(name) not in lookup
    )
    summary = build_customer_month_summary(period_df, year=year, month=month)
    bl_summary = build_customer_bl_month_summary(period_df, year=year, month=month)
    return enriched, missing, summary, bl_summary


def build_customer_bl_month_summary(
    register: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> pd.DataFrame:
    """Resumen Name Customer, BDM, Business Line y Amount del mes analizado."""
    period_label = f"{calendar.month_abbr[int(month)]} {int(year)}"
    columns = [COL_NAME_CUSTOMER, COL_BDM, COL_BUSINESS_LINE, period_label]

    if register is None or register.empty:
        return pd.DataFrame(columns=columns)

    working = register.copy()
    if COL_NAME_CUSTOMER not in working.columns:
        return pd.DataFrame(columns=columns)
    if COL_BUSINESS_LINE not in working.columns:
        working[COL_BUSINESS_LINE] = ""

    working["_amount"] = pd.to_numeric(working.get(COL_AMOUNT), errors="coerce")
    working = working[working["_amount"].notna()].copy()
    working = working[working[COL_BDM].astype(str).str.strip() != ""]
    working[COL_BUSINESS_LINE] = working[COL_BUSINESS_LINE].astype(str).str.strip()

    if working.empty:
        return pd.DataFrame(columns=columns)

    grouped = (
        working.groupby(
            [COL_NAME_CUSTOMER, COL_BDM, COL_BUSINESS_LINE],
            dropna=False,
        )["_amount"]
        .sum(min_count=1)
        .reset_index()
        .rename(columns={"_amount": period_label})
    )
    return append_customer_bl_summary_totals(
        grouped.sort_values(
            [COL_BDM, COL_NAME_CUSTOMER, COL_BUSINESS_LINE]
        ).reset_index(drop=True)
    )


def append_customer_bl_summary_totals(summary: pd.DataFrame) -> pd.DataFrame:
    """Añade fila TOTAL con la suma del mes analizado."""
    if summary.empty:
        return summary

    label_cols = (COL_NAME_CUSTOMER, COL_BDM, COL_BUSINESS_LINE)
    value_cols = [c for c in summary.columns if c not in label_cols]
    if not value_cols:
        return summary

    out = summary.copy()
    for col in value_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)

    totals = out[value_cols].sum(numeric_only=True, min_count=1)
    total_row: dict[str, object] = {
        COL_NAME_CUSTOMER: "TOTAL",
        COL_BDM: "",
        COL_BUSINESS_LINE: "",
    }
    for col in value_cols:
        total_row[col] = float(totals[col])
    return pd.concat([out, pd.DataFrame([total_row])], ignore_index=True)


def build_customer_month_summary(
    register: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> pd.DataFrame:
    """Resumen Name Customer, BDM y total Amount del mes analizado."""
    period_label = f"{calendar.month_abbr[int(month)]} {int(year)}"
    columns = [COL_NAME_CUSTOMER, COL_BDM, period_label]

    if register is None or register.empty:
        return pd.DataFrame(columns=columns)

    working = register.copy()
    if COL_NAME_CUSTOMER not in working.columns:
        return pd.DataFrame(columns=columns)

    working["_amount"] = pd.to_numeric(working.get(COL_AMOUNT), errors="coerce")
    working = working[working["_amount"].notna()].copy()
    working = working[working[COL_BDM].astype(str).str.strip() != ""]

    if working.empty:
        return pd.DataFrame(columns=columns)

    grouped = (
        working.groupby([COL_NAME_CUSTOMER, COL_BDM], dropna=False)["_amount"]
        .sum(min_count=1)
        .reset_index()
        .rename(columns={"_amount": period_label})
    )
    return append_customer_summary_totals(
        grouped.sort_values([COL_BDM, COL_NAME_CUSTOMER]).reset_index(drop=True)
    )


def append_customer_summary_totals(summary: pd.DataFrame) -> pd.DataFrame:
    """Añade fila TOTAL con la suma del mes analizado."""
    if summary.empty:
        return summary

    value_cols = [
        c for c in summary.columns if c not in (COL_NAME_CUSTOMER, COL_BDM)
    ]
    if not value_cols:
        return summary

    out = summary.copy()
    for col in value_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)

    totals = out[value_cols].sum(numeric_only=True, min_count=1)
    total_row: dict[str, object] = {COL_NAME_CUSTOMER: "TOTAL", COL_BDM: ""}
    for col in value_cols:
        total_row[col] = float(totals[col])
    return pd.concat([out, pd.DataFrame([total_row])], ignore_index=True)
