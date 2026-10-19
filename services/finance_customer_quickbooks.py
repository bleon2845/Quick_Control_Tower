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
    canonicalize_customer_name,
    customer_name_lookup_key,
    normalize_commercial_bdm_name,
)

CUSTOMER_COLUMNS: tuple[str, ...] = ("NAME CUSTOMER", "BDM", "ASSIGNED BDM")
COL_ASSIGNED_BDM = "ASSIGNED BDM"
_HEADER_ALIASES: dict[str, str] = {
    "BDM ASSIGNED": COL_ASSIGNED_BDM,
    "ASSIGNED_BDM": COL_ASSIGNED_BDM,
}

_TEMPLATE_ROWS: tuple[tuple[str, str, str], ...] = (
    ("Example Customer LLC", "John Smith", "John Smith"),
    ("Another Client Inc", "CORPORATIVO", "Jane Doe"),
)


def build_customer_template_csv() -> bytes:
    rows = [dict(zip(CUSTOMER_COLUMNS, sample, strict=True)) for sample in _TEMPLATE_ROWS]
    frame = pd.DataFrame(rows, columns=list(CUSTOMER_COLUMNS))
    return frame.to_csv(index=False).encode("utf-8-sig")


def _run_sql_script(path: Path, db: Engine) -> None:
    body = path.read_text(encoding="utf-8")
    statements: list[str] = []
    for chunk in body.split(";"):
        lines = [
            line
            for line in chunk.splitlines()
            if line.strip() and not line.strip().startswith("--")
        ]
        stmt = "\n".join(lines).strip()
        if stmt:
            statements.append(stmt)
    with db.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def ensure_customer_quickbooks_schema(
    eng: Engine | None = None,
    *,
    seed_assigned_bdm: bool = True,
) -> None:
    db = eng or engine
    root = Path(__file__).resolve().parents[1] / "scripts"
    _run_sql_script(root / "028_customer_quickbooks.sql", db)
    _run_sql_script(root / "071_customer_assigned_bdm.sql", db)
    _run_sql_script(root / "072_customer_quickbooks_unique_name_norm.sql", db)
    _run_sql_script(root / "090_customer_quickbooks_profile.sql", db)
    if seed_assigned_bdm and _assigned_bdm_catalog_is_empty(db):
        from services.finance_assigned_bdm_catalog import apply_assigned_bdm_catalog

        apply_assigned_bdm_catalog(eng=db)


def _assigned_bdm_catalog_is_empty(db: Engine) -> bool:
    sql = text(
        """
        SELECT COUNT(*) AS n
        FROM customer_quickbooks
        WHERE btrim(coalesce(assigned_bdm, '')) <> ''
        """
    )
    try:
        with db.connect() as conn:
            return int(conn.execute(sql).scalar() or 0) == 0
    except Exception:
        return False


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
        key = _HEADER_ALIASES.get(key, key)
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


def validate_customer_df(
    df: pd.DataFrame,
    *,
    existing_lookup: dict[str, str] | None = None,
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    seen: dict[str, int] = {}
    catalog = existing_lookup or {}

    for idx, row in df.iterrows():
        row_label = int(idx) + 2
        name = str(row.get("NAME CUSTOMER") or "").strip()

        if _is_missing(row.get("NAME CUSTOMER")):
            errors.append(f"Row {row_label}: NAME CUSTOMER is required.")
        if _is_missing(row.get("BDM")):
            errors.append(f"Row {row_label}: BDM is required.")
        if _is_missing(row.get(COL_ASSIGNED_BDM)):
            errors.append(f"Row {row_label}: ASSIGNED BDM is required.")

        if name:
            key = customer_name_lookup_key(canonicalize_customer_name(name))
            if key in seen:
                errors.append(
                    f"Duplicate NAME CUSTOMER {name!r} on rows {seen[key]} and {row_label}."
                )
            else:
                seen[key] = row_label
            if key in catalog:
                errors.append(_already_exists_message(name, catalog[key], row_label))

    return (len(errors) == 0, errors)


def _already_exists_message(name: str, catalog_name: str, row_label: int) -> str:
    if name.strip() != catalog_name.strip():
        return (
            f"Row {row_label}: Customer {name!r} already exists as {catalog_name!r}."
        )
    return f"Row {row_label}: Customer {name!r} already exists."


def catalog_conflicts_for_names(
    names: list[str],
    existing_lookup: dict[str, str],
) -> list[str]:
    """Nombres del archivo que ya están en el catálogo (clave normalizada)."""
    conflicts: list[str] = []
    seen: set[str] = set()
    for name in names:
        key = customer_name_lookup_key(canonicalize_customer_name(name))
        if not key or key not in existing_lookup or key in seen:
            continue
        seen.add(key)
        conflicts.append(existing_lookup[key] or name)
    return conflicts


def normalize_customer_df(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, str]] = []
    for _, row in df.iterrows():
        name = str(row["NAME CUSTOMER"]).strip()
        bdm = str(row["BDM"]).strip()
        assigned = str(row.get(COL_ASSIGNED_BDM) or "").strip()
        if name and bdm and assigned:
            rows.append(
                {
                    "name_customer": canonicalize_customer_name(name),
                    "bdm": bdm,
                    "assigned_bdm": assigned,
                }
            )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    commercial_names = (
        frame["bdm"].astype(str).tolist() + frame["assigned_bdm"].astype(str).tolist()
    )
    bdm_map = build_customer_name_canonical_map(commercial_names)
    frame["bdm"] = frame["bdm"].map(
        lambda value: normalize_commercial_bdm_name(value, canonical_map=bdm_map)
    )
    frame["assigned_bdm"] = frame["assigned_bdm"].map(
        lambda value: normalize_commercial_bdm_name(value, canonical_map=bdm_map)
    )
    return frame


