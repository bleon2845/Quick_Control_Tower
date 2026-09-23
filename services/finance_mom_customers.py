"""Month-over-Month Invoiced Customers: columnas del mes abierto."""

from __future__ import annotations

import calendar
from typing import Any

import pandas as pd
from sqlalchemy.engine import Engine

from services.finance_bl_lines import BL_WH_QUICK, canonical_bl_name
from services.finance_budget import _period_label
from services.finance_customer_name_normalize import customer_name_lookup_key
from services.finance_customer_quickbooks import (
    load_customer_assigned_bdm_lookup,
    load_customer_bdm_lookup,
    load_customer_name_spelling_lookup,
    lookup_catalog_value,
)
from services.finance_primus_parser import COL_BILLTO_AMOUNT, build_primus_validation_detail
from services.finance_services_summary import (
    COL_APROBADO,
    COL_EN_EJECUCION,
    COL_FINALIZADO,
    annotate_bi_smart_classification,
    filter_quickapp_for_analysis_period,
    load_services_snapshot,
)

MOM_LABEL_COLUMNS: tuple[str, ...] = (
    "Name Customer",
    "BDM",
    "ASSIGNED BDM",
    "Business Line",
)
MOM_INVOICED_SUFFIX = " Invoiced"
MOM_IN_PROGRESS_SUFFIX = " In Progress"
MOM_MONTH_TOTAL_SUFFIX = " Total"
MOM_ROW_TOTAL_COLUMN = "Total"

_IN_PROGRESS_COLUMNS = frozenset({COL_APROBADO, COL_FINALIZADO, COL_EN_EJECUCION})
_PRIMUS_CUSTOMER_COLUMNS = ("Third Party", "Shipper", "Vendor Name")


def open_month_column_names(year: int, month: int) -> tuple[str, str, str]:
    period = _period_label(int(year), int(month))
    return (
        f"{period}{MOM_INVOICED_SUFFIX}",
        f"{period}{MOM_IN_PROGRESS_SUFFIX}",
        f"{period}{MOM_MONTH_TOTAL_SUFFIX}",
    )


def mom_period_sort_key(col: str) -> tuple[int, int, int]:
    """Ordena meses cerrados y el bloque Invoiced / In Progress / Total del mes abierto."""
    name = str(col)
    if name == MOM_ROW_TOTAL_COLUMN:
        return (9999, 99, 9)
    type_order = 0
    base = name
    if name.endswith(MOM_IN_PROGRESS_SUFFIX):
        type_order = 1
        base = name[: -len(MOM_IN_PROGRESS_SUFFIX)].strip()
    elif name.endswith(MOM_INVOICED_SUFFIX):
        type_order = 0
        base = name[: -len(MOM_INVOICED_SUFFIX)].strip()
    elif name.endswith(MOM_MONTH_TOTAL_SUFFIX) and name != MOM_ROW_TOTAL_COLUMN:
        type_order = 2
        base = name[: -len(MOM_MONTH_TOTAL_SUFFIX)].strip()
    parts = base.split()
    if len(parts) != 2:
        return (0, 0, type_order)
    try:
        month_num = list(calendar.month_abbr).index(parts[0])
    except ValueError:
        month_num = 0
    try:
        year_num = int(parts[1])
    except ValueError:
        year_num = 0
    return (year_num, month_num, type_order)


def _empty_in_progress() -> pd.DataFrame:
    return pd.DataFrame(columns=["name_customer", "business_line", "amount"])


def _resolve_customer_name(raw: object, spelling_lookup: dict[str, str]) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    catalog = lookup_catalog_value(spelling_lookup, text)
    return catalog or text


def _primus_customer_name(row: dict[str, Any]) -> str:
    for col in _PRIMUS_CUSTOMER_COLUMNS:
        value = str(row.get(col) or "").strip()
        if value:
            return value
    return ""


def primus_in_progress_by_customer(primus_df: pd.DataFrame) -> pd.DataFrame:
    """In Progress Primus (LTL/FTL abiertos) por cliente y BL."""
    if primus_df is None or primus_df.empty:
        return _empty_in_progress()
    try:
        detail = build_primus_validation_detail(primus_df)
    except ValueError:
        return _empty_in_progress()
    if detail.empty or "BillTo Amount (num)" not in detail.columns:
        return _empty_in_progress()

    working = detail.copy()
    working["name_customer"] = [
        _primus_customer_name(record) for record in working.to_dict(orient="records")
    ]
    working = working[working["name_customer"].astype(str).str.strip() != ""]
    if working.empty:
        return _empty_in_progress()

    working["business_line"] = working["Fila resumen (BL)"].map(
        lambda value: canonical_bl_name(str(value))
    )
    working["amount"] = pd.to_numeric(working["BillTo Amount (num)"], errors="coerce").fillna(0)
    working = working[working["amount"] != 0]
    if working.empty:
        return _empty_in_progress()
    return (
        working.groupby(["name_customer", "business_line"], dropna=False)["amount"]
        .sum()
        .reset_index()
    )


