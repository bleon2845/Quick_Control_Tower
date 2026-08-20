"""Clientes nuevos por BDM desde ``quickbooks_customer_analytics``."""

from __future__ import annotations

import calendar
import io
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.database import engine
from services.finance_analytics_persist import (
    bulk_upsert_records,
    delete_analytics_months,
    finance_db_operational_hint,
)
from services.finance_customer_quickbooks import attach_assigned_bdm_to_records
from services.finance_db import ensure_finance_registers_schema
from services.finance_quickbooks_commercial_ytd import (
    COL_COMMERCIAL,
    filter_valid_commercial_ytd,
    is_valid_commercial_bdm,
)
from services.finance_customer_name_normalize import normalize_newcustomer_records_df
from services.finance_quickbooks_customer_analytics import load_customer_analytics_long
from utils.formatters import format_number

_TABLE = "quickbooks_newcustomer_by_bdm"
COL_NAME_CUSTOMER = "Name Customer"
NEWCUSTOMER_UPLOAD_COLUMNS: tuple[str, ...] = (
    "NAME CUSTOMER",
    "BDM",
    "YEAR",
    "MONTH",
    "AMOUNT",
)

_NEWCUSTOMER_TEMPLATE_SAMPLE_ROWS: tuple[tuple[str, str, int, int, float], ...] = (
    ("Sample Customer", "Sample BDM", 6, 2026, 1000.0),
)

_MONTH_NAME_TO_NUM: dict[str, int] = {
    name.lower(): num for num, name in enumerate(calendar.month_name) if name
}
_MONTH_NAME_TO_NUM.update(
    {name[:3].lower(): num for num, name in enumerate(calendar.month_abbr) if name}
)


def ensure_quickbooks_newcustomer_by_bdm_schema(eng: Engine | None = None) -> None:
    ensure_finance_registers_schema(eng)
    db = eng or engine
    with db.begin() as conn:
        has_name_customer = conn.execute(
            text(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'quickbooks_newcustomer_by_bdm'
                      AND column_name = 'name_customer'
                )
                """
            )
        ).scalar()
        if not has_name_customer:
            conn.execute(text(f"DROP TABLE IF EXISTS {_TABLE}"))

    path = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "032_quickbooks_newcustomer_by_bdm.sql"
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


def _month_label(year: int, month: int) -> str:
    return f"{calendar.month_abbr[int(month)]} {int(year)}"


def _sort_periods(
    periods: Iterable[tuple[int, int]],
) -> list[tuple[int, int]]:
    return sorted({(int(y), int(m)) for y, m in periods}, key=lambda p: (p[0], p[1]))


def discover_customer_analytics_periods(
    *,
    eng: Engine | None = None,
) -> list[tuple[int, int]]:
    db = eng or engine
    sql = text(
        """
        SELECT DISTINCT year, month
        FROM quickbooks_customer_analytics
        ORDER BY year, month
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).all()
    except Exception:
        return []
    return [(int(year), int(month)) for year, month in rows]


def _customer_pairs_with_revenue(df: pd.DataFrame) -> set[tuple[str, str]]:
    if df.empty:
        return set()
    working = df.copy()
    working["_amount"] = pd.to_numeric(working["amount"], errors="coerce").fillna(0)
    working = working[working["_amount"] > 0]
    pairs: set[tuple[str, str]] = set()
    for _, row in working.iterrows():
        name = str(row.get("name_customer") or "").strip()
        bdm = str(row.get("bdm") or "").strip()
        if name and is_valid_commercial_bdm(bdm):
            pairs.add((name, bdm))
    return pairs


