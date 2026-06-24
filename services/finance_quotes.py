"""Persistencia, filtros y métricas de cotizaciones Drayage / FTL."""

from __future__ import annotations

import calendar

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_analytics_persist import bulk_execute_records
from services.finance_bl_lines import BL_DRAYAGE, BL_FTL
from services.finance_db import ensure_finance_registers_schema
from services.finance_quotes_parser import QuotesParseResult, _coerce_money, _coerce_profit_pct, _normalize_status
from utils.formatters import format_number

_TABLE = "quotes_consolidated"
_QUOTE_BL_OPTIONS: tuple[str, ...] = (BL_DRAYAGE, BL_FTL)
_BL_CHART_LABELS: dict[str, str] = {
    BL_DRAYAGE: "Drayage",
    BL_FTL: "FTL",
}

_INSERT_SQL = text(
    """
    INSERT INTO quotes_consolidated (
        business_line,
        year,
        month,
        month_label,
        quote_date,
        email_subject,
        customer,
        bdm,
        origin,
        destination,
        type_of_vehicle,
        quote_or_id,
        rate,
        cost,
        profit,
        profit_pct,
        status,
        reason,
        comments,
        updated_at
    )
    VALUES (
        :business_line,
        :year,
        :month,
        :month_label,
        :quote_date,
        :email_subject,
        :customer,
        :bdm,
        :origin,
        :destination,
        :type_of_vehicle,
        :quote_or_id,
        :rate,
        :cost,
        :profit,
        :profit_pct,
        :status,
        :reason,
        :comments,
        now()
    )
    """
)


@dataclass(frozen=True)
class QuotesSummaryMetrics:
    quote_count: int
    total_rate: float
    total_cost: float
    total_profit: float
    won_count: int
    lost_count: int
    pending_count: int
    success_rate_pct: float


def ensure_quotes_consolidated_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "038_quotes_consolidated.sql"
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


