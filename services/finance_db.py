"""Persistencia PostgreSQL: registros consolidados QuickBooks y filas Primus."""

from __future__ import annotations

import calendar
import json
import threading
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from services.database import engine
from services.finance_analytics_persist import ProgressCallback, bulk_execute_records

COL_BOL = "BOL#"
COL_NUM = "Num"
_SYNC_BATCH_SIZE = 500
_DELETE_BATCH_SIZE = 200
_SCHEMA_ADVISORY_LOCK_KEY = 7726805
_INCOME_TRANSACTION_TYPES = ("Invoice", "Credit Memo", "Sales Receipt")

_SCHEMA_INIT_LOCK = threading.Lock()
_SCHEMA_READY = False

_INSERT_QUICKBOOKS_SQL = text(
    """
    INSERT INTO quickbooks (
        num, date, transaction_type, name, memo_description,
        account, split, amount, balance, entity, business_line, updated_at
    )
    VALUES (
        :num, :date, :transaction_type, :name, :memo_description,
        :account, :split, :amount, :balance, :entity, :business_line, now()
    )
    """
)


_INSERT_PRIMUS_SQL = text(
    """
    INSERT INTO primus (bol_number, row_data)
    VALUES (:bol_number, CAST(:row_data AS jsonb))
    """
)

_INSERT_SHIPMENTS_PRIMUS_SQL = text(
    """
    INSERT INTO shipments_primus (bol_number, row_data)
    VALUES (:bol_number, CAST(:row_data AS jsonb))
    """
)

_UPSERT_SNAPSHOT_META_SQL = text(
    """
    INSERT INTO finance_snapshot_meta (source, row_count, synced_at)
    VALUES (:source, :row_count, now())
    ON CONFLICT (source) DO UPDATE
    SET row_count = EXCLUDED.row_count,
        synced_at = now()
    """
)


@dataclass(frozen=True)
class QuickbooksSyncResult:
    inserted: int
    deleted_pairs: int
    affected_periods: frozenset[tuple[int, int]]


def ensure_finance_registers_schema(eng: Engine | None = None) -> None:
    """Crea tablas finance y aplica migración quickbooks una sola vez por proceso."""
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return

    with _SCHEMA_INIT_LOCK:
        if _SCHEMA_READY:
            return

        db = eng or engine
        path = Path(__file__).resolve().parents[1] / "scripts" / "026_quickbooks_primus.sql"
        body = path.read_text(encoding="utf-8")
        statements = [
            s.strip()
            for s in body.split(";")
            if s.strip() and not s.strip().startswith("--")
        ]
        with db.begin() as conn:
            conn.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": _SCHEMA_ADVISORY_LOCK_KEY},
            )
            for stmt in statements:
                conn.execute(text(stmt))
            _migrate_quickbooks_entity_date_sync(conn)
            _migrate_quickbooks_num_nullable(conn)
            _ensure_shipments_primus_table(conn)

        _SCHEMA_READY = True


def _ensure_shipments_primus_table(conn) -> None:
    path = Path(__file__).resolve().parents[1] / "scripts" / "048_shipments_primus.sql"
    body = path.read_text(encoding="utf-8")
    statements = [
        s.strip()
        for s in body.split(";")
        if s.strip() and not s.strip().startswith("--")
    ]
    for stmt in statements:
        conn.execute(text(stmt))


def _quickbooks_primary_key_columns(conn) -> list[str]:
    return conn.execute(
        text(
            """
            SELECT a.attname
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(c.conkey)
            WHERE t.relname = 'quickbooks' AND c.contype = 'p'
            ORDER BY array_position(c.conkey, a.attnum)
            """
        )
    ).scalars().all()


def _migrate_quickbooks_entity_date_sync(conn) -> None:
    """Idempotente: PK en ``id`` (no en ``num``) e índice (date, entity)."""
    pk_cols = _quickbooks_primary_key_columns(conn)
    if pk_cols == ["num"]:
        conn.execute(text("ALTER TABLE quickbooks ADD COLUMN IF NOT EXISTS id BIGSERIAL"))
        conn.execute(text("ALTER TABLE quickbooks DROP CONSTRAINT quickbooks_pkey"))
        conn.execute(text("ALTER TABLE quickbooks ADD PRIMARY KEY (id)"))
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_quickbooks_date_entity "
            "ON quickbooks (date, entity)"
        )
    )
    conn.execute(
        text("CREATE INDEX IF NOT EXISTS idx_quickbooks_num ON quickbooks (num)")
    )