def compute_new_customer_metrics_for_period(
    customer_df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> list[dict[str, object]]:
    """
    Cliente nuevo en (year, month): tiene ingresos en ese mes y ningún ingreso
    en meses anteriores del histórico de ``quickbooks_customer_analytics``.
    """
    if customer_df.empty:
        return []

    customer_df = normalize_newcustomer_records_df(customer_df)
    current = customer_df[
        (customer_df["year"] == int(year)) & (customer_df["month"] == int(month))
    ].copy()
    prior = customer_df[
        (customer_df["year"] < int(year))
        | ((customer_df["year"] == int(year)) & (customer_df["month"] < int(month)))
    ]
    prior_pairs = _customer_pairs_with_revenue(prior)
    current["_amount"] = pd.to_numeric(current["amount"], errors="coerce").fillna(0)
    current = current[current["_amount"] > 0]

    records: list[dict[str, object]] = []
    for _, row in current.iterrows():
        name = str(row.get("name_customer") or "").strip()
        bdm = str(row.get("bdm") or "").strip()
        if not name or not is_valid_commercial_bdm(bdm):
            continue
        if (name, bdm) in prior_pairs:
            continue
        records.append(
            {
                "name_customer": name,
                "bdm": bdm,
                "assigned_bdm": str(row.get("assigned_bdm") or "").strip(),
                "year": int(year),
                "month": int(month),
                "amount": float(row["_amount"]),
            }
        )

    records.sort(key=lambda item: (str(item["bdm"]), str(item["name_customer"])))
    return records


def build_newcustomer_by_bdm_records(
    customer_df: pd.DataFrame,
    *,
    periods: list[tuple[int, int]] | None = None,
) -> list[dict[str, object]]:
    """Calcula clientes nuevos para todos los meses posteriores al primer mes con datos."""
    customer_df = normalize_newcustomer_records_df(customer_df)
    all_periods = _sort_periods(
        periods
        if periods is not None
        else [
            (int(row["year"]), int(row["month"]))
            for _, row in customer_df.drop_duplicates(["year", "month"]).iterrows()
        ]
    )
    if len(all_periods) < 2:
        return []

    records: list[dict[str, object]] = []
    first_period = all_periods[0]
    for year, month in all_periods:
        if (year, month) == first_period:
            continue
        records.extend(
            compute_new_customer_metrics_for_period(
                customer_df,
                year=year,
                month=month,
            )
        )
    return records


_UPSERT_SQL = text(
    """
    INSERT INTO quickbooks_newcustomer_by_bdm (
        name_customer, bdm, assigned_bdm, year, month, amount, updated_at
    )
    VALUES (
        :name_customer, :bdm, :assigned_bdm, :year, :month, :amount, now()
    )
    ON CONFLICT (name_customer, bdm, year, month)
    DO UPDATE SET
        assigned_bdm = EXCLUDED.assigned_bdm,
        amount = EXCLUDED.amount,
        updated_at = now()
    """
)


def save_newcustomer_by_bdm_records(
    records: list[dict[str, object]],
    *,
    eng: Engine | None = None,
) -> int:
    db = eng or engine
    ensure_quickbooks_newcustomer_by_bdm_schema(db)
    try:
        with db.begin() as conn:
            conn.execute(text(f"DELETE FROM {_TABLE}"))
            bulk_upsert_records(
                conn, _UPSERT_SQL, attach_assigned_bdm_to_records(records, eng=eng)
            )
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def refresh_newcustomer_by_bdm_for_periods(
    affected_periods: frozenset[tuple[int, int]] | set[tuple[int, int]],
    *,
    eng: Engine | None = None,
) -> int:
    periods = _sort_periods(affected_periods)
    if not periods:
        return 0

    customer_df = load_customer_analytics_long(eng=eng)
    all_periods = discover_customer_analytics_periods(eng=eng)
    if len(all_periods) < 2:
        return 0

    first_period = all_periods[0]
    target_periods = [p for p in periods if p != first_period]
    if not target_periods:
        return 0

    records: list[dict[str, object]] = []
    for year, month in target_periods:
        records.extend(
            compute_new_customer_metrics_for_period(
                customer_df,
                year=year,
                month=month,
            )
        )

    db = eng or engine
    ensure_quickbooks_newcustomer_by_bdm_schema(db)
    try:
        with db.begin() as conn:
            delete_analytics_months(conn, _TABLE, target_periods)
            bulk_upsert_records(
                conn, _UPSERT_SQL, attach_assigned_bdm_to_records(records, eng=eng)
            )
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def refresh_newcustomer_by_bdm_from_scratch(*, eng: Engine | None = None) -> int:
    customer_df = load_customer_analytics_long(eng=eng)
    records = build_newcustomer_by_bdm_records(customer_df)
    count = save_newcustomer_by_bdm_records(records, eng=eng)
    from services.finance_newcustomer_source import set_newcustomer_source_quickbooks

    set_newcustomer_source_quickbooks(eng=eng)
    return count


def _newcustomer_record_key(record: dict[str, object]) -> tuple[str, str, int, int]:
    return (
        str(record.get("name_customer") or "").strip(),
        str(record.get("bdm") or "").strip(),
        int(record["year"]),
        int(record["month"]),
    )


def missing_newcustomer_records(
    computed: list[dict[str, object]],
    existing_df: pd.DataFrame,
) -> list[dict[str, object]]:
    """Filtra registros calculados que aún no existen en la tabla (alta aditiva)."""
    if not computed:
        return []
    if existing_df is None or existing_df.empty:
        return list(computed)

    existing_keys: set[tuple[str, str, int, int]] = set()
    for _, row in existing_df.iterrows():
        name = str(row.get("name_customer") or "").strip()
        bdm = str(row.get("bdm") or "").strip()
        if not name:
            continue
        existing_keys.add((name, bdm, int(row["year"]), int(row["month"])))

    return [
        record
        for record in computed
        if _newcustomer_record_key(record) not in existing_keys
    ]


def upsert_newcustomer_by_bdm_records(
    records: list[dict[str, object]],
    *,
    eng: Engine | None = None,
) -> int:
    """Inserta/actualiza filas sin borrar el resto de la tabla ni cambiar la fuente."""
    if not records:
        return 0
    db = eng or engine
    ensure_quickbooks_newcustomer_by_bdm_schema(db)
    try:
        with db.begin() as conn:
            bulk_upsert_records(
                conn, _UPSERT_SQL, attach_assigned_bdm_to_records(records, eng=eng)
            )
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error
    return len(records)


def sync_missing_newcustomers_from_analytics(
    *,
    eng: Engine | None = None,
) -> tuple[int, frozenset[tuple[int, int]]]:
    """
    Detecta clientes nuevos desde analytics y solo agrega los que faltan.

    No reemplaza la tabla, no borra filas existentes y no cambia
    ``quickbooks_newcustomer_source``.
    """
    customer_df = load_customer_analytics_long(eng=eng)
    computed = build_newcustomer_by_bdm_records(customer_df)
    existing = load_newcustomer_by_bdm_long(eng=eng)
    to_add = missing_newcustomer_records(computed, existing)
    if not to_add:
        return 0, frozenset()

    added = upsert_newcustomer_by_bdm_records(to_add, eng=eng)
    periods = frozenset((int(r["year"]), int(r["month"])) for r in to_add)
    return added, periods


def load_newcustomer_by_bdm_long(*, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_quickbooks_newcustomer_by_bdm_schema(db)
    sql = text(
        """
        SELECT name_customer, bdm, assigned_bdm, year, month, amount
        FROM quickbooks_newcustomer_by_bdm
        ORDER BY year, month, bdm, name_customer
        """
    )
    try:
        with db.connect() as conn:
            rows = conn.execute(sql).mappings().all()
    except Exception:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "assigned_bdm", "year", "month", "amount"]
        )

    if not rows:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "assigned_bdm", "year", "month", "amount"]
        )

    loaded = pd.DataFrame(
        [
            {
                "name_customer": str(r["name_customer"] or "").strip(),
                "bdm": str(r["bdm"] or "").strip(),
                "assigned_bdm": str(r["assigned_bdm"] or "").strip(),
                "year": int(r["year"]),
                "month": int(r["month"]),
                "amount": float(r["amount"] or 0),
            }
            for r in rows
        ]
    )
    return normalize_newcustomer_records_df(loaded)


