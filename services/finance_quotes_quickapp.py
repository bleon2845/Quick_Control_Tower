"""Persistencia local del snapshot ``quotes_quickapp`` (cotizaciones BI Smart / QuickApp)."""

from __future__ import annotations

import json
import calendar
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_bl_lines import BL_DRAYAGE
from services.finance_quotes_parser import _coerce_money, _coerce_profit_pct, _normalize_status

_TABLE = "quotes_quickapp"
_DDL = "047_quotes_quickapp.sql"

FLORIDA_LOCAL_INLAND_FREIGHT = "FLORIDA LOCAL INLAND FREIGHT"
INTERSTATE_INLAND_FREIGHT = "INTERSTATE INLAND FREIGHT"
INTERSTATE_DRAYAGE_SERVICE_TYPE = "DRAYAGE."


def ensure_quotes_quickapp_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / _DDL
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
        _migrate_quotes_quickapp_period_columns(conn)


def _migrate_quotes_quickapp_period_columns(conn) -> None:
    rows = conn.execute(
        text(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'quotes_quickapp'
            """
        )
    ).fetchall()
    existing = {row[0] for row in rows}
    if "quote_date" not in existing:
        conn.execute(text("ALTER TABLE quotes_quickapp ADD COLUMN quote_date DATE"))
    if "year" not in existing:
        conn.execute(
            text(
                """
                ALTER TABLE quotes_quickapp
                ADD COLUMN year INT CHECK (year >= 2000)
                """
            )
        )
    if "month" not in existing:
        conn.execute(
            text(
                """
                ALTER TABLE quotes_quickapp
                ADD COLUMN month INT CHECK (month >= 1 AND month <= 12)
                """
            )
        )
    conn.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS idx_quotes_quickapp_year_month
                ON quotes_quickapp (year, month)
            """
        )
    )
    conn.execute(
        text(
            """
            CREATE INDEX IF NOT EXISTS idx_quotes_quickapp_quote_date
                ON quotes_quickapp (quote_date)
            """
        )
    )


def quotes_quickapp_has_rows(*, eng: Engine | None = None) -> bool:
    ensure_quotes_quickapp_schema(eng)
    db = eng or engine
    sql = text(f"SELECT EXISTS (SELECT 1 FROM {_TABLE} LIMIT 1) AS found")
    with db.connect() as conn:
        return bool(conn.execute(sql).scalar())


def load_quotes_quickapp_dataframe(
    *,
    year: int | None = None,
    month: int | None = None,
    eng: Engine | None = None,
) -> pd.DataFrame:
    ensure_quotes_quickapp_schema(eng)
    db = eng or engine
    filters = ""
    params: dict[str, int] = {}
    if year is not None:
        filters += " AND year = :year"
        params["year"] = int(year)
    if month is not None:
        filters += " AND month = :month"
        params["month"] = int(month)
    sql = text(
        f"""
        SELECT
            id,
            service_line,
            service_type,
            quote_date,
            year,
            month,
            row_payload,
            synced_at
        FROM {_TABLE}
        WHERE 1 = 1
        {filters}
        ORDER BY quote_date DESC NULLS LAST, id
        """
    )
    with db.connect() as conn:
        return pd.read_sql(sql, conn, params=params or None)


def quotes_quickapp_source_where_sql(*, year: int, month: int) -> str:
    return (
        f"("
        f"s.service_line = '{FLORIDA_LOCAL_INLAND_FREIGHT}' "
        f"OR ("
        f"s.service_line = '{INTERSTATE_INLAND_FREIGHT}' "
        f"AND s.service_type = '{INTERSTATE_DRAYAGE_SERVICE_TYPE}'"
        f")"
        f") "
        f"AND s.quote_date >= make_date({int(year)}, {int(month)}, 1) "
        f"AND s.quote_date < make_date({int(year)}, {int(month)}, 1) + INTERVAL '1 month'"
    )


def _payload_value(payload: dict[str, Any], *keys: str) -> Any:
    if not payload:
        return None
    normalized = {
        str(key).strip().lower().replace(" ", "_"): value
        for key, value in payload.items()
    }
    for key in keys:
        lookup = key.strip().lower().replace(" ", "_")
        if lookup in normalized:
            return normalized[lookup]
    return None


def _payload_text(payload: dict[str, Any], *keys: str) -> str:
    value = _payload_value(payload, *keys)
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    return str(value).strip()


def quotes_quickapp_as_consolidated_df(quickapp_df: pd.DataFrame) -> pd.DataFrame:
    """Mapea ``quotes_quickapp`` al formato de ``quotes_consolidated`` para la UI."""
    columns = (
        "business_line",
        "year",
        "month",
        "month_label",
        "quote_date",
        "email_subject",
        "customer",
        "bdm",
        "origin",
        "destination",
        "type_of_vehicle",
        "quote_or_id",
        "rate",
        "cost",
        "profit",
        "profit_pct",
        "status",
        "reason",
        "comments",
    )
    if quickapp_df.empty:
        return pd.DataFrame(columns=list(columns))

    records: list[dict[str, object]] = []
    for _, row in quickapp_df.iterrows():
        payload = row.get("row_payload")
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError:
                payload = {}
        elif not isinstance(payload, dict):
            payload = {}

        quote_date = row.get("quote_date")
        if quote_date is None or (isinstance(quote_date, float) and pd.isna(quote_date)):
            quote_date = _payload_value(payload, "quote_date", "date")
        quote_date_value = None
        if quote_date is not None and not (isinstance(quote_date, float) and pd.isna(quote_date)):
            quote_date_value = pd.Timestamp(quote_date).date()

        year_val = int(row.get("year") or 0)
        month_val = int(row.get("month") or 0)
        month_label = ""
        if 1 <= month_val <= 12:
            month_label = calendar.month_name[month_val]

        records.append(
            {
                "business_line": BL_DRAYAGE,
                "year": year_val,
                "month": month_val,
                "month_label": month_label,
                "quote_date": quote_date_value,
                "email_subject": _payload_text(payload, "email_subject", "subject"),
                "customer": _payload_text(payload, "customer", "name_customer"),
                "bdm": _payload_text(payload, "bdm"),
                "origin": _payload_text(payload, "origin"),
                "destination": _payload_text(payload, "destination"),
                "type_of_vehicle": None,
                "quote_or_id": _payload_text(payload, "quote_or_id", "quote", "id") or None,
                "rate": _coerce_money(_payload_value(payload, "rate")),
                "cost": _coerce_money(_payload_value(payload, "cost")),
                "profit": _coerce_money(_payload_value(payload, "profit")),
                "profit_pct": _coerce_profit_pct(
                    _payload_value(payload, "profit_pct", "% profit", "percent_profit")
                ),
                "status": _normalize_status(_payload_value(payload, "status")),
                "reason": _payload_text(payload, "reason"),
                "comments": _payload_text(payload, "comments"),
            }
        )
    return pd.DataFrame(records, columns=list(columns))