def quickapp_in_progress_by_customer(quickapp_df: pd.DataFrame) -> pd.DataFrame:
    """In Progress QuickApp (APROBADO / FINALIZADO / EN EJECUCIÓN) por Empresa y BL."""
    if quickapp_df is None or quickapp_df.empty:
        return _empty_in_progress()
    annotated = annotate_bi_smart_classification(quickapp_df)
    used = annotated[
        annotated["Fila resumen (BL)"].notna()
        & annotated["Columna resumen"].isin(_IN_PROGRESS_COLUMNS)
    ].copy()
    if used.empty:
        return _empty_in_progress()

    empresa_col = "Empresa" if "Empresa" in used.columns else None
    if empresa_col is None:
        return _empty_in_progress()
    used["name_customer"] = used[empresa_col].map(lambda value: str(value or "").strip())
    used = used[used["name_customer"] != ""]
    if used.empty:
        return _empty_in_progress()

    used["business_line"] = used["Fila resumen (BL)"].map(
        lambda value: canonical_bl_name(str(value))
    )
    used["amount"] = pd.to_numeric(used["Precio Total"], errors="coerce").fillna(0)
    used = used[(used["amount"] != 0) & (used["business_line"] != BL_WH_QUICK)]
    if used.empty:
        return _empty_in_progress()
    return (
        used.groupby(["name_customer", "business_line"], dropna=False)["amount"]
        .sum()
        .reset_index()
    )


def _catalog_lookups(*, eng: Engine | None = None) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    try:
        spelling = load_customer_name_spelling_lookup(eng=eng)
        bdm = load_customer_bdm_lookup(eng=eng)
        assigned = load_customer_assigned_bdm_lookup(eng=eng)
    except Exception:
        return {}, {}, {}
    return spelling, bdm, assigned