def upsert_customer_rows(df: pd.DataFrame, *, eng: Engine | None = None) -> int:
    ensure_customer_quickbooks_schema(eng)
    normalized = normalize_customer_df(df)
    if normalized.empty:
        return 0

    db = eng or engine
    existing_names = load_customer_name_spelling_lookup(eng=db)
    conflicts = catalog_conflicts_for_names(
        normalized["name_customer"].astype(str).tolist(),
        existing_names,
    )
    if conflicts:
        listed = ", ".join(repr(name) for name in conflicts)
        raise ValueError(
            "Customer already exists and cannot be assigned again: "
            f"{listed}."
        )

    sql = text(
        """
        INSERT INTO customer_quickbooks (name_customer, bdm, assigned_bdm, updated_at)
        VALUES (:name_customer, :bdm, :assigned_bdm, now())
        """
    )
    records = normalized.to_dict(orient="records")
    with db.begin() as conn:
        for record in records:
            conn.execute(sql, record)
            existing_names[customer_name_lookup_key(record["name_customer"])] = str(
                record["name_customer"]
            )
    return len(records)


def _load_customer_catalog_rows(*, eng: Engine | None = None) -> list[dict[str, str]]:
    ensure_customer_quickbooks_schema(eng)
    db = eng or engine
    sql = text("SELECT name_customer, bdm, assigned_bdm FROM customer_quickbooks")
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return []
    return [
        {
            "name_customer": str(row["name_customer"] or "").strip(),
            "bdm": str(row["bdm"] or "").strip(),
            "assigned_bdm": str(row["assigned_bdm"] or "").strip(),
        }
        for row in rows
    ]


def load_customer_bdm_lookup(*, eng: Engine | None = None) -> dict[str, str]:
    rows = _load_customer_catalog_rows(eng=eng)
    bdms = [row["bdm"] for row in rows if row["bdm"]]
    bdm_map = build_customer_name_canonical_map(bdms)
    lookup: dict[str, str] = {}
    for row in rows:
        name = row["name_customer"]
        if name:
            lookup[customer_name_lookup_key(name)] = normalize_commercial_bdm_name(
                row["bdm"],
                canonical_map=bdm_map,
            )
    return lookup


def load_customer_assigned_bdm_lookup(*, eng: Engine | None = None) -> dict[str, str]:
    rows = _load_customer_catalog_rows(eng=eng)
    names = [row["assigned_bdm"] for row in rows if row["assigned_bdm"]]
    canonical = build_customer_name_canonical_map(names)
    lookup: dict[str, str] = {}
    for row in rows:
        name = row["name_customer"]
        if name:
            lookup[customer_name_lookup_key(name)] = normalize_commercial_bdm_name(
                row["assigned_bdm"],
                canonical_map=canonical,
            )
    return lookup


def load_customer_name_spelling_lookup(*, eng: Engine | None = None) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for row in _load_customer_catalog_rows(eng=eng):
        name = row["name_customer"]
        if name:
            lookup[customer_name_lookup_key(name)] = name
    return lookup


def lookup_catalog_value(lookup: dict[str, str], name: object) -> str:
    return lookup.get(customer_name_lookup_key(name), "")


def fill_missing_assigned_bdm(
    df: pd.DataFrame,
    *,
    name_column: str = "name_customer",
    assigned_column: str = "assigned_bdm",
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Completa ``assigned_bdm`` vacío desde el catálogo, sin fallar si no hay DB."""
    if df.empty:
        return df
    working = df.copy()
    if assigned_column not in working.columns:
        working[assigned_column] = ""
    if name_column not in working.columns:
        return working
    missing = working[assigned_column].astype(str).str.strip() == ""
    if not missing.any():
        return working
    try:
        lookup = load_customer_assigned_bdm_lookup(eng=eng)
    except Exception:
        return working
    if not lookup:
        return working
    working.loc[missing, assigned_column] = working.loc[missing, name_column].map(
        lambda value: lookup_catalog_value(lookup, value)
    )
    return working


def attach_assigned_bdm_to_records(
    records: list[dict[str, object]],
    *,
    eng: Engine | None = None,
) -> list[dict[str, object]]:
    """Alinea el nombre al catálogo y completa ``assigned_bdm`` si falta."""
    if not records:
        return records
    assigned_lookup = load_customer_assigned_bdm_lookup(eng=eng)
    name_lookup = load_customer_name_spelling_lookup(eng=eng)
    for record in records:
        name = str(record.get("name_customer") or "").strip()
        key = customer_name_lookup_key(name)
        if key in name_lookup:
            record["name_customer"] = name_lookup[key]
        current = str(record.get("assigned_bdm") or "").strip()
        if current:
            record["assigned_bdm"] = current
            continue
        record["assigned_bdm"] = assigned_lookup.get(key, "")
    return records