def build_newcustomer_detail_for_display(
    year: int,
    through_month: int,
    *,
    eng: Engine | None = None,
) -> pd.DataFrame:
    """Detalle ancho por cliente nuevo: Name Customer, BDM y una columna por mes."""
    long_df = load_newcustomer_by_bdm_long(eng=eng)
    if long_df.empty:
        return pd.DataFrame()

    filtered = long_df[
        (long_df["year"] == int(year)) & (long_df["month"] <= int(through_month))
    ].copy()
    if filtered.empty:
        return pd.DataFrame()
    if "assigned_bdm" not in filtered.columns:
        filtered["assigned_bdm"] = ""

    filtered["Period"] = filtered.apply(
        lambda row: _month_label(int(row["year"]), int(row["month"])),
        axis=1,
    )
    pivot = filtered.pivot_table(
        index=["name_customer", "bdm", "assigned_bdm"],
        columns="Period",
        values="amount",
        aggfunc="sum",
        fill_value=0.0,
    )
    period_cols = sorted(pivot.columns, key=lambda label: _period_sort_key_from_label(label))
    pivot = pivot.reindex(columns=period_cols)
    pivot = pivot.reset_index().rename(
        columns={
            "name_customer": COL_NAME_CUSTOMER,
            "bdm": COL_COMMERCIAL,
            "assigned_bdm": "ASSIGNED BDM",
        }
    )
    pivot["Total"] = pivot[period_cols].sum(axis=1)
    ordered = [COL_NAME_CUSTOMER, COL_COMMERCIAL, "ASSIGNED BDM", *period_cols, "Total"]
    return pivot[ordered].sort_values([COL_COMMERCIAL, COL_NAME_CUSTOMER]).reset_index(
        drop=True
    )