def load_open_month_customer_in_progress(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
    primus_df: pd.DataFrame | None = None,
    quickapp_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Combina Primus + QuickApp del mes abierto; WH QUICK no se reparte por cliente."""
    from services.finance_closed_month import is_finance_month_closed
    from services.finance_db import load_primus_dataframe

    if is_finance_month_closed(year, month, eng=eng):
        return _empty_in_progress()

    if primus_df is None:
        try:
            primus_df = load_primus_dataframe(eng=eng)
        except Exception:
            primus_df = pd.DataFrame()
    if quickapp_df is None:
        try:
            raw = load_services_snapshot(year=year, month=month, eng=eng)
            quickapp_df = filter_quickapp_for_analysis_period(
                raw,
                year=year,
                month=month,
            )
        except Exception:
            quickapp_df = pd.DataFrame()

    parts = [
        primus_in_progress_by_customer(primus_df),
        quickapp_in_progress_by_customer(quickapp_df),
    ]
    nonempty = [part for part in parts if part is not None and not part.empty]
    if not nonempty:
        return _empty_in_progress()

    spelling, _, _ = _catalog_lookups(eng=eng)
    combined = pd.concat(nonempty, ignore_index=True)
    combined["name_customer"] = combined["name_customer"].map(
        lambda value: _resolve_customer_name(value, spelling)
    )
    combined["business_line"] = combined["business_line"].map(
        lambda value: canonical_bl_name(str(value))
    )
    combined["amount"] = pd.to_numeric(combined["amount"], errors="coerce").fillna(0)
    combined = combined[
        (combined["name_customer"].astype(str).str.strip() != "")
        & (combined["business_line"] != BL_WH_QUICK)
        & (combined["amount"] != 0)
    ]
    if combined.empty:
        return _empty_in_progress()
    return (
        combined.groupby(["name_customer", "business_line"], dropna=False)["amount"]
        .sum()
        .reset_index()
    )


def _match_key(name: object, business_line: object) -> tuple[str, str]:
    return customer_name_lookup_key(name), canonical_bl_name(str(business_line or ""))


def _empty_pivot() -> pd.DataFrame:
    return pd.DataFrame(columns=[*MOM_LABEL_COLUMNS, MOM_ROW_TOTAL_COLUMN])


def overlay_open_month_on_mom_pivot(
    pivot: pd.DataFrame,
    in_progress: pd.DataFrame,
    *,
    year: int,
    month: int,
    spelling_lookup: dict[str, str] | None = None,
    bdm_lookup: dict[str, str] | None = None,
    assigned_lookup: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Sustituye el mes abierto por Invoiced / In Progress / Total (Invoiced + In Progress)."""
    invoiced_col, in_progress_col, month_total_col = open_month_column_names(year, month)
    period = _period_label(int(year), int(month))
    spelling = spelling_lookup if spelling_lookup is not None else {}
    bdm_map = bdm_lookup if bdm_lookup is not None else {}
    assigned_map = assigned_lookup if assigned_lookup is not None else {}

    working = pivot.copy() if pivot is not None and not pivot.empty else _empty_pivot()
    for col in MOM_LABEL_COLUMNS:
        if col not in working.columns:
            working[col] = ""

    if period in working.columns:
        working = working.rename(columns={period: invoiced_col})
    if invoiced_col not in working.columns:
        working[invoiced_col] = 0.0
    working[invoiced_col] = pd.to_numeric(working[invoiced_col], errors="coerce").fillna(0)
    working[in_progress_col] = 0.0

    index_by_key: dict[tuple[str, str], list[int]] = {}
    for idx, row in working.iterrows():
        key = _match_key(row.get("Name Customer"), row.get("Business Line"))
        if not key[0] or not key[1]:
            continue
        index_by_key.setdefault(key, []).append(int(idx))

    extra_rows: list[dict[str, Any]] = []
    progress = in_progress if in_progress is not None else _empty_in_progress()
    if not progress.empty:
        for record in progress.to_dict(orient="records"):
            amount = float(pd.to_numeric(record.get("amount"), errors="coerce") or 0)
            if amount == 0:
                continue
            name = _resolve_customer_name(record.get("name_customer"), spelling)
            bl = canonical_bl_name(str(record.get("business_line") or ""))
            if not name or not bl or bl == BL_WH_QUICK:
                continue
            key = _match_key(name, bl)
            targets = index_by_key.get(key, [])
            if targets:
                chosen = targets[0]
                for idx in targets:
                    bdm = str(working.at[idx, "BDM"] or "").strip()
                    assigned = str(working.at[idx, "ASSIGNED BDM"] or "").strip()
                    if bdm and assigned and bdm == assigned:
                        chosen = idx
                        break
                working.at[chosen, in_progress_col] = (
                    float(working.at[chosen, in_progress_col] or 0) + amount
                )
                continue

            extra_rows.append(
                {
                    "Name Customer": name,
                    "BDM": lookup_catalog_value(bdm_map, name),
                    "ASSIGNED BDM": lookup_catalog_value(assigned_map, name),
                    "Business Line": bl,
                    invoiced_col: 0.0,
                    in_progress_col: amount,
                }
            )

    if extra_rows:
        extra = pd.DataFrame(extra_rows)
        for col in working.columns:
            if col not in extra.columns:
                extra[col] = 0.0 if col not in MOM_LABEL_COLUMNS else ""
        extra = extra.reindex(columns=working.columns, fill_value=0.0)
        working = pd.concat([working, extra], ignore_index=True)

    working[invoiced_col] = pd.to_numeric(working[invoiced_col], errors="coerce").fillna(0)
    working[in_progress_col] = pd.to_numeric(working[in_progress_col], errors="coerce").fillna(0)
    working[month_total_col] = working[invoiced_col] + working[in_progress_col]

    value_cols = [col for col in working.columns if col not in MOM_LABEL_COLUMNS]
    ordered_months = sorted(
        [col for col in value_cols if col != MOM_ROW_TOTAL_COLUMN],
        key=mom_period_sort_key,
    )
    total_sources = [
        col
        for col in ordered_months
        if col not in {invoiced_col, in_progress_col}
    ]
    working[MOM_ROW_TOTAL_COLUMN] = working[total_sources].sum(axis=1, numeric_only=True)
    ordered = [*MOM_LABEL_COLUMNS, *ordered_months, MOM_ROW_TOTAL_COLUMN]
    working = working.loc[:, [col for col in ordered if col in working.columns]]
    if working.empty:
        return working
    return working.sort_values(
        ["BDM", "ASSIGNED BDM", "Name Customer", "Business Line"],
        ignore_index=True,
    )


def build_mom_customers_table_df(
    invoiced_source: pd.DataFrame,
    *,
    year: int,
    month: int,
    in_progress: pd.DataFrame | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    from services.finance_customer_summary import build_customer_summary_pivot_df

    pivot = (
        build_customer_summary_pivot_df(invoiced_source)
        if invoiced_source is not None and not invoiced_source.empty
        else _empty_pivot()
    )
    spelling, bdm_map, assigned_map = _catalog_lookups(eng=eng)
    progress = in_progress if in_progress is not None else _empty_in_progress()
    return overlay_open_month_on_mom_pivot(
        pivot,
        progress,
        year=year,
        month=month,
        spelling_lookup=spelling,
        bdm_lookup=bdm_map,
        assigned_lookup=assigned_map,
    )
