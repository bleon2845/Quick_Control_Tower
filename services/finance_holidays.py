"""Festivos US para cálculo de días hábiles en Finances (tabla ``finance_holidays``)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.columns import _to_holiday_dates
from services.constants.outbound_constants import US_HOLIDAYS
from services.database import engine

_SCHEMA_READY = False

_INSERT_HOLIDAY_SQL = text(
    """
    INSERT INTO finance_holidays (holiday_date, description)
    VALUES (:holiday_date, :description)
    ON CONFLICT (holiday_date) DO NOTHING
    """
)


def ensure_finance_holidays_schema(eng: Engine | None = None) -> None:
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / "035_finance_holidays.sql"
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
        _remove_columbus_day_2026(conn)
    _SCHEMA_READY = True


def _remove_columbus_day_2026(conn) -> None:
    conn.execute(text("DELETE FROM finance_holidays WHERE holiday_date = DATE '2026-10-12'"))


def _parse_holiday_string(value: str) -> date | None:
    parsed = pd.to_datetime(value, format="%m/%d/%Y", errors="coerce")
    if pd.isna(parsed):
        parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def seed_finance_holidays_from_constants(
    *,
    eng: Engine | None = None,
    force: bool = False,
) -> int:
    """Carga ``US_HOLIDAYS`` en BD si la tabla está vacía (o ``force=True``)."""
    db = eng or engine
    ensure_finance_holidays_schema(db)
    with db.connect() as conn:
        count = int(conn.execute(text("SELECT COUNT(*) FROM finance_holidays")).scalar() or 0)
    if count > 0 and not force:
        return 0

    records: list[dict[str, object]] = []
    seen: set[date] = set()
    for raw in US_HOLIDAYS:
        holiday_date = _parse_holiday_string(str(raw))
        if holiday_date is None or holiday_date in seen:
            continue
        seen.add(holiday_date)
        records.append(
            {
                "holiday_date": holiday_date,
                "description": "US Holiday",
            }
        )
    if not records:
        return 0

    with db.begin() as conn:
        if force:
            conn.execute(text("TRUNCATE TABLE finance_holidays"))
        for record in records:
            conn.execute(_INSERT_HOLIDAY_SQL, record)
    return len(records)


def load_holiday_date_set(*, eng: Engine | None = None) -> set[pd.Timestamp]:
    """Festivos desde ``finance_holidays``; si vacío, siembra y reintenta."""
    db = eng or engine
    ensure_finance_holidays_schema(db)
    seed_finance_holidays_from_constants(eng=db)

    sql = text("SELECT holiday_date FROM finance_holidays ORDER BY holiday_date")
    with db.connect() as conn:
        rows = conn.execute(sql).scalars().all()

    if not rows:
        return _to_holiday_dates(US_HOLIDAYS)

    return {pd.Timestamp(row).normalize() for row in rows}