def _migrate_quickbooks_num_nullable(conn) -> None:
    conn.execute(text("ALTER TABLE quickbooks ALTER COLUMN num DROP NOT NULL"))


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


def _upsert_snapshot_meta(
    conn,
    *,
    source: str,
    row_count: int,
) -> None:
    conn.execute(
        _UPSERT_SNAPSHOT_META_SQL,
        {"source": source, "row_count": int(row_count)},
    )


def load_finance_snapshot_meta(
    *,
    eng: Engine | None = None,
) -> dict[str, dict[str, Any]]:
    """Última sincronización por fuente (``quickbooks``, ``primus``)."""
    db = eng or engine
    ensure_finance_registers_schema(db)
    sql = text(
        """
        SELECT source, row_count, synced_at
        FROM finance_snapshot_meta
        ORDER BY source
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return {
        str(row["source"]): {
            "row_count": int(row["row_count"] or 0),
            "synced_at": row["synced_at"],
        }
        for row in rows
    }


def load_primus_dataframe(*, eng: Engine | None = None) -> pd.DataFrame:
    """Reconstruye el snapshot Primus desde ``primus.row_data``."""
    db = eng or engine
    ensure_finance_registers_schema(db)
    sql = text(
        """
        SELECT row_data
        FROM primus
        ORDER BY bol_number
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    if not rows:
        return pd.DataFrame()
    records = [dict(row["row_data"] or {}) for row in rows]
    return pd.DataFrame(records)


def load_shipments_primus_dataframe(*, eng: Engine | None = None) -> pd.DataFrame:
    """Reconstruye el snapshot Shipments Primus desde ``shipments_primus.row_data``."""
    db = eng or engine
    ensure_finance_registers_schema(db)
    sql = text(
        """
        SELECT row_data
        FROM shipments_primus
        ORDER BY bol_number
        """
    )
    with db.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    if not rows:
        return pd.DataFrame()
    records = [dict(row["row_data"] or {}) for row in rows]
    return pd.DataFrame(records)


def finance_table_has_rows(table: str, *, eng: Engine | None = None) -> bool:
    if table not in {"quickbooks", "primus", "shipments_primus"}:
        raise ValueError(f"Unsupported table: {table}")
    db = eng or engine
    ensure_finance_registers_schema(db)
    sql = text(f"SELECT EXISTS (SELECT 1 FROM {table} LIMIT 1) AS found")
    with db.connect() as conn:
        found = conn.execute(sql).scalar()
    return bool(found)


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
    entity = _normalize_key(row.get("Entity"))
    if not entity:
        return None
    row_date = _coerce_date(row.get("Date"))
    if row_date is None:
        return None
    return {
        "num": _normalize_key(row.get(COL_NUM)),
        "date": row_date,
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


def _records_from_consolidated(consolidated: pd.DataFrame) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for _, row in consolidated.iterrows():
        record = _quickbooks_record(row)
        if record is not None:
            records.append(record)
    return records


def _date_entity_pairs(records: list[dict[str, Any]]) -> set[tuple[date, str]]:
    pairs: set[tuple[date, str]] = set()
    for record in records:
        pairs.add((record["date"], record["entity"]))
    return pairs


def _affected_periods_from_records(records: list[dict[str, Any]]) -> frozenset[tuple[int, int]]:
    periods: set[tuple[int, int]] = set()
    for record in records:
        row_date: date = record["date"]
        periods.add((row_date.year, row_date.month))
    return frozenset(periods)


def _records_are_income_only(records: list[dict[str, Any]]) -> bool:
    types = {
        str(record.get("transaction_type") or "").strip()
        for record in records
        if str(record.get("transaction_type") or "").strip()
    }
    return bool(types) and types <= set(_INCOME_TRANSACTION_TYPES)


def _delete_date_entity_pairs(
    conn,
    pairs: list[tuple[date, str]],
    *,
    batch_size: int = _DELETE_BATCH_SIZE,
    income_types_only: bool = False,
) -> None:
    if not pairs:
        return
    size = max(1, int(batch_size))
    type_filter = ""
    extra: dict[str, object] = {}
    if income_types_only:
        type_filter = """
                AND BTRIM(COALESCE(q.transaction_type, '')) = ANY(:income_types)
        """
        extra["income_types"] = list(_INCOME_TRANSACTION_TYPES)
    for offset in range(0, len(pairs), size):
        chunk = pairs[offset : offset + size]
        dates = [pair[0] for pair in chunk]
        entities = [pair[1] for pair in chunk]
        conn.execute(
            text(
                f"""
                DELETE FROM quickbooks AS q
                USING unnest(CAST(:dates AS date[]), CAST(:entities AS text[])) AS v(d, e)
                WHERE q.date = v.d AND q.entity = v.e
                {type_filter}
                """
            ),
            {"dates": dates, "entities": entities, **extra},
        )


def _delete_entity_date_range(
    conn,
    *,
    entity: str,
    start_date: date,
    end_date: date,
) -> None:
    conn.execute(
        text(
            """
            DELETE FROM quickbooks
            WHERE entity = :entity
              AND date >= :start_date
              AND date <= :end_date
            """
        ),
        {"entity": entity, "start_date": start_date, "end_date": end_date},
    )


def _insert_quickbooks_records(
    conn,
    records: list[dict[str, Any]],
    *,
    batch_size: int = _SYNC_BATCH_SIZE,
) -> None:
    bulk_execute_records(conn, _INSERT_QUICKBOOKS_SQL, records, batch_size=batch_size)


def _sync_quickbooks_in_transaction(
    conn,
    *,
    delete_params: list[dict[str, str | date]],
    records: list[dict[str, Any]],
    batch_size: int,
    income_types_only: bool = False,
) -> None:
    pair_list = sorted({(item["dt"], item["entity"]) for item in delete_params})
    _delete_date_entity_pairs(
        conn,
        pair_list,
        batch_size=_DELETE_BATCH_SIZE,
        income_types_only=income_types_only,
    )
    _insert_quickbooks_records(conn, records, batch_size=batch_size)


def _group_records_by_month(
    records: list[dict[str, Any]],
) -> dict[tuple[int, int], list[dict[str, Any]]]:
    grouped: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        row_date: date = record["date"]
        grouped[(row_date.year, row_date.month)].append(record)
    return grouped


def _sync_quickbooks_monthly_chunks(
    db: Engine,
    *,
    records: list[dict[str, Any]],
    batch_size: int,
    on_progress: ProgressCallback | None = None,
    income_types_only: bool = False,
) -> None:
    """Sync por mes calendario (transacciones más cortas; mejor para sync full)."""
    by_month = _group_records_by_month(records)
    month_keys = sorted(by_month.keys())
    total_months = len(month_keys)

    for index, (year, month) in enumerate(month_keys, start=1):
        month_records = by_month[(year, month)]
        if on_progress is not None:
            on_progress(
                "QuickBooks "
                f"{calendar.month_abbr[month]} {year} "
                f"({index}/{total_months}, {len(month_records):,} rows)…"
            )
        pairs = sorted(_date_entity_pairs(month_records))

        def _run_month(*, batch: int) -> None:
            with db.begin() as conn:
                _delete_date_entity_pairs(
                    conn,
                    pairs,
                    batch_size=_DELETE_BATCH_SIZE,
                    income_types_only=income_types_only,
                )
                _insert_quickbooks_records(conn, month_records, batch_size=batch)

        try:
            _run_month(batch=batch_size)
        except OperationalError as error:
            msg = str(error).lower()
            if "deadlock detected" in msg:
                _run_month(batch=batch_size)
            elif "server closed the connection" in msg:
                _run_month(batch=max(50, batch_size // 5))
            else:
                raise


def sync_quickbooks_register(
    consolidated: pd.DataFrame,
    *,
    eng: Engine | None = None,
    batch_size: int = _SYNC_BATCH_SIZE,
    on_progress: ProgressCallback | None = None,
) -> QuickbooksSyncResult:
    """
    Reemplaza en ``quickbooks`` las filas de cada par (date, entity) presente en el lote.
    Permite ``Num`` repetidos o nulo (Expenses). Si el lote es solo ingresos
    (Invoice / Credit Memo / Sales Receipt), no borra costos ni gastos del ETL.
    Usa lotes para cargas grandes (~20k+ filas).
    """
    if consolidated is None or consolidated.empty:
        return QuickbooksSyncResult(
            inserted=0,
            deleted_pairs=0,
            affected_periods=frozenset(),
        )

    records = _records_from_consolidated(consolidated)
    if not records:
        return QuickbooksSyncResult(
            inserted=0,
            deleted_pairs=0,
            affected_periods=frozenset(),
        )

    pairs = _date_entity_pairs(records)
    affected_periods = _affected_periods_from_records(records)
    income_types_only = _records_are_income_only(records)

    db = eng or engine
    ensure_finance_registers_schema(db)

    by_month = _group_records_by_month(records)
    use_monthly_chunks = len(by_month) > 1 or len(records) >= 5_000

    if use_monthly_chunks:
        if on_progress is not None:
            on_progress(
                f"Syncing QuickBooks in {len(by_month)} monthly batch(es), "
                f"{len(records):,} rows total…"
            )
        _sync_quickbooks_monthly_chunks(
            db,
            records=records,
            batch_size=batch_size,
            on_progress=on_progress,
            income_types_only=income_types_only,
        )
    else:
        delete_params = [{"dt": dt, "entity": entity} for dt, entity in sorted(pairs)]

        def _run_sync(*, batch: int) -> None:
            with db.begin() as conn:
                _sync_quickbooks_in_transaction(
                    conn,
                    delete_params=delete_params,
                    records=records,
                    batch_size=batch,
                    income_types_only=income_types_only,
                )

        try:
            _run_sync(batch=batch_size)
        except OperationalError as error:
            msg = str(error).lower()
            if "deadlock detected" in msg:
                _run_sync(batch=batch_size)
            elif "server closed the connection" in msg:
                _run_sync(batch=max(50, batch_size // 5))
            else:
                raise

    with db.begin() as conn:
        total_rows = conn.execute(text("SELECT COUNT(*) FROM quickbooks")).scalar()
        _upsert_snapshot_meta(
            conn,
            source="quickbooks",
            row_count=int(total_rows or 0),
        )

    return QuickbooksSyncResult(
        inserted=len(records),
        deleted_pairs=len(pairs),
        affected_periods=affected_periods,
    )


def sync_quickbooks_entity_range(
    consolidated: pd.DataFrame,
    *,
    entity: str,
    start_date: date,
    end_date: date,
    eng: Engine | None = None,
    batch_size: int = _SYNC_BATCH_SIZE,
) -> QuickbooksSyncResult:
    """Reemplaza todo el P&L de una compañía en ``[start_date, end_date]``."""
    db = eng or engine
    ensure_finance_registers_schema(db)
    records = [
        record
        for record in _records_from_consolidated(consolidated)
        if record["entity"] == entity
        and start_date <= record["date"] <= end_date
    ]
    with db.begin() as conn:
        _delete_entity_date_range(
            conn,
            entity=entity,
            start_date=start_date,
            end_date=end_date,
        )
        if records:
            _insert_quickbooks_records(conn, records, batch_size=batch_size)
        total_rows = conn.execute(text("SELECT COUNT(*) FROM quickbooks")).scalar()
        _upsert_snapshot_meta(
            conn,
            source="quickbooks",
            row_count=int(total_rows or 0),
        )
    return QuickbooksSyncResult(
        inserted=len(records),
        deleted_pairs=1,
        affected_periods=frozenset({(start_date.year, start_date.month)}),
    )


def _primus_records_from_dataframe(primus_df: pd.DataFrame) -> list[dict[str, Any]]:
    bol_col = find_bol_column(primus_df)
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _, row in primus_df.iterrows():
        bol = _normalize_key(row.get(bol_col))
        if not bol or bol in seen:
            continue
        seen.add(bol)
        records.append(
            {
                "bol_number": bol,
                "row_data": json.dumps(_row_to_json_dict(row), default=str),
            }
        )
    return records


def sync_shipments_primus_snapshot(
    shipments_df: pd.DataFrame,
    *,
    eng: Engine | None = None,
    batch_size: int = _SYNC_BATCH_SIZE,
) -> int:
    """Reemplaza por completo la tabla ``shipments_primus`` con el archivo cargado."""
    db = eng or engine
    ensure_finance_registers_schema(db)

    if shipments_df is None or shipments_df.empty:
        with db.begin() as conn:
            conn.execute(text("TRUNCATE TABLE shipments_primus"))
            _upsert_snapshot_meta(conn, source="shipments_primus", row_count=0)
        return 0

    records = _primus_records_from_dataframe(shipments_df)
    with db.begin() as conn:
        conn.execute(text("TRUNCATE TABLE shipments_primus"))
        if records:
            bulk_execute_records(
                conn,
                _INSERT_SHIPMENTS_PRIMUS_SQL,
                records,
                batch_size=batch_size,
            )
        _upsert_snapshot_meta(conn, source="shipments_primus", row_count=len(records))
    return len(records)


def sync_primus_snapshot(
    primus_df: pd.DataFrame,
    *,
    eng: Engine | None = None,
    batch_size: int = _SYNC_BATCH_SIZE,
) -> int:
    """Reemplaza por completo la tabla ``primus`` con el archivo cargado."""
    if primus_df is not None and not primus_df.empty:
        find_bol_column(primus_df)
    db = eng or engine
    ensure_finance_registers_schema(db)

    if primus_df is None or primus_df.empty:
        with db.begin() as conn:
            conn.execute(text("TRUNCATE TABLE primus"))
            _upsert_snapshot_meta(conn, source="primus", row_count=0)
        return 0

    records = _primus_records_from_dataframe(primus_df)
    with db.begin() as conn:
        conn.execute(text("TRUNCATE TABLE primus"))
        if records:
            bulk_execute_records(conn, _INSERT_PRIMUS_SQL, records, batch_size=batch_size)
        _upsert_snapshot_meta(conn, source="primus", row_count=len(records))
    return len(records)


_DELETE_PRIMUS_API_MONTH_SQL = text(
    """
    DELETE FROM primus
    WHERE COALESCE(row_data->>'_source', '') = 'api'
      AND NULLIF(row_data->>'_book_year', '')::int = :year
      AND NULLIF(row_data->>'_book_month', '')::int = :month
    """
)

_DELETE_PRIMUS_BY_BOLS_SQL = text(
    "DELETE FROM primus WHERE bol_number IN :bols"
).bindparams(bindparam("bols", expanding=True))

_DELETE_PRIMUS_API_ALL_SQL = text(
    """
    DELETE FROM primus
    WHERE COALESCE(row_data->>'_source', '') = 'api'
    """
)

_COUNT_PRIMUS_SQL = text("SELECT COUNT(*)::int FROM primus")


def sync_primus_month_from_dataframe(
    primus_df: pd.DataFrame,
    *,
    year: int,
    month: int,
    eng: Engine | None = None,
    batch_size: int = _SYNC_BATCH_SIZE,
) -> int:
    """
    Actualiza solo filas del mes (origen API) en ``primus``.

    1) Borra filas API del mismo ``year/month``.
    2) Borra cualquier ``bol_number`` que venga en el DF (evita PK conflict).
    3) Inserta el snapshot del mes.
    Conserva uploads manuales y filas API de otros meses.
    """
    db = eng or engine
    ensure_finance_registers_schema(db)

    records = (
        _primus_records_from_dataframe(primus_df)
        if primus_df is not None and not primus_df.empty
        else []
    )
    bols = [r["bol_number"] for r in records]

    with db.begin() as conn:
        conn.execute(
            _DELETE_PRIMUS_API_MONTH_SQL,
            {"year": int(year), "month": int(month)},
        )
        if bols:
            conn.execute(_DELETE_PRIMUS_BY_BOLS_SQL, {"bols": bols})
        if records:
            bulk_execute_records(conn, _INSERT_PRIMUS_SQL, records, batch_size=batch_size)
        total = conn.execute(_COUNT_PRIMUS_SQL).scalar() or 0
        _upsert_snapshot_meta(conn, source="primus", row_count=int(total))
    return len(records)


def sync_primus_api_snapshot_from_dataframe(
    primus_df: pd.DataFrame,
    *,
    eng: Engine | None = None,
    batch_size: int = _SYNC_BATCH_SIZE,
) -> int:
    """
    Reemplaza todas las filas ``_source=api`` en ``primus`` con el DF (abiertos).

    Conserva filas sin ese meta (p. ej. upload manual antiguo).
    """
    db = eng or engine
    ensure_finance_registers_schema(db)

    records = (
        _primus_records_from_dataframe(primus_df)
        if primus_df is not None and not primus_df.empty
        else []
    )
    bols = [r["bol_number"] for r in records]

    with db.begin() as conn:
        conn.execute(_DELETE_PRIMUS_API_ALL_SQL)
        if bols:
            conn.execute(_DELETE_PRIMUS_BY_BOLS_SQL, {"bols": bols})
        if records:
            bulk_execute_records(conn, _INSERT_PRIMUS_SQL, records, batch_size=batch_size)
        total = conn.execute(_COUNT_PRIMUS_SQL).scalar() or 0
        _upsert_snapshot_meta(conn, source="primus", row_count=int(total))
    return len(records)


def insert_new_quickbooks(
    consolidated: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> int:
    """Compatibilidad: delega en ``sync_quickbooks_register``."""
    return sync_quickbooks_register(consolidated, eng=eng).inserted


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


def insert_new_primus(
    primus_df: pd.DataFrame,
    *,
    eng: Engine | None = None,
) -> int:
    """Compatibilidad: delega en ``sync_primus_snapshot``."""
    return sync_primus_snapshot(primus_df, eng=eng)