def _period_sort_key_from_label(label: str) -> tuple[int, int]:
    parts = str(label).split()
    if len(parts) != 2:
        return (0, 0)
    month_name, year_text = parts[0], parts[1]
    month_num = _MONTH_NAME_TO_NUM.get(month_name.lower(), 0)
    try:
        year_num = int(year_text)
    except ValueError:
        year_num = 0
    return (year_num, month_num)


def newcustomer_by_bdm_for_display(table: pd.DataFrame) -> pd.DataFrame:
    if table.empty:
        return table
    display = table.copy()
    label_cols = {COL_COMMERCIAL, COL_NAME_CUSTOMER, "ASSIGNED BDM"}
    value_cols = [c for c in display.columns if c not in label_cols]
    for col in value_cols:
        display[col] = display[col].map(
            lambda v: f"$ {format_number(float(v or 0), decimals=0)}"
        )
    return display


def build_newcustomer_by_bdm_template_csv() -> bytes:
    """Plantilla CSV para carga manual en ``quickbooks_newcustomer_by_bdm``."""
    rows = [
        dict(zip(NEWCUSTOMER_UPLOAD_COLUMNS, sample, strict=True))
        for sample in _NEWCUSTOMER_TEMPLATE_SAMPLE_ROWS
    ]
    frame = pd.DataFrame(rows, columns=list(NEWCUSTOMER_UPLOAD_COLUMNS))
    return frame.to_csv(index=False).encode("utf-8-sig")


def _normalize_upload_header(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().upper())


def _read_newcustomer_upload_grid(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(file_bytes))

    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
        except Exception:
            continue
    return pd.read_csv(io.BytesIO(file_bytes), encoding="utf-8", errors="replace")


def parse_newcustomer_by_bdm_file(file_bytes: bytes, *, filename: str) -> pd.DataFrame:
    """Lee CSV/Excel y normaliza columnas de carga manual."""
    raw = _read_newcustomer_upload_grid(file_bytes, filename=filename)
    if raw.empty:
        raise ValueError("The new-customer file is empty.")

    rename_map: dict[str, str] = {}
    for col in raw.columns:
        key = _normalize_upload_header(col)
        if key in NEWCUSTOMER_UPLOAD_COLUMNS:
            rename_map[col] = key
    missing = [c for c in NEWCUSTOMER_UPLOAD_COLUMNS if c not in rename_map.values()]
    if missing:
        found = ", ".join(str(c) for c in raw.columns)
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}. "
            f"Columns detected: {found}"
        )

    return raw.rename(columns={k: v for k, v in rename_map.items()}).loc[
        :, list(NEWCUSTOMER_UPLOAD_COLUMNS)
    ].copy()


def _upload_is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    return not str(value).strip()


def _coerce_upload_month(value: Any) -> int | None:
    if _upload_is_missing(value):
        return None
    if isinstance(value, (int, float)) and not pd.isna(value):
        month = int(value)
        return month if 1 <= month <= 12 else None
    text_val = str(value).strip()
    if text_val.isdigit():
        month = int(text_val)
        return month if 1 <= month <= 12 else None
    return _MONTH_NAME_TO_NUM.get(text_val.lower())


def _coerce_upload_year(value: Any) -> int | None:
    if _upload_is_missing(value):
        return None
    if isinstance(value, (int, float)) and not pd.isna(value):
        year = int(value)
        return year if 2000 <= year <= 2100 else None
    text_val = str(value).strip()
    if text_val.isdigit():
        year = int(text_val)
        return year if 2000 <= year <= 2100 else None
    return None


