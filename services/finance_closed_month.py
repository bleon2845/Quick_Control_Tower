"""Cierre de mes de análisis para Budget Compliance (Finances)."""

from __future__ import annotations

import threading
from datetime import date
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_db import ensure_finance_registers_schema

_TABLE = "finance_closed_month"
_SCHEMA_INIT_LOCK = threading.Lock()
_SCHEMA_READY = False


def ensure_finance_closed_month_schema(eng: Engine | None = None) -> None:
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return

    with _SCHEMA_INIT_LOCK:
        if _SCHEMA_READY:
            return

        db = eng or engine
        ensure_finance_registers_schema(db)
        path = Path(__file__).resolve().parents[1] / "scripts" / "076_finance_closed_month.sql"
        body = path.read_text(encoding="utf-8")
        statements = [
            s.strip()
            for s in body.split(";")
            if s.strip() and not s.strip().startswith("--")
        ]
        with db.begin() as conn:
            for stmt in statements:
                conn.execute(text(stmt))
        _SCHEMA_READY = True


def _validate_period(year: int, month: int) -> tuple[int, int]:
    year_val = int(year)
    month_val = int(month)
    if year_val < 2000 or year_val > 2100:
        raise ValueError("year must be between 2000 and 2100")
    if month_val < 1 or month_val > 12:
        raise ValueError("month must be between 1 and 12")
    return year_val, month_val


def is_finance_month_closed(year: int, month: int, *, eng: Engine | None = None) -> bool:
    year_val, month_val = _validate_period(year, month)
    db = eng or engine
    try:
        ensure_finance_closed_month_schema(db)
    except Exception:
        return False
    sql = text(
        f"""
        SELECT 1
        FROM {_TABLE}
        WHERE year = :year AND month = :month
        LIMIT 1
        """
    )
    try:
        with db.connect() as conn:
            return conn.execute(sql, {"year": year_val, "month": month_val}).first() is not None
    except Exception:
        return False


def close_finance_month(
    year: int,
    month: int,
    *,
    closed_by: str | None = None,
    eng: Engine | None = None,
) -> dict[str, int | str | None]:
    year_val, month_val = _validate_period(year, month)
    db = eng or engine
    ensure_finance_closed_month_schema(db)
    actor = (closed_by or "").strip() or None
    sql = text(
        f"""
        INSERT INTO {_TABLE} (year, month, closed_by)
        VALUES (:year, :month, :closed_by)
        ON CONFLICT (year, month) DO UPDATE
        SET closed_at = now(),
            closed_by = EXCLUDED.closed_by
        """
    )
    with db.begin() as conn:
        conn.execute(
            sql,
            {"year": year_val, "month": month_val, "closed_by": actor},
        )
    return {"year": year_val, "month": month_val, "closedBy": actor}


def list_closed_finance_months(*, eng: Engine | None = None) -> list[dict[str, int]]:
    db = eng or engine
    try:
        ensure_finance_closed_month_schema(db)
    except Exception:
        return []
    sql = text(
        f"""
        SELECT year, month
        FROM {_TABLE}
        ORDER BY year DESC, month DESC
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return []
    return [{"year": int(row["year"]), "month": int(row["month"])} for row in rows]


def next_calendar_month(year: int, month: int) -> tuple[int, int]:
    year_val, month_val = _validate_period(year, month)
    if month_val == 12:
        return year_val + 1, 1
    return year_val, month_val + 1


def open_finance_month(
    *,
    today: date | None = None,
    eng: Engine | None = None,
) -> tuple[int, int]:
    """Mes abierto de Finances: el siguiente al último Close Month, o el calendario."""
    closed = list_closed_finance_months(eng=eng)
    if closed:
        latest = max(closed, key=lambda row: (int(row["year"]), int(row["month"])))
        return next_calendar_month(int(latest["year"]), int(latest["month"]))
    current = today or date.today()
    return int(current.year), int(current.month)


def closed_months_refresh_stamp(*, eng: Engine | None = None) -> str:
    db = eng or engine
    try:
        ensure_finance_closed_month_schema(db)
    except Exception:
        return ""
    sql = text(f"SELECT COALESCE(MAX(closed_at)::text, '') AS stamp FROM {_TABLE}")
    try:
        with db.connect() as conn:
            stamp = conn.execute(sql).scalar()
    except Exception:
        return ""
    return str(stamp or "")
