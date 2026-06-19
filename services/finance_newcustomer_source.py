"""Fuente autoritativa de clientes nuevos: QuickBooks o carga manual."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_db import ensure_finance_registers_schema

_TABLE = "quickbooks_newcustomer_source"
_SOURCE_MANUAL = "manual"
_SOURCE_QUICKBOOKS = "quickbooks"


def ensure_newcustomer_source_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "044_quickbooks_newcustomer_source.sql"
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


def get_newcustomer_source(*, eng: Engine | None = None) -> str:
    db = eng or engine
    ensure_newcustomer_source_schema(db)
    with db.connect() as conn:
        row = conn.execute(
            text(f"SELECT source FROM {_TABLE} WHERE id = 1")
        ).scalar()
    if row is None:
        return _SOURCE_QUICKBOOKS
    source = str(row).strip().lower()
    if source == _SOURCE_MANUAL:
        return _SOURCE_MANUAL
    return _SOURCE_QUICKBOOKS


def is_newcustomer_manual_source(*, eng: Engine | None = None) -> bool:
    return get_newcustomer_source(eng=eng) == _SOURCE_MANUAL


def set_newcustomer_source_manual(*, eng: Engine | None = None) -> None:
    _set_newcustomer_source(_SOURCE_MANUAL, eng=eng)


def set_newcustomer_source_quickbooks(*, eng: Engine | None = None) -> None:
    _set_newcustomer_source(_SOURCE_QUICKBOOKS, eng=eng)


def _set_newcustomer_source(source: str, *, eng: Engine | None = None) -> None:
    db = eng or engine
    ensure_newcustomer_source_schema(db)
    with db.begin() as conn:
        conn.execute(
            text(
                f"""
                INSERT INTO {_TABLE} (id, source, updated_at)
                VALUES (1, :source, now())
                ON CONFLICT (id)
                DO UPDATE SET
                    source = EXCLUDED.source,
                    updated_at = now()
                """
            ),
            {"source": source},
        )
