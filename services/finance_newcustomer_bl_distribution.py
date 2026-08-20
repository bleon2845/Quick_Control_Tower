"""Distribución de clientes nuevos por cantidad de líneas de negocio."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.database import engine
from services.finance_analytics_persist import (
    bulk_upsert_records,
    delete_analytics_months,
    finance_db_operational_hint,
)
from services.finance_customer_name_normalize import customer_name_lookup_key
from services.finance_customer_quickbooks import attach_assigned_bdm_to_records
from services.finance_bl_lines import INCOME_ROWS, normalize_bl_name
from services.finance_business_line import (
    BUSINESS_LINE_PENDING,
    BUSINESS_LINE_WAREHOUSE_LEASING,
)
from services.finance_db import ensure_finance_registers_schema
from services.finance_quickbooks_customer_bl_analytics import (
    build_customer_bl_analytics_long_from_quickbooks,
)
from services.finance_quickbooks_newcustomer_by_bdm import load_newcustomer_by_bdm_long
from utils.formatters import format_number

_TABLE = "quickbooks_newcustomer_bl_distribution"
MAX_BUSINESS_LINES = len(INCOME_ROWS)
_EXCLUDED_BL_FOR_LINE_COUNT = frozenset(
    {
        BUSINESS_LINE_PENDING,
        BUSINESS_LINE_WAREHOUSE_LEASING,
    }
)
COL_NAME_CUSTOMER = "name_customer"
COL_BDM = "bdm"
COL_BUSINESS_LINE_COUNT = "business_line_count"
COL_BUSINESS_LINES = "business_lines"
COL_NEW_CUSTOMER_AMOUNT = "new_customer_amount"

_UPSERT_SQL = text(
    """
    INSERT INTO quickbooks_newcustomer_bl_distribution (
        name_customer,
        bdm,
        assigned_bdm,
        year,
        month,
        business_line_count,
        business_lines,
        new_customer_amount,
        updated_at
    )
    VALUES (
        :name_customer,
        :bdm,
        :assigned_bdm,
        :year,
        :month,
        :business_line_count,
        :business_lines,
        :new_customer_amount,
        now()
    )
    ON CONFLICT (name_customer, bdm, year, month)
    DO UPDATE SET
        assigned_bdm = EXCLUDED.assigned_bdm,
        business_line_count = EXCLUDED.business_line_count,
        business_lines = EXCLUDED.business_lines,
        new_customer_amount = EXCLUDED.new_customer_amount,
        updated_at = now()
    """
)


def ensure_newcustomer_bl_distribution_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "037_quickbooks_newcustomer_bl_distribution.sql"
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


def _sort_periods(
    periods: Iterable[tuple[int, int]],
) -> list[tuple[int, int]]:
    return sorted({(int(y), int(m)) for y, m in periods}, key=lambda p: (p[0], p[1]))


def _load_quickbooks_bl_lines_df(
    periods: list[tuple[int, int]] | None = None,
) -> pd.DataFrame:
    """Líneas de negocio por cliente desde ``quickbooks`` (no analytics cache)."""
    if periods:
        return build_customer_bl_analytics_long_from_quickbooks(periods=list(periods))
    return build_customer_bl_analytics_long_from_quickbooks()


def _is_countable_business_line(value: object) -> bool:
    line = str(value or "").strip()
    if not line:
        return False
    if line in _EXCLUDED_BL_FOR_LINE_COUNT:
        return False
    normalized = normalize_bl_name(line)
    return normalized in INCOME_ROWS


def _business_lines_for_customer(
    bl_df: pd.DataFrame,
    *,
    name_customer: str,
    bdm: str,
    year: int,
    month: int,
) -> list[str]:
    if bl_df.empty:
        return []
    name_key = customer_name_lookup_key(name_customer)
    bdm_key = str(bdm or "").strip().casefold()
    names = bl_df["name_customer"].map(customer_name_lookup_key)
    commercials = bl_df["bdm"].astype(str).str.strip().str.casefold()
    subset = bl_df[
        (names == name_key)
        & (commercials == bdm_key)
        & (bl_df["year"] == int(year))
        & (bl_df["month"] == int(month))
    ].copy()
    if subset.empty:
        return []
    subset["_amount"] = pd.to_numeric(subset["amount"], errors="coerce").fillna(0)
    subset = subset[subset["_amount"] > 0]
    if subset.empty:
        return []
    lines: set[str] = set()
    for value in subset["business_line"].tolist():
        if not _is_countable_business_line(value):
            continue
        normalized = normalize_bl_name(str(value))
        if normalized:
            lines.add(normalized)
    return sorted(lines)


def build_newcustomer_bl_distribution_records(
    *,
    newcustomer_df: pd.DataFrame | None = None,
    customer_bl_df: pd.DataFrame | None = None,
    periods: list[tuple[int, int]] | None = None,
) -> list[dict[str, object]]:
    """Un registro por cliente nuevo con conteo de BL distintas en el mismo mes."""
    new_df = newcustomer_df if newcustomer_df is not None else load_newcustomer_by_bdm_long()
    if new_df.empty:
        return []

    target_periods = (
        _sort_periods(periods)
        if periods is not None
        else _sort_periods(
            (int(row["year"]), int(row["month"]))
            for _, row in new_df.drop_duplicates(["year", "month"]).iterrows()
        )
    )
    if not target_periods:
        return []

    bl_df = (
        customer_bl_df
        if customer_bl_df is not None
        else _load_quickbooks_bl_lines_df(periods=target_periods)
    )

    period_set = set(target_periods)
    filtered = new_df[
        new_df.apply(
            lambda row: (int(row["year"]), int(row["month"])) in period_set,
            axis=1,
        )
    ].copy()
    if filtered.empty:
        return []

    records: list[dict[str, object]] = []
    for _, row in filtered.iterrows():
        name = str(row.get("name_customer") or "").strip()
        bdm = str(row.get("bdm") or "").strip()
        year = int(row["year"])
        month = int(row["month"])
        if not name or not bdm:
            continue
        lines = _business_lines_for_customer(
            bl_df,
            name_customer=name,
            bdm=bdm,
            year=year,
            month=month,
        )
        bl_count = min(max(len(lines), 0), MAX_BUSINESS_LINES)
        records.append(
            {
                "name_customer": name,
                "bdm": bdm,
                "year": year,
                "month": month,
                "business_line_count": bl_count if bl_count > 0 else 1,
                "business_lines": ", ".join(lines),
                "new_customer_amount": float(row.get("amount") or 0),
            }
        )
    records.sort(
        key=lambda item: (
            int(item["year"]),
            int(item["month"]),
            str(item["bdm"]),
            str(item["name_customer"]),
        )
    )
    return records


def refresh_newcustomer_bl_distribution_for_periods(
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    *,
    eng: Engine | None = None,
) -> int:
    periods = _sort_periods(affected_periods)
    if not periods:
        return 0

    records = build_newcustomer_bl_distribution_records(periods=periods)
    db = eng or engine
    ensure_newcustomer_bl_distribution_schema(db)
    try:
        with db.begin() as conn:
            delete_analytics_months(conn, _TABLE, periods)
            if records:
                bulk_upsert_records(
                    conn,
                    _UPSERT_SQL,
                    attach_assigned_bdm_to_records(records, eng=eng),
                )
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def refresh_newcustomer_bl_distribution_from_scratch(*, eng: Engine | None = None) -> int:
    records = build_newcustomer_bl_distribution_records()
    db = eng or engine
    ensure_newcustomer_bl_distribution_schema(db)
    try:
        with db.begin() as conn:
            conn.execute(text(f"DELETE FROM {_TABLE}"))
            if records:
                bulk_upsert_records(
                    conn,
                    _UPSERT_SQL,
                    attach_assigned_bdm_to_records(records, eng=eng),
                )
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def load_newcustomer_bl_distribution_long(*, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_newcustomer_bl_distribution_schema(db)
    sql = text(
        """
        SELECT
            name_customer,
            bdm,
            assigned_bdm,
            year,
            month,
            business_line_count,
            business_lines,
            new_customer_amount
        FROM quickbooks_newcustomer_bl_distribution
        ORDER BY year, month, bdm, name_customer
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return pd.DataFrame(
            columns=[
                COL_NAME_CUSTOMER,
                COL_BDM,
                "year",
                "month",
                COL_BUSINESS_LINE_COUNT,
                COL_BUSINESS_LINES,
                COL_NEW_CUSTOMER_AMOUNT,
            ]
        )
    if not rows:
        return pd.DataFrame(
            columns=[
                COL_NAME_CUSTOMER,
                COL_BDM,
                "year",
                "month",
                COL_BUSINESS_LINE_COUNT,
                COL_BUSINESS_LINES,
                COL_NEW_CUSTOMER_AMOUNT,
            ]
        )
    return pd.DataFrame([dict(row) for row in rows])


