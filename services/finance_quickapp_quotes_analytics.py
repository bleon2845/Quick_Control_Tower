"""Agregación ``quickapp_quotes`` → ``quickapp_quotes_analytics`` por BL y quotation_status."""

from __future__ import annotations

import calendar
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_analytics_persist import bulk_execute_records
from services.finance_quickapp_quotes import resolve_quickapp_quote_bl

_DELETE_PERIOD_SQL = text(
    """
    DELETE FROM quickapp_quotes_analytics
    WHERE year = :year
      AND month = :month
    """
)

_SELECT_SOURCE_SQL = text(
    """
    SELECT
        service_line,
        service_type,
        year,
        month,
        row_payload
    FROM staging.quickapp_quote
    WHERE year = :year
      AND month = :month
    ORDER BY id
    """
)

_INSERT_SQL = text(
    """
    INSERT INTO quickapp_quotes_analytics (
        year,
        month,
        bl,
        quotation_status,
        quote_count,
        quotation_total_invoice_value,
        quotation_total_payment_value,
        updated_at
    )
    VALUES (
        :year,
        :month,
        :bl,
        :quotation_status,
        :quote_count,
        :quotation_total_invoice_value,
        :quotation_total_payment_value,
        now()
    )
    """
)


def ensure_quickapp_quotes_analytics_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    with db.connect() as conn:
        legacy = conn.execute(
            text(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'quickapp_quotes_analytics'
                  AND column_name = 'quickapp_quote_id'
                LIMIT 1
                """
            )
        ).scalar()
    if legacy:
        with db.begin() as conn:
            conn.execute(text("DROP TABLE quickapp_quotes_analytics"))

    path = (
        Path(__file__).resolve().parents[1] / "scripts" / "049_quickapp_quotes_analytics.sql"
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


def _payload_value(payload: dict[str, Any], key: str) -> Any:
    if key in payload:
        return payload[key]
    key_lower = key.lower()
    for field, value in payload.items():
        if str(field).lower() == key_lower:
            return value
    return None


def _payload_text(payload: dict[str, Any], key: str) -> str | None:
    value = _payload_value(payload, key)
    if value is None:
        return None
    text_val = str(value).strip()
    return text_val or None


def _payload_decimal(payload: dict[str, Any], key: str) -> Decimal:
    value = _payload_value(payload, key)
    if value is None or value == "":
        return Decimal("0")
    try:
        return Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return Decimal("0")


def _parse_row_payload(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _normalized_quote_row(row: dict[str, Any]) -> dict[str, Any] | None:
    service_line = str(row.get("service_line") or "").strip()
    service_type = str(row.get("service_type") or "").strip()
    bl = resolve_quickapp_quote_bl(service_line, service_type)
    if bl is None:
        return None

    payload = _parse_row_payload(row.get("row_payload"))
    id_quote = _payload_text(payload, "id_quote")
    if not id_quote:
        return None

    quotation_status = _payload_text(payload, "quotation_status") or "(blank)"
    return {
        "year": int(row["year"]),
        "month": int(row["month"]),
        "bl": bl,
        "quotation_status": quotation_status,
        "id_quote": id_quote,
        "quotation_total_invoice_value": _payload_decimal(
            payload, "quotation_total_invoice_value"
        ),
        "quotation_total_payment_value": _payload_decimal(
            payload, "quotation_total_payment_value"
        ),
    }


def aggregate_quickapp_quotes_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Agrupa por year, month, bl y quotation_status.

    - ``quote_count``: cantidad de ``id_quote`` distintos (sin repetir).
    - Totales: suma de valores por ``id_quote`` único dentro del grupo.
    """
    deduped: dict[tuple[int, int, str, str, str], dict[str, Any]] = {}
    for row in rows:
        normalized = _normalized_quote_row(row)
        if normalized is None:
            continue
        key = (
            normalized["year"],
            normalized["month"],
            normalized["bl"],
            normalized["quotation_status"],
            normalized["id_quote"],
        )
        if key not in deduped:
            deduped[key] = normalized

    buckets: dict[tuple[int, int, str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "quote_count": 0,
            "quotation_total_invoice_value": Decimal("0"),
            "quotation_total_payment_value": Decimal("0"),
        }
    )
    for item in deduped.values():
        bucket_key = (
            item["year"],
            item["month"],
            item["bl"],
            item["quotation_status"],
        )
        bucket = buckets[bucket_key]
        bucket["quote_count"] += 1
        bucket["quotation_total_invoice_value"] += item["quotation_total_invoice_value"]
        bucket["quotation_total_payment_value"] += item["quotation_total_payment_value"]

    records: list[dict[str, Any]] = []
    for (year, month, bl, quotation_status), metrics in sorted(buckets.items()):
        records.append(
            {
                "year": year,
                "month": month,
                "bl": bl,
                "quotation_status": quotation_status,
                "quote_count": metrics["quote_count"],
                "quotation_total_invoice_value": metrics["quotation_total_invoice_value"],
                "quotation_total_payment_value": metrics["quotation_total_payment_value"],
            }
        )
    return records


def refresh_quickapp_quotes_analytics_for_period(
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
    batch_size: int = 500,
) -> int:
    """Reconstruye agregados de ``quickapp_quotes_analytics`` para un mes."""
    db = eng or engine
    ensure_quickapp_quotes_analytics_schema(db)

    with db.connect() as conn:
        source_rows = conn.execute(
            _SELECT_SOURCE_SQL,
            {"year": int(year), "month": int(month)},
        ).mappings().all()

    records = aggregate_quickapp_quotes_rows([dict(row) for row in source_rows])

    with db.begin() as conn:
        conn.execute(_DELETE_PERIOD_SQL, {"year": int(year), "month": int(month)})
        if records:
            bulk_execute_records(conn, _INSERT_SQL, records, batch_size=batch_size)
    return len(records)


def refresh_all_quickapp_quotes_analytics(
    *,
    eng: Engine | None = None,
    batch_size: int = 500,
) -> int:
    """Reconstruye analytics para todos los períodos presentes en ``quickapp_quotes``."""
    db = eng or engine
    with db.connect() as conn:
        periods = conn.execute(
            text(
                """
                SELECT DISTINCT year, month
                FROM staging.quickapp_quote
                ORDER BY year, month
                """
            )
        ).mappings().all()

    total = 0
    for period in periods:
        total += refresh_quickapp_quotes_analytics_for_period(
            year=int(period["year"]),
            month=int(period["month"]),
            eng=db,
            batch_size=batch_size,
        )
    return total


_LOAD_ANALYTICS_SQL = text(
    """
    SELECT
        year,
        month,
        bl,
        quotation_status,
        quote_count,
        quotation_total_invoice_value,
        quotation_total_payment_value,
        updated_at
    FROM quickapp_quotes_analytics
    ORDER BY year DESC, month DESC, bl, quotation_status
    """
)

_QUOTES_BL_ORDER: tuple[str, ...] = ("DRAYAGE", "DISTRIBUTION", "LOCAL")

_QUOTE_STATUS_COLORS: dict[str, str] = {
    "WON": "#4ade80",
    "PENDING": "#FDD402",
    "LOST": "#ff5c5c",
}


def load_quickapp_quotes_analytics_dataframe(*, eng: Engine | None = None) -> pd.DataFrame:
    """Carga agregados de ``quickapp_quotes_analytics``."""
    import pandas as pd

    db = eng or engine
    ensure_quickapp_quotes_analytics_schema(db)
    with db.connect() as conn:
        rows = conn.execute(_LOAD_ANALYTICS_SQL).mappings().all()
    if not rows:
        return pd.DataFrame(
            columns=[
                "year",
                "month",
                "bl",
                "quotation_status",
                "quote_count",
                "quotation_total_invoice_value",
                "quotation_total_payment_value",
                "updated_at",
            ]
        )
    frame = pd.DataFrame([dict(row) for row in rows])
    frame["quote_count"] = pd.to_numeric(frame["quote_count"], errors="coerce").fillna(0)
    frame["quotation_total_invoice_value"] = pd.to_numeric(
        frame["quotation_total_invoice_value"],
        errors="coerce",
    ).fillna(0)
    frame["quotation_total_payment_value"] = pd.to_numeric(
        frame["quotation_total_payment_value"],
        errors="coerce",
    ).fillna(0)
    return frame


def quotes_analytics_bl_filter_options(df: pd.DataFrame) -> list[str]:
    import pandas as pd

    if df is None or df.empty:
        return ["All"]
    values = sorted(
        {str(v).strip() for v in df["bl"].dropna().unique() if str(v).strip()},
        key=lambda item: (
            _QUOTES_BL_ORDER.index(item) if item in _QUOTES_BL_ORDER else len(_QUOTES_BL_ORDER),
            item,
        ),
    )
    return ["All", *values]


def quotes_analytics_status_filter_options(df: pd.DataFrame) -> list[str]:
    if df is None or df.empty:
        return ["All"]
    values = sorted(
        {str(v).strip() for v in df["quotation_status"].dropna().unique() if str(v).strip()}
    )
    return ["All", *values]


def quotes_analytics_year_filter_options(df: pd.DataFrame) -> list[str]:
    if df is None or df.empty:
        return []
    years = sorted({int(v) for v in df["year"].dropna().unique()}, reverse=True)
    return ["All", *[str(y) for y in years]]


def quotes_analytics_month_filter_options() -> list[str]:
    return ["All", *[calendar.month_name[m] for m in range(1, 13)]]


def filter_quickapp_quotes_analytics(
    df: pd.DataFrame,
    *,
    business_line: str = "All",
    year: int | None = None,
    month: int | None = None,
    status: str = "All",
) -> pd.DataFrame:
    import pandas as pd

    if df is None or df.empty:
        return pd.DataFrame(columns=df.columns if df is not None else None)

    out = df.copy()
    if business_line != "All":
        out = out[out["bl"].astype(str).str.strip() == business_line]
    if year is not None:
        out = out[out["year"].astype(int) == int(year)]
    if month is not None:
        out = out[out["month"].astype(int) == int(month)]
    if status != "All":
        out = out[out["quotation_status"].astype(str).str.strip() == status]
    return out.reset_index(drop=True)


def build_quotes_bl_status_card_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Agrupa por BL y status: cantidad de quotes y total invoice."""
    import pandas as pd

    if df is None or df.empty:
        return pd.DataFrame(
            columns=["bl", "quotation_status", "quote_count", "quotation_total_invoice_value"]
        )

    grouped = (
        df.groupby(["bl", "quotation_status"], as_index=False)[
            ["quote_count", "quotation_total_invoice_value"]
        ]
        .sum()
        .reset_index(drop=True)
    )
    grouped["bl"] = grouped["bl"].astype(str)
    grouped["quotation_status"] = grouped["quotation_status"].astype(str)
    grouped["quote_count"] = grouped["quote_count"].astype(int)
    bl_rank = {name: idx for idx, name in enumerate(_QUOTES_BL_ORDER)}
    grouped["_bl_rank"] = grouped["bl"].map(lambda value: bl_rank.get(value, len(bl_rank)))
    grouped = grouped.sort_values(
        ["_bl_rank", "bl", "quotation_status"],
        kind="stable",
    ).drop(columns="_bl_rank")
    return grouped.reset_index(drop=True)


def quotes_analytics_total_invoice_value(df: pd.DataFrame) -> float:
    import pandas as pd

    if df is None or df.empty:
        return 0.0
    return float(df["quotation_total_invoice_value"].sum())


def quotes_analytics_total_quote_count(df: pd.DataFrame) -> int:
    import pandas as pd

    if df is None or df.empty:
        return 0
    return int(df["quote_count"].sum())


def quotes_status_accent_color(status: str) -> str:
    normalized = str(status or "").strip().upper()
    return _QUOTE_STATUS_COLORS.get(normalized, "#FFFFFF")

