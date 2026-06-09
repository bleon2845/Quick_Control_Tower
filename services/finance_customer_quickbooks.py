"""Catálogo de clientes QuickBooks (Name Customer → BDM)."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.finance_customer_name_normalize import (
    build_customer_name_canonical_map,
    normalize_commercial_bdm_name,
)

CUSTOMER_COLUMNS: tuple[str, ...] = ("NAME CUSTOMER", "BDM")

_TEMPLATE_ROWS: tuple[tuple[str, str], ...] = (
    ("Example Customer LLC", "John Smith"),
    ("Another Client Inc", "Jane Doe"),
)


def build_customer_template_csv() -> bytes:
    rows = [dict(zip(CUSTOMER_COLUMNS, sample, strict=True)) for sample in _TEMPLATE_ROWS]
    frame = pd.DataFrame(rows, columns=list(CUSTOMER_COLUMNS))
    return frame.to_csv(index=False).encode("utf-8-sig")


def ensure_customer_quickbooks_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    path = Path(__file__).resolve().parents[1] / "scripts" / "028_customer_quickbooks.sql"
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def _normalize_header(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().upper())


def _read_customer_grid(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(file_bytes))

    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
        except Exception:
            continue
    return pd.read_csv(io.BytesIO(file_bytes), encoding="utf-8", errors="replace")


def parse_customer_file(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    raw = _read_customer_grid(file_bytes, filename=filename)
    if raw.empty:
        raise ValueError("The customer file is empty.")

    rename_map: dict[str, str] = {}
    for col in raw.columns:
        key = _normalize_header(col)
        if key in CUSTOMER_COLUMNS:
            rename_map[col] = key
    missing = [c for c in CUSTOMER_COLUMNS if c not in rename_map.values()]
    if missing:
        found = ", ".join(str(c) for c in raw.columns)
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}. Columns found: {found}"
        )

    return raw.rename(columns={k: v for k, v in rename_map.items()}).loc[
        :, list(CUSTOMER_COLUMNS)
    ].copy()


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    return not str(value).strip()


def validate_customer_df(df: pd.DataFrame) -> tuple[bool, list[str]]:
    errors: list[str] = []
    seen: dict[str, int] = {}

    for idx, row in df.iterrows():
        row_label = int(idx) + 2
        name = str(row.get("NAME CUSTOMER") or "").strip()
        bdm = str(row.get("BDM") or "").strip()

        if _is_missing(row.get("NAME CUSTOMER")):
            errors.append(f"Row {row_label}: NAME CUSTOMER is required.")
        if _is_missing(row.get("BDM")):
            errors.append(f"Row {row_label}: BDM is required.")

        if name:
            key = name.casefold()
            if key in seen:
                errors.append(
                    f"Duplicate NAME CUSTOMER {name!r} on rows {seen[key]} and {row_label}."
                )
            else:
                seen[key] = row_label

    return (len(errors) == 0, errors)


def normalize_customer_df(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, str]] = []
    for _, row in df.iterrows():
        name = str(row["NAME CUSTOMER"]).strip()
        bdm = str(row["BDM"]).strip()
        if name and bdm:
            rows.append({"name_customer": name, "bdm": bdm})
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    bdm_map = build_customer_name_canonical_map(frame["bdm"].astype(str).tolist())
    frame["bdm"] = frame["bdm"].map(
        lambda value: normalize_commercial_bdm_name(value, canonical_map=bdm_map)
    )
    return frame


def upsert_customer_rows(df: pd.DataFrame, *, eng: Engine | None = None) -> int:
    ensure_customer_quickbooks_schema(eng)
    normalized = normalize_customer_df(df)
    if normalized.empty:
        return 0

    db = eng or engine
    sql = text(
        """
        INSERT INTO customer_quickbooks (name_customer, bdm, updated_at)
        VALUES (:name_customer, :bdm, now())
        ON CONFLICT (name_customer)
        DO UPDATE SET
            bdm = EXCLUDED.bdm,
            updated_at = now()
        """
    )
    records = normalized.to_dict(orient="records")
    with db.begin() as conn:
        for record in records:
            conn.execute(sql, record)
    return len(records)


def load_customer_bdm_lookup(*, eng: Engine | None = None) -> dict[str, str]:
    ensure_customer_quickbooks_schema(eng)
    db = eng or engine
    sql = text("SELECT name_customer, bdm FROM customer_quickbooks")
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return {}

    bdms = [str(row["bdm"] or "").strip() for row in rows if str(row["bdm"] or "").strip()]
    bdm_map = build_customer_name_canonical_map(bdms)
    lookup: dict[str, str] = {}
    for row in rows:
        name = str(row["name_customer"] or "").strip()
        if name:
            lookup[name.casefold()] = normalize_commercial_bdm_name(
                str(row["bdm"] or "").strip(),
                canonical_map=bdm_map,
            )
    return lookup