def _coerce_upload_amount(value: Any) -> float | None:
    if _upload_is_missing(value):
        return None
    if isinstance(value, (int, float)) and not pd.isna(value):
        return float(value)
    text_val = str(value).strip().replace(",", "").replace("$", "")
    if not text_val:
        return None
    try:
        return float(text_val)
    except ValueError:
        return None


def validate_newcustomer_by_bdm_upload_df(df: pd.DataFrame) -> tuple[bool, list[str]]:
    errors: list[str] = []
    seen: set[tuple[str, str, int, int]] = set()

    for idx, row in df.iterrows():
        row_label = int(idx) + 2
        name = str(row.get("NAME CUSTOMER") or "").strip()
        bdm = str(row.get("BDM") or "").strip()
        year = _coerce_upload_year(row.get("YEAR"))
        month = _coerce_upload_month(row.get("MONTH"))
        amount = _coerce_upload_amount(row.get("AMOUNT"))

        if _upload_is_missing(row.get("NAME CUSTOMER")):
            errors.append(f"Row {row_label}: NAME CUSTOMER is required.")
        if _upload_is_missing(row.get("BDM")):
            errors.append(f"Row {row_label}: BDM is required.")
        if year is None:
            errors.append(f"Row {row_label}: YEAR must be a valid year (2000–2100).")
        if month is None:
            errors.append(f"Row {row_label}: MONTH must be 1–12 or a month name.")
        if amount is None:
            errors.append(f"Row {row_label}: AMOUNT must be a valid number.")

        if name and bdm and year is not None and month is not None:
            key = (name.casefold(), bdm.casefold(), year, month)
            if key in seen:
                errors.append(
                    f"Row {row_label}: duplicate record for {name!r}, {bdm!r}, "
                    f"{year}-{month:02d}."
                )
            else:
                seen.add(key)

    return (len(errors) == 0, errors)


def normalize_newcustomer_by_bdm_upload_df(df: pd.DataFrame) -> pd.DataFrame:
    records: list[dict[str, object]] = []
    for _, row in df.iterrows():
        name = str(row["NAME CUSTOMER"]).strip()
        bdm = str(row["BDM"]).strip()
        year = _coerce_upload_year(row["YEAR"])
        month = _coerce_upload_month(row["MONTH"])
        amount = _coerce_upload_amount(row["AMOUNT"])
        if not name or not bdm or year is None or month is None or amount is None:
            continue
        records.append(
            {
                "name_customer": name,
                "bdm": bdm,
                "year": int(year),
                "month": int(month),
                "amount": float(amount),
            }
        )
    if not records:
        return pd.DataFrame(
            columns=["name_customer", "bdm", "assigned_bdm", "year", "month", "amount"]
        )
    return normalize_newcustomer_records_df(pd.DataFrame(records))


def upsert_newcustomer_by_bdm_upload_rows(
    df: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> int:
    """Reemplaza ``quickbooks_newcustomer_by_bdm`` con el archivo cargado manualmente."""
    normalized = normalize_newcustomer_by_bdm_upload_df(df)
    if normalized.empty:
        return 0

    db = eng or engine
    ensure_quickbooks_newcustomer_by_bdm_schema(db)
    records = normalized.to_dict(orient="records")
    try:
        with db.begin() as conn:
            conn.execute(text(f"DELETE FROM {_TABLE}"))
            bulk_upsert_records(
                conn, _UPSERT_SQL, attach_assigned_bdm_to_records(records, eng=eng)
            )
    except OperationalError as error:
        raise RuntimeError(finance_db_operational_hint(error)) from error

    from services.finance_newcustomer_bl_distribution import (
        refresh_newcustomer_bl_distribution_from_scratch,
    )
    from services.finance_quickbooks_newcustomer_summary import (
        refresh_newcustomer_summary_from_scratch,
    )

    refresh_newcustomer_summary_from_scratch(eng=db)
    refresh_newcustomer_bl_distribution_from_scratch(eng=db)

    from services.finance_newcustomer_source import set_newcustomer_source_manual

    set_newcustomer_source_manual(eng=db)
    return len(records)