def _text(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def _resolve_row_period(
    row: pd.Series,
    *,
    default_year: int,
    default_month: int,
) -> tuple[int, int] | None:
    row_year = row.get("_parsed_year")
    row_month = row.get("_parsed_month")
    if row_year is not None and row_month is not None and not pd.isna(row_year) and not pd.isna(row_month):
        return int(row_year), int(row_month)

    label_month = row.get("_month_from_label")
    if label_month is not None and not pd.isna(label_month):
        label_year = row.get("_year_from_label")
        year_val = int(label_year) if label_year is not None and not pd.isna(label_year) else int(default_year)
        return year_val, int(label_month)

    status = _normalize_status(row.get("Status"))
    if status and (
        _text(row.get("Customer"))
        or _text(row.get("Email Subject"))
        or _coerce_money(row.get("Rate")) != 0
    ):
        return int(default_year), int(default_month)
    return None


def _records_from_parse_result(
    result: QuotesParseResult,
    *,
    default_year: int,
    default_month: int,
) -> list[dict[str, object]]:
    df = result.dataframe
    if df.empty:
        return []

    records: list[dict[str, object]] = []
    for _, row in df.iterrows():
        period = _resolve_row_period(
            row,
            default_year=int(default_year),
            default_month=int(default_month),
        )
        if period is None:
            continue
        row_year, row_month = period

        quote_date = row.get("_quote_date")
        quote_date_value = None
        if quote_date is not None and not pd.isna(quote_date):
            quote_date_value = pd.Timestamp(quote_date).date()

        record: dict[str, object] = {
            "business_line": result.business_line,
            "year": row_year,
            "month": row_month,
            "month_label": _text(row.get("_month_label") or row.get("Month")),
            "quote_date": quote_date_value,
            "email_subject": _text(row.get("Email Subject")),
            "customer": _text(row.get("Customer")),
            "bdm": _text(row.get("BDM")),
            "origin": _text(row.get("Origin")),
            "destination": _text(row.get("Destination")),
            "type_of_vehicle": None,
            "quote_or_id": None,
            "rate": _coerce_money(row.get("Rate")),
            "cost": _coerce_money(row.get("Cost")),
            "profit": _coerce_money(row.get("Profit")),
            "profit_pct": _coerce_profit_pct(row.get("% Profit")),
            "status": _normalize_status(row.get("Status")),
            "reason": _text(row.get("Reason")),
            "comments": _text(row.get("Comments")),
        }
        if result.business_line == BL_FTL:
            record["type_of_vehicle"] = _text(row.get("type of vehicle")) or None
            record["quote_or_id"] = _text(row.get("Quote or ID")) or None
        records.append(record)
    return records


def _delete_quotes_for_periods(
    conn,
    business_line: str,
    periods: set[tuple[int, int]],
) -> None:
    for row_year, row_month in periods:
        conn.execute(
            text(
                f"""
                DELETE FROM {_TABLE}
                WHERE business_line = :business_line
                  AND year = :year
                  AND month = :month
                """
            ),
            {
                "business_line": business_line,
                "year": int(row_year),
                "month": int(row_month),
            },
        )


def sync_quotes_from_uploaded_file(
    dataframe: pd.DataFrame,
    *,
    business_line: str,
    default_year: int,
    default_month: int,
    eng: Engine | None = None,
) -> int:
    """Reemplaza en BD los meses presentes en un archivo de cotizaciones subido."""
    ensure_quotes_consolidated_schema(eng)
    if dataframe.empty:
        return 0

    db = eng or engine
    parse_result = QuotesParseResult(
        business_line=business_line,
        dataframe=dataframe,
    )
    records = _records_from_parse_result(
        parse_result,
        default_year=int(default_year),
        default_month=int(default_month),
    )
    if not records:
        return 0

    periods = {(int(record["year"]), int(record["month"])) for record in records}
    with db.begin() as conn:
        _delete_quotes_for_periods(conn, business_line, periods)
        bulk_execute_records(conn, _INSERT_SQL, records)
    return len(records)


def sync_quotes_for_analysis_period(
    *,
    ftl_df: pd.DataFrame | None,
    year: int,
    month: int,
    eng: Engine | None = None,
) -> int:
    """Reemplaza cotizaciones FTL del mes/año de análisis cargadas en sesión."""
    ensure_quotes_consolidated_schema(eng)
    db = eng or engine

    if ftl_df is None or ftl_df.empty:
        return 0

    analysis_period = {(int(year), int(month))}
    parse_result = QuotesParseResult(
        business_line=BL_FTL,
        dataframe=ftl_df,
    )
    records = _records_from_parse_result(
        parse_result,
        default_year=int(year),
        default_month=int(month),
    )
    period_records = [
        record
        for record in records
        if record["year"] == int(year) and record["month"] == int(month)
    ]
    with db.begin() as conn:
        _delete_quotes_for_periods(conn, BL_FTL, analysis_period)
        if not period_records:
            return 0
        bulk_execute_records(conn, _INSERT_SQL, period_records)
    return len(period_records)


def quotes_consolidated_has_period(
    year: int,
    month: int,
    *,
    eng: Engine | None = None,
) -> bool:
    """True si ``quotes_consolidated`` tiene filas para el mes de análisis."""
    ensure_quotes_consolidated_schema(eng)
    db = eng or engine
    sql = text(
        f"""
        SELECT EXISTS (
            SELECT 1
            FROM {_TABLE}
            WHERE year = :year AND month = :month
        ) AS found
        """
    )
    with db.connect() as conn:
        found = conn.execute(sql, {"year": int(year), "month": int(month)}).scalar()
    return bool(found)


def load_quotes_consolidated_long(*, eng: Engine | None = None) -> pd.DataFrame:
    ensure_quotes_consolidated_schema(eng)
    db = eng or engine
    sql = text(
        f"""
        SELECT
            business_line,
            year,
            month,
            month_label,
            quote_date,
            email_subject,
            customer,
            bdm,
            origin,
            destination,
            type_of_vehicle,
            quote_or_id,
            rate,
            cost,
            profit,
            profit_pct,
            status,
            reason,
            comments
        FROM {_TABLE}
        ORDER BY year, month, business_line, quote_date NULLS LAST, customer
        """
    )
    with db.connect() as conn:
        return pd.read_sql(sql, conn)


def load_quotes_display_long(
    *,
    year: int | None = None,
    month: int | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Cotizaciones para pantalla: Drayage desde ``quotes_quickapp`` + FTL desde archivo."""
    from services.finance_quotes_quickapp import (
        load_quotes_quickapp_dataframe,
        quotes_quickapp_as_consolidated_df,
    )

    file_quotes = load_quotes_consolidated_long(eng=eng)
    if year is not None and month is not None:
        quickapp = load_quotes_quickapp_dataframe(year=year, month=month, eng=eng)
    else:
        quickapp = load_quotes_quickapp_dataframe(eng=eng)
    quickapp_quotes = quotes_quickapp_as_consolidated_df(quickapp)
    if file_quotes.empty:
        return quickapp_quotes
    if quickapp_quotes.empty:
        return file_quotes
    return pd.concat([quickapp_quotes, file_quotes], ignore_index=True)


def available_quote_business_lines(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return []
    values = {
        str(v).strip()
        for v in df["business_line"].dropna().unique()
        if str(v).strip() in _QUOTE_BL_OPTIONS
    }
    return [bl for bl in _QUOTE_BL_OPTIONS if bl in values]


def filter_quotes_consolidated(
    df: pd.DataFrame,
    *,
    business_line: str | None = None,
    year: int | None = None,
    month: int | None = None,
    customer: str | None = None,
    bdm: str | None = None,
) -> pd.DataFrame:
    if df.empty:
        return df
    working = df.copy()
    if business_line and business_line != "All":
        working = working[working["business_line"] == business_line]
    if year is not None:
        working = working[working["year"] == int(year)]
    if month is not None:
        working = working[working["month"] == int(month)]
    if customer and customer != "All":
        customer_key = _canonical_filter_key(customer)
        working = working[
            working["customer"].map(lambda value: _canonical_filter_key(value) == customer_key)
        ]
    if bdm and bdm != "All":
        bdm_key = _canonical_filter_key(bdm)
        working = working[
            working["bdm"].map(lambda value: _canonical_filter_key(value) == bdm_key)
        ]
    return working.reset_index(drop=True)


def _status_bucket(status: Any) -> str:
    text_val = _normalize_status(status).lower()
    if text_val == "won":
        return "won"
    if text_val == "lost":
        return "lost"
    if text_val == "pending":
        return "pending"
    return "other"


def compute_quotes_summary_metrics(df: pd.DataFrame) -> QuotesSummaryMetrics:
    if df.empty:
        return QuotesSummaryMetrics(
            quote_count=0,
            total_rate=0.0,
            total_cost=0.0,
            total_profit=0.0,
            won_count=0,
            lost_count=0,
            pending_count=0,
            success_rate_pct=0.0,
        )

    working = df.copy()
    working["_rate"] = pd.to_numeric(working["rate"], errors="coerce").fillna(0)
    working["_cost"] = pd.to_numeric(working["cost"], errors="coerce").fillna(0)
    working["_profit"] = pd.to_numeric(working["profit"], errors="coerce").fillna(0)
    working["_status_bucket"] = working["status"].map(_status_bucket)

    won_count = int((working["_status_bucket"] == "won").sum())
    lost_count = int((working["_status_bucket"] == "lost").sum())
    pending_count = int((working["_status_bucket"] == "pending").sum())
    denominator = lost_count + pending_count
    success_rate_pct = (
        float(won_count) / float(denominator) * 100.0 if denominator > 0 else 0.0
    )

    return QuotesSummaryMetrics(
        quote_count=len(working),
        total_rate=float(working["_rate"].sum()),
        total_cost=float(working["_cost"].sum()),
        total_profit=float(working["_profit"].sum()),
        won_count=won_count,
        lost_count=lost_count,
        pending_count=pending_count,
        success_rate_pct=success_rate_pct,
    )


def quotes_for_display(df: pd.DataFrame) -> pd.DataFrame:
    """Detalle de cotizaciones con columnas numéricas exportables (sumables en Excel)."""
    if df.empty:
        return df
    display = df.copy()
    if "quote_date" in display.columns:
        display["quote_date"] = pd.to_datetime(
            display["quote_date"], errors="coerce"
        ).dt.strftime("%Y-%m-%d")
    if "business_line" in display.columns:
        display["business_line"] = display["business_line"].astype(str).map(
            lambda value: _BL_CHART_LABELS.get(value.strip(), value)
        )
    for col in ("rate", "cost", "profit"):
        if col in display.columns:
            display[col] = pd.to_numeric(display[col], errors="coerce").round(2)
    if "profit_pct" in display.columns:
        rate = pd.to_numeric(display.get("rate"), errors="coerce")
        profit = pd.to_numeric(display.get("profit"), errors="coerce")
        stored_pct = pd.to_numeric(display["profit_pct"], errors="coerce")
        computed_pct = (profit / rate * 100.0).where(rate != 0, 0.0)
        display["profit_pct"] = stored_pct.where(stored_pct.notna(), computed_pct).round(2)
    rename = {
        "business_line": "Business Line",
        "year": "Year",
        "month": "Month",
        "month_label": "Month Label",
        "quote_date": "Date",
        "email_subject": "Email Subject",
        "customer": "Customer",
        "bdm": "BDM",
        "origin": "Origin",
        "destination": "Destination",
        "type_of_vehicle": "Type of Vehicle",
        "quote_or_id": "Quote or ID",
        "rate": "Rate",
        "cost": "Cost",
        "profit": "Profit",
        "profit_pct": "% Profit",
        "status": "Status",
        "reason": "Reason",
        "comments": "Comments",
    }
    display = display.rename(columns=rename)
    ordered = [
        "Business Line",
        "Year",
        "Month",
        "Month Label",
        "Date",
        "Quote or ID",
        "Email Subject",
        "BDM",
        "Origin",
        "Destination",
        "Type of Vehicle",
        "Customer",
        "Cost",
        "Rate",
        "Profit",
        "% Profit",
        "Status",
        "Reason",
        "Comments",
    ]
    present = [col for col in ordered if col in display.columns]
    return display.loc[:, present]


def month_filter_options() -> list[str]:
    return ["All"] + [name for name in calendar.month_name if name]


def year_filter_options(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return ["All"]
    years = sorted({int(v) for v in df["year"].dropna().unique()})
    return ["All"] + [str(year) for year in years]


def _canonical_filter_key(value: object) -> str:
    return " ".join(str(value or "").split()).casefold()


def customer_filter_options(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return ["All"]
    canonical_to_display: dict[str, str] = {}
    for raw in df["customer"].dropna().unique():
        text_val = str(raw).strip()
        if not text_val:
            continue
        key = _canonical_filter_key(text_val)
        canonical_to_display.setdefault(key, text_val)
    return ["All", *sorted(canonical_to_display.values(), key=_canonical_filter_key)]


def bdm_filter_options(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return ["All"]
    canonical_to_display: dict[str, str] = {}
    for raw in df["bdm"].dropna().unique():
        text_val = str(raw).strip()
        if not text_val:
            continue
        key = _canonical_filter_key(text_val)
        canonical_to_display.setdefault(key, text_val)
    return ["All", *sorted(canonical_to_display.values(), key=_canonical_filter_key)]


def _bl_chart_label(business_line: object) -> str:
    key = str(business_line or "").strip()
    return _BL_CHART_LABELS.get(key, key)


@dataclass(frozen=True)
class QuotesStatusCell:
    qty: int
    rate_usd: float
    profit: float

    @property
    def profit_pct(self) -> float:
        if self.rate_usd == 0:
            return 0.0
        return self.profit / self.rate_usd * 100.0


@dataclass(frozen=True)
class QuotesStatusSummaryRow:
    bl_label: str
    is_total: bool
    won: QuotesStatusCell
    pending: QuotesStatusCell
    lost: QuotesStatusCell


def _aggregate_status_bucket(subset: pd.DataFrame) -> QuotesStatusCell:
    if subset.empty:
        return QuotesStatusCell(0, 0.0, 0.0)
    rate = float(pd.to_numeric(subset["rate"], errors="coerce").fillna(0).sum())
    profit = float(pd.to_numeric(subset["profit"], errors="coerce").fillna(0).sum())
    return QuotesStatusCell(len(subset), rate, profit)


def _add_status_cells(left: QuotesStatusCell, right: QuotesStatusCell) -> QuotesStatusCell:
    return QuotesStatusCell(
        left.qty + right.qty,
        left.rate_usd + right.rate_usd,
        left.profit + right.profit,
    )


def build_quotes_status_summary(df: pd.DataFrame) -> list[QuotesStatusSummaryRow]:
    """Filas Drayage / FTL / TOTAL con métricas Won, Pending y Lost."""
    if df.empty:
        return []

    working = df.copy()
    working["_status_bucket"] = working["status"].map(_status_bucket)
    business_lines = _quote_business_lines(working)

    rows: list[QuotesStatusSummaryRow] = []
    total_won = QuotesStatusCell(0, 0.0, 0.0)
    total_pending = QuotesStatusCell(0, 0.0, 0.0)
    total_lost = QuotesStatusCell(0, 0.0, 0.0)

    for bl in business_lines:
        bl_df = working[working["business_line"] == bl]
        won = _aggregate_status_bucket(bl_df[bl_df["_status_bucket"] == "won"])
        pending = _aggregate_status_bucket(bl_df[bl_df["_status_bucket"] == "pending"])
        lost = _aggregate_status_bucket(bl_df[bl_df["_status_bucket"] == "lost"])
        rows.append(
            QuotesStatusSummaryRow(
                bl_label=_bl_chart_label(bl),
                is_total=False,
                won=won,
                pending=pending,
                lost=lost,
            )
        )
        total_won = _add_status_cells(total_won, won)
        total_pending = _add_status_cells(total_pending, pending)
        total_lost = _add_status_cells(total_lost, lost)

    rows.append(
        QuotesStatusSummaryRow(
            bl_label="TOTAL",
            is_total=True,
            won=total_won,
            pending=total_pending,
            lost=total_lost,
        )
    )
    return rows


def _effective_profit_pct(row: pd.Series) -> float:
    pct = pd.to_numeric(row.get("profit_pct"), errors="coerce")
    if pd.notna(pct):
        return float(pct)
    rate = pd.to_numeric(row.get("rate"), errors="coerce")
    profit = pd.to_numeric(row.get("profit"), errors="coerce")
    if pd.isna(rate) or float(rate) == 0 or pd.isna(profit):
        return 0.0
    return float(profit) / float(rate) * 100.0


def _quote_business_lines(df: pd.DataFrame) -> list[str]:
    business_lines = [
        bl for bl in _QUOTE_BL_OPTIONS if bl in set(df["business_line"].astype(str))
    ]
    if not business_lines:
        business_lines = sorted({str(v) for v in df["business_line"].dropna()})
    return business_lines


def _format_summary_qty(value: int) -> str:
    return "-" if value == 0 else str(value)


def _format_summary_usd(value: float) -> str:
    if value == 0:
        return "-"
    return f"$ {format_number(value, decimals=0)}"


def _format_summary_profit(value: float) -> str:
    if value == 0:
        return "-"
    return f"$ {format_number(value, decimals=0)}"


def _format_summary_pct(cell: QuotesStatusCell) -> str:
    if cell.qty == 0 or cell.rate_usd == 0:
        return "-"
    return f"{cell.profit_pct:.0f}%"


def format_quotes_status_summary_cell(cell: QuotesStatusCell) -> tuple[str, str, str, str]:
    return (
        _format_summary_qty(cell.qty),
        _format_summary_usd(cell.rate_usd),
        _format_summary_profit(cell.profit),
        _format_summary_pct(cell),
    )


def quotes_status_summary_to_dataframe(rows: list[QuotesStatusSummaryRow]) -> pd.DataFrame:
    """Convierte filas Won/Pending/Lost a DataFrame para export CSV."""
    if not rows:
        return pd.DataFrame()
    records: list[dict[str, str]] = []
    for row in rows:
        record: dict[str, str] = {"BL": row.bl_label}
        for status_name, cell in (
            ("WON", row.won),
            ("PENDING", row.pending),
            ("LOST", row.lost),
        ):
            qty, usd, profit, pct = format_quotes_status_summary_cell(cell)
            record[f"{status_name} QTY"] = qty
            record[f"{status_name} $ USD"] = usd
            record[f"{status_name} PROFIT"] = profit
            record[f"{status_name} % PROFIT"] = pct
        records.append(record)
    return pd.DataFrame(records)


def build_quotes_top_profit_display(
    df: pd.DataFrame,
    *,
    year: int,
    month: int,
    business_line: str = "All",
    customer: str = "All",
    bdm: str = "All",
    limit: int = 10,
) -> pd.DataFrame:
    """TOP N cotizaciones Pending por profit para el mes de análisis, con fila TOTAL."""
    subset = filter_quotes_consolidated(
        df,
        business_line=business_line,
        year=year,
        month=month,
        customer=customer,
        bdm=bdm,
    )
    if subset.empty:
        return pd.DataFrame()

    working = subset.copy()
    working["_status_bucket"] = working["status"].map(_status_bucket)
    working = working[working["_status_bucket"] == "pending"].reset_index(drop=True)
    if working.empty:
        return pd.DataFrame()

    working["_cost"] = pd.to_numeric(working["cost"], errors="coerce").fillna(0.0)
    working["_rate"] = pd.to_numeric(working["rate"], errors="coerce").fillna(0.0)
    working["_profit"] = pd.to_numeric(working["profit"], errors="coerce").fillna(0.0)
    working["_profit_pct"] = working.apply(_effective_profit_pct, axis=1)

    top = (
        working.sort_values("_profit", ascending=False, kind="mergesort")
        .head(limit)
        .reset_index(drop=True)
    )
    if top.empty:
        return pd.DataFrame()

    display_rows: list[dict[str, str]] = []
    for _, row in top.iterrows():
        display_rows.append(
            {
                "Business Line": _bl_chart_label(row.get("business_line")),
                "Email Subject": str(row.get("email_subject") or "").strip(),
                "BDM": str(row.get("bdm") or "").strip(),
                "Customer": str(row.get("customer") or "").strip(),
                "Cost": format_number(float(row["_cost"]), decimals=0),
                "Rate": format_number(float(row["_rate"]), decimals=0),
                "Profit": format_number(float(row["_profit"]), decimals=0),
                "% Profit": f"{float(row['_profit_pct']):.0f}%",
                "Status": str(row.get("status") or "").strip(),
            }
        )

    total_cost = float(top["_cost"].sum())
    total_rate = float(top["_rate"].sum())
    total_profit = float(top["_profit"].sum())
    total_pct = (total_profit / total_rate * 100.0) if total_rate else 0.0
    display_rows.append(
        {
            "Business Line": "TOTAL",
            "Email Subject": "",
            "BDM": "",
            "Customer": "",
            "Cost": format_number(total_cost, decimals=0),
            "Rate": format_number(total_rate, decimals=0),
            "Profit": format_number(total_profit, decimals=0),
            "% Profit": f"{total_pct:.0f}%",
            "Status": "",
        }
    )
    return pd.DataFrame(display_rows)