def filter_newcustomer_bl_distribution(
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
        bl = normalize_bl_name(str(business_line).strip())
        out = out[
            out["business_lines"].map(
                lambda value: bl in [part.strip() for part in str(value or "").split(",") if part.strip()]
            )
        ]
    return out.reset_index(drop=True)


def aggregate_bl_count_buckets(df: pd.DataFrame) -> pd.DataFrame:
    """Agrupa clientes por cantidad de BL (1..6) con conteo y % del total."""
    columns = [COL_BUSINESS_LINE_COUNT, "customer_count", "pct_of_total"]
    if df.empty:
        return pd.DataFrame(columns=columns)

    working = df.copy()
    working[COL_BUSINESS_LINE_COUNT] = pd.to_numeric(
        working[COL_BUSINESS_LINE_COUNT],
        errors="coerce",
    ).fillna(1).astype(int)
    working[COL_BUSINESS_LINE_COUNT] = working[COL_BUSINESS_LINE_COUNT].clip(
        lower=1,
        upper=MAX_BUSINESS_LINES,
    )
    grouped = (
        working.groupby(COL_BUSINESS_LINE_COUNT, dropna=False)
        .size()
        .reset_index(name="customer_count")
    )
    total = int(grouped["customer_count"].sum())
    if total <= 0:
        return pd.DataFrame(columns=columns)

    full_index = pd.DataFrame({COL_BUSINESS_LINE_COUNT: list(range(1, MAX_BUSINESS_LINES + 1))})
    grouped = full_index.merge(grouped, on=COL_BUSINESS_LINE_COUNT, how="left")
    grouped["customer_count"] = grouped["customer_count"].fillna(0).astype(int)
    grouped["pct_of_total"] = grouped["customer_count"] / total * 100.0
    return grouped[columns]


def newcustomer_bl_distribution_for_display(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    display = df.copy()
    display = display.rename(
        columns={
            COL_NAME_CUSTOMER: "Name Customer",
            COL_BDM: "BDM",
            "year": "Year",
            "month": "Month",
            COL_BUSINESS_LINE_COUNT: "BL Count",
            COL_BUSINESS_LINES: "Business Lines",
            COL_NEW_CUSTOMER_AMOUNT: "Amount",
        }
    )
    if "Amount" in display.columns:
        display["Amount"] = display["Amount"].map(
            lambda v: format_number(float(v or 0), decimals=0)
        )
    return display


def build_newcustomer_bl_count_funnel_figure(
    summary: pd.DataFrame,
    *,
    title: str = "New customers by business-line count",
) -> go.Figure:
    fig = go.Figure()
    if summary is None or summary.empty:
        fig.update_layout(
            template="plotly_dark",
            title=title,
            paper_bgcolor="#0A0A0A",
            plot_bgcolor="#111111",
            font=dict(color="#F5F5F5"),
            height=420,
        )
        return fig

    labels = [
        f"{int(row[COL_BUSINESS_LINE_COUNT])} BL"
        for _, row in summary.iterrows()
        if int(row["customer_count"]) > 0
    ]
    values = [
        int(row["customer_count"])
        for _, row in summary.iterrows()
        if int(row["customer_count"]) > 0
    ]
    fig.add_trace(
        go.Funnel(
            name="Customers",
            y=labels,
            x=values,
            textinfo="value+percent initial",
            marker=dict(color="#FDD402"),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        title=title,
        paper_bgcolor="#0A0A0A",
        plot_bgcolor="#111111",
        font=dict(color="#F5F5F5"),
        height=420,
        margin=dict(l=20, r=20, t=56, b=20),
    )
    return fig
