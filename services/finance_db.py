"""Persistencia PostgreSQL: registros consolidados QuickBooks y filas Primus."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

COL_BOL = "BOL#"
COL_NUM = "Num"


def ensure_finance_registers_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / "026_quickbooks_primus.sql"
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def _normalize_key(value: Any) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, float) and value == int(value):
        text_val = str(int(value))
    else:
        text_val = str(value).strip()
    return text_val or None


def find_bol_column(df: pd.DataFrame) -> str:
    for col in df.columns:
        key = str(col).strip().upper().replace(" ", "")
        if key in ("BOL#", "BOL"):
            return str(col)
    found = ", ".join(str(c) for c in df.columns)
    raise ValueError(f"Falta la columna BOL#. Columnas detectadas: {found}")


def _existing_quickbooks_nums(eng: Engine) -> set[str]:
    with eng.connect() as conn:
        rows = conn.execute(text("SELECT num FROM quickbooks")).scalars().all()
    return {str(r).strip() for r in rows if r is not None}


def _existing_primus_bols(eng: Engine) -> set[str]:
    with eng.connect() as conn:
        rows = conn.execute(text("SELECT bol_number FROM primus")).scalars().all()
    return {str(r).strip() for r in rows if r is not None}


def _coerce_date(value: Any) -> date | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date()


def _coerce_amount(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _quickbooks_record(row: pd.Series) -> dict[str, Any] | None:
    num = _normalize_key(row.get(COL_NUM))
    if not num:
        return None
    entity = _normalize_key(row.get("Entity"))
    if not entity:
        return None
    return {
        "num": num,
        "date": _coerce_date(row.get("Date")),
        "transaction_type": _normalize_key(row.get("Transaction Type")),
        "name": _normalize_key(row.get("Name")),
        "memo_description": _normalize_key(row.get("Memo/Description")),
        "account": _normalize_key(row.get("Account")),
        "split": _normalize_key(row.get("Split")),
        "amount": _coerce_amount(row.get("Amount")),
        "balance": _coerce_amount(row.get("Balance")),
        "entity": entity,
        "business_line": _normalize_key(row.get("Business Line")),
    }


def _row_to_json_dict(row: pd.Series) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for col, value in row.items():
        col_name = str(col)
        if value is None or (isinstance(value, float) and pd.isna(value)):
            payload[col_name] = None
        elif isinstance(value, (pd.Timestamp, datetime)):
            payload[col_name] = value.isoformat()
        elif isinstance(value, date):
            payload[col_name] = value.isoformat()
        elif hasattr(value, "item"):
            payload[col_name] = value.item()
        else:
            payload[col_name] = value
    return payload


def insert_new_quickbooks(
    consolidated: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> int:
    """
    Inserta filas del registro consolidado (post Business Line) cuyo ``Num``
    aún no existe en ``quickbooks``.
    """
    if consolidated is None or consolidated.empty:
        return 0

    db = eng or engine
    ensure_finance_registers_schema(db)
    existing = _existing_quickbooks_nums(db)

    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _, row in consolidated.iterrows():
        record = _quickbooks_record(row)
        if record is None:
            continue
        num = record["num"]
        if num in existing or num in seen:
            continue
        seen.add(num)
        records.append(record)

    if not records:
        return 0

    sql = text(
        """
        INSERT INTO quickbooks (
            num, date, transaction_type, name, memo_description,
            account, split, amount, balance, entity, business_line, updated_at
        )
        VALUES (
            :num, :date, :transaction_type, :name, :memo_description,
            :account, :split, :amount, :balance, :entity, :business_line, now()
        )
        ON CONFLICT (num) DO NOTHING
        """
    )
    with db.begin() as conn:
        for record in records:
            conn.execute(sql, record)
    return len(records)


def insert_new_primus(
    primus_df: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> int:
    """Inserta filas cuyo ``BOL#`` aún no existe en ``primus`` (fila completa en JSONB)."""
    if primus_df is None or primus_df.empty:
        return 0

    bol_col = find_bol_column(primus_df)
    db = eng or engine
    ensure_finance_registers_schema(db)
    existing = _existing_primus_bols(db)

    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _, row in primus_df.iterrows():
        bol = _normalize_key(row.get(bol_col))
        if not bol or bol in existing or bol in seen:
            continue
        seen.add(bol)
        records.append(
            {
                "bol_number": bol,
                "row_data": json.dumps(_row_to_json_dict(row), default=str),
            }
        )

    if not records:
        return 0

    sql = text(
        """
        INSERT INTO primus (bol_number, row_data)
        VALUES (:bol_number, CAST(:row_data AS jsonb))
        ON CONFLICT (bol_number) DO NOTHING
        """
    )
    with db.begin() as conn:
        for record in records:
            conn.execute(sql, record)
    return len(records)
