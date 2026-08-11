"""Carga maestra, cotización EasyPost y persistencia en PostgreSQL."""

from __future__ import annotations

import io
import logging
from datetime import datetime
from typing import Any, Callable

import pandas as pd
import requests
from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.constants.easypost_constants import (
    CARRIER_ACCOUNTS_URL,
    COLUMN_TO_DB,
    DB_TO_COLUMN,
    EASYPOST_URL,
    FEDEX_CARRIER_ID,
    INPUT_COLUMNS,
    RUN_TYPE_IMMEDIATE,
    RUN_TYPE_WEEKLY,
)
from services.database import engine
from services.etl.schema_bootstrap import ensure_easypost_schema
from services.secrets_env import require_config

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int], None]

NUMERIC_INPUT_COLUMNS = frozenset(
    {"LENGHT", "WIDTH", "HEIGHT", "WEIGHT", "FROM_LAT", "FROM_LNG", "TO_LAT", "TO_LNG"}
)
MASTER_INSERT_CHUNK_SIZE = 2000
QUOTE_INSERT_CHUNK_SIZE = 2000

_INSERT_MASTER_RATES_SQL = text(
    """
    INSERT INTO easypost_rates (
        row_order,
        from_zip, from_lat, from_lng, from_city,
        from_state_id, from_state_name, from_county_fips, from_county_name,
        to_zip, to_lat, to_lng, to_city,
        to_state_id, to_state_name, to_county_fips, to_county_name,
        lenght, width, height, weight
    )
    VALUES (
        :row_order,
        :from_zip, :from_lat, :from_lng, :from_city,
        :from_state_id, :from_state_name, :from_county_fips, :from_county_name,
        :to_zip, :to_lat, :to_lng, :to_city,
        :to_state_id, :to_state_name, :to_county_fips, :to_county_name,
        :lenght, :width, :height, :weight
    )
    """
)


def get_api_key() -> str:
    return require_config("EASYPOST_API_KEY")


def clean_value(value: Any) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if pd.isna(value):
        return None
    s = str(value).strip()
    return s if s else None


def clean_number(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if pd.isna(value):
        return None
    s = str(value).strip().replace(",", ".")
    if not s:
        return None
    return float(s)


def normalize_input_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza nombres de columnas y deja solo las columnas de entrada."""
    renamed = {str(c).strip().upper(): c for c in df.columns}
    missing = [c for c in INPUT_COLUMNS if c not in renamed]
    if missing:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(missing)}")
    out = df.copy()
    out.columns = [str(c).strip().upper() for c in out.columns]
    return out[list(INPUT_COLUMNS)].copy()


def read_rates_file(file_obj) -> pd.DataFrame:
    name = getattr(file_obj, "name", "") or ""
    if name.lower().endswith(".csv"):
        raw = pd.read_csv(file_obj)
    else:
        raw = pd.read_excel(file_obj)
    return normalize_input_dataframe(raw)


def empty_template_dataframe() -> pd.DataFrame:
    return pd.DataFrame(columns=list(INPUT_COLUMNS))


def _strip_timezones_for_excel(df: pd.DataFrame) -> pd.DataFrame:
    """Excel/openpyxl only accepts timezone-naive datetimes."""
    out = df.copy()
    for col in out.columns:
        series = out[col]
        if pd.api.types.is_datetime64_any_dtype(series):
            if getattr(series.dtype, "tz", None) is not None:
                out[col] = series.dt.tz_convert(None)
            continue
        if series.dtype == object and series.map(
            lambda value: isinstance(value, pd.Timestamp) and value.tzinfo is not None
        ).any():
            out[col] = series.map(
                lambda value: value.tz_convert(None)
                if isinstance(value, pd.Timestamp) and value.tzinfo is not None
                else value
            )
    return out


_EXCEL_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def escape_excel_formula_value(value: Any) -> Any:
    """Neutralize CSV/Excel formula injection (QCT-2026-06 / CWE-1236)."""
    if not isinstance(value, str) or not value:
        return value
    if value.startswith(_EXCEL_FORMULA_PREFIXES):
        return f"'{value}"
    return value


def _escape_excel_formulas(df: pd.DataFrame) -> pd.DataFrame:
    """Prefix dangerous string cells so Excel treats them as text, not formulas."""
    out = df.copy()
    for col in out.columns:
        series = out[col]
        if series.dtype != object and not pd.api.types.is_string_dtype(series):
            continue
        out[col] = series.map(escape_excel_formula_value)
    return out


def dataframe_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Rates") -> bytes:
    output = io.BytesIO()
    excel_df = _escape_excel_formulas(_strip_timezones_for_excel(df))
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        excel_df.to_excel(writer, index=False, sheet_name=sheet_name)
    output.seek(0)
    return output.getvalue()


def row_to_input_dict(row: pd.Series) -> dict[str, Any]:
    return {col: row[col] for col in INPUT_COLUMNS}


def build_address(row: pd.Series, *, side: str) -> dict[str, Any]:
    prefix = "FROM_" if side == "from" else "TO_"
    state = clean_value(row.get(f"{prefix}STATE_ID")) or clean_value(row.get(f"{prefix}STATE_NAME"))
    city = clean_value(row.get(f"{prefix}CITY"))
    zip_code = clean_value(row.get(f"{prefix}ZIP"))
    street = city or zip_code or "Rate Quote"
    addr: dict[str, Any] = {
        "street1": street,
        "city": city,
        "state": state,
        "zip": zip_code,
        "country": "US",
        "residential": side == "to",
    }
    return {k: v for k, v in addr.items() if v is not None}


def build_parcel(row: pd.Series) -> dict[str, Any]:
    weight_lb = clean_number(row["WEIGHT"])
    weight_oz = weight_lb * 16 if weight_lb is not None else None
    parcel: dict[str, Any] = {
        "length": clean_number(row["LENGHT"]),
        "width": clean_number(row["WIDTH"]),
        "height": clean_number(row["HEIGHT"]),
        "weight": weight_oz,
    }
    return {k: v for k, v in parcel.items() if v is not None}


def get_rates_from_easypost(
    *,
    to_address: dict[str, Any],
    from_address: dict[str, Any],
    parcel: dict[str, Any],
    carrier_filter: str,
    api_key: str | None = None,
) -> dict[str, Any]:
    key = api_key or get_api_key()
    shipment_data: dict[str, Any] = {
        "to_address": to_address,
        "from_address": from_address,
        "parcel": parcel,
    }
    if carrier_filter == "FedEx":
        shipment_data["carrier_accounts"] = [FEDEX_CARRIER_ID]

    response = requests.post(
        EASYPOST_URL,
        auth=(key, ""),
        json={"shipment": shipment_data},
        timeout=60,
    )
    if response.status_code not in (200, 201):
        raise RuntimeError(f"EasyPost HTTP {response.status_code}: {response.text}")
    return response.json()


def validate_fedex_account(api_key: str | None = None) -> dict[str, Any]:
    key = api_key or get_api_key()
    response = requests.get(
        CARRIER_ACCOUNTS_URL,
        auth=(key, ""),
        timeout=60,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Error consultando carrier accounts: {response.text}")
    for account in response.json():
        if account.get("id") == FEDEX_CARRIER_ID:
            return {"status": "FOUND", "account": account}
    return {"status": "NOT_FOUND", "account": None}


def _input_record_from_row(
    row: pd.Series,
    *,
    row_order: int,
    status: str,
    message: str | None = None,
    rate: dict[str, Any] | None = None,
    shipment_id: str | None = None,
    weight_oz: float | None = None,
) -> dict[str, Any]:
    rec: dict[str, Any] = {
        "row_order": row_order,
        "status": status,
        "message": message,
        "carrier": None,
        "service": None,
        "rate": None,
        "currency": None,
        "delivery_days": None,
        "delivery_date": None,
        "billing_type": None,
        "carrier_account_id": None,
        "shipment_id": shipment_id,
        "weight_oz_sent": weight_oz,
    }
    for col in INPUT_COLUMNS:
        val = row[col]
        if col in ("LENGHT", "WIDTH", "HEIGHT", "WEIGHT", "FROM_LAT", "FROM_LNG", "TO_LAT", "TO_LNG"):
            rec[col] = clean_number(val)
        else:
            rec[col] = clean_value(val)
    if rate:
        rec.update(
            {
                "carrier": rate.get("carrier"),
                "service": rate.get("service"),
                "rate": rate.get("rate"),
                "currency": rate.get("currency"),
                "delivery_days": rate.get("delivery_days"),
                "delivery_date": rate.get("delivery_date"),
                "billing_type": rate.get("billing_type"),
                "carrier_account_id": rate.get("carrier_account_id"),
                "shipment_id": shipment_id,
                "status": "OK",
            }
        )
    return rec


def quote_dataframe(
    df: pd.DataFrame,
    *,
    carrier_filter: str,
    progress: ProgressCallback | None = None,
    api_key: str | None = None,
) -> list[dict[str, Any]]:
    """Cotiza cada fila; devuelve lista aplanada (una fila por tarifa devuelta)."""
    normalized = normalize_input_dataframe(df)
    results: list[dict[str, Any]] = []
    total = len(normalized)

    for row_order, (_, row) in enumerate(normalized.iterrows(), start=1):
        try:
            shipment = get_rates_from_easypost(
                to_address=build_address(row, side="to"),
                from_address=build_address(row, side="from"),
                parcel=build_parcel(row),
                carrier_filter=carrier_filter,
                api_key=api_key,
            )
            rates = shipment.get("rates", [])
            messages = shipment.get("messages", [])
            parcel = build_parcel(row)
            weight_oz = parcel.get("weight")
            shipment_id = shipment.get("id")

            if not rates:
                results.append(
                    _input_record_from_row(
                        row,
                        row_order=row_order,
                        status="NO_RATES",
                        message=str(messages),
                        shipment_id=shipment_id,
                        weight_oz=weight_oz,
                    )
                )
            else:
                for rate in rates:
                    results.append(
                        _input_record_from_row(
                            row,
                            row_order=row_order,
                            status="OK",
                            rate=rate,
                            shipment_id=shipment_id,
                            weight_oz=weight_oz,
                        )
                    )
        except Exception as error:
            results.append(
                _input_record_from_row(
                    row,
                    row_order=row_order,
                    status="ERROR",
                    message=str(error),
                )
            )

        if progress is not None:
            progress(row_order, total)

    return results


def quotes_to_export_dataframe(records: list[dict[str, Any]]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame()
    export_cols = list(INPUT_COLUMNS) + [
        "row_order",
        "status",
        "message",
        "carrier",
        "service",
        "rate",
        "currency",
        "delivery_days",
        "delivery_date",
        "billing_type",
        "carrier_account_id",
        "shipment_id",
        "weight_oz_sent",
    ]
    return pd.DataFrame(records)[export_cols]


def _row_db_values(row: pd.Series, row_order: int) -> dict[str, Any]:
    values: dict[str, Any] = {"row_order": row_order}
    for col in INPUT_COLUMNS:
        db_col = COLUMN_TO_DB[col]
        val = row[col]
        if col in NUMERIC_INPUT_COLUMNS:
            values[db_col] = clean_number(val)
        else:
            values[db_col] = clean_value(val)
    return values


def _build_master_rates_dataframe(normalized: pd.DataFrame) -> pd.DataFrame:
    """Convierte el Excel normalizado a columnas de ``easypost_rates`` (sin iterrows)."""
    n = len(normalized)
    if n == 0:
        return pd.DataFrame()
    data: dict[str, Any] = {"row_order": list(range(1, n + 1))}
    for col in INPUT_COLUMNS:
        db_col = COLUMN_TO_DB[col]
        series = normalized[col]
        if col in NUMERIC_INPUT_COLUMNS:
            numeric = pd.to_numeric(
                series.astype(str).str.strip().str.replace(",", ".", regex=False),
                errors="coerce",
            )
            data[db_col] = numeric.where(numeric.notna(), None)
        else:
            as_str = series.astype(str).str.strip()
            empty = series.isna() | (as_str == "") | (as_str.str.lower() == "nan")
            data[db_col] = as_str.where(~empty, None)
    return pd.DataFrame(data)


def _execute_batched_insert(
    conn,
    sql,
    records: list[dict[str, Any]],
    *,
    chunk_size: int,
    progress: ProgressCallback | None = None,
) -> None:
    total = len(records)
    for start in range(0, total, chunk_size):
        chunk = records[start : start + chunk_size]
        conn.execute(sql, chunk)
        if progress is not None:
            progress(min(start + len(chunk), total), total)


def replace_master_rates(
    df: pd.DataFrame,
    *,
    eng: Engine | None = None,
    progress: ProgressCallback | None = None,
    chunk_size: int = MASTER_INSERT_CHUNK_SIZE,
) -> int:
    """Reemplaza por completo la tabla ``easypost_rates``."""
    db = eng or engine
    ensure_easypost_schema(db)
    normalized = normalize_input_dataframe(df)
    db_df = _build_master_rates_dataframe(normalized)
    total = len(db_df)

    if progress is not None:
        progress(0, max(total, 1))

    with db.begin() as conn:
        conn.execute(text("SET lock_timeout = '180s'"))
        conn.execute(text("SET statement_timeout = '900s'"))

        logger.info("Desvinculando cotizaciones de la base maestra anterior…")
        conn.execute(
            text(
                """
                UPDATE easypost_rate_quotes
                SET master_rate_id = NULL
                WHERE master_rate_id IS NOT NULL
                """
            )
        )
        if progress is not None:
            progress(0, max(total, 1))

        logger.info("Eliminando filas de easypost_rates…")
        conn.execute(text("DELETE FROM easypost_rates"))
        conn.execute(
            text(
                "SELECT setval(pg_get_serial_sequence('easypost_rates', 'id'), 1, false)"
            )
        )

        if total == 0:
            return 0

        records = db_df.to_dict(orient="records")
        logger.info("Insertando %s filas en easypost_rates (lotes de %s)…", total, chunk_size)
        _execute_batched_insert(
            conn,
            _INSERT_MASTER_RATES_SQL,
            records,
            chunk_size=chunk_size,
            progress=progress,
        )

    return total


def load_master_rates_dataframe(*, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_easypost_schema(db)
    select_cols = ", ".join(f"{COLUMN_TO_DB[c]} AS \"{c}\"" for c in INPUT_COLUMNS)
    sql = f"""
        SELECT row_order, {select_cols}
        FROM easypost_rates
        ORDER BY row_order
    """
    with db.connect() as conn:
        df = pd.read_sql(text(sql), conn)
    if df.empty:
        return empty_template_dataframe()
    return df


def count_master_rates(*, eng: Engine | None = None) -> int:
    db = eng or engine
    ensure_easypost_schema(db)
    with db.connect() as conn:
        return int(conn.execute(text("SELECT COUNT(*) FROM easypost_rates")).scalar() or 0)


def _quote_record_to_db(rec: dict[str, Any], *, run_id: int, master_rate_id: int | None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "run_id": run_id,
        "master_rate_id": master_rate_id,
        "row_order": rec.get("row_order"),
        "status": rec.get("status"),
        "message": rec.get("message"),
        "carrier": rec.get("carrier"),
        "service": rec.get("service"),
        "rate": rec.get("rate"),
        "currency": rec.get("currency"),
        "delivery_days": rec.get("delivery_days"),
        "delivery_date": rec.get("delivery_date"),
        "billing_type": rec.get("billing_type"),
        "carrier_account_id": rec.get("carrier_account_id"),
        "shipment_id": rec.get("shipment_id"),
        "weight_oz_sent": rec.get("weight_oz_sent"),
    }
    for col in INPUT_COLUMNS:
        out[COLUMN_TO_DB[col]] = rec.get(col)
    return out


def _create_quote_run(
    *,
    run_type: str,
    carrier_filter: str,
    eng: Engine,
) -> int:
    with eng.begin() as conn:
        run_id = conn.execute(
            text(
                """
                INSERT INTO easypost_rate_quote_run (run_type, carrier_filter, status)
                VALUES (:run_type, :carrier_filter, 'running')
                RETURNING id
                """
            ),
            {"run_type": run_type, "carrier_filter": carrier_filter},
        ).scalar_one()
    return int(run_id)


def _finish_quote_run(
    *,
    run_id: int,
    status: str,
    input_row_count: int,
    quote_row_count: int,
    error_message: str | None,
    eng: Engine,
) -> None:
    with eng.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE easypost_rate_quote_run
                SET status = :status,
                    input_row_count = :input_row_count,
                    quote_row_count = :quote_row_count,
                    error_message = :error_message,
                    completed_at = now()
                WHERE id = :run_id
                """
            ),
            {
                "run_id": run_id,
                "status": status,
                "input_row_count": input_row_count,
                "quote_row_count": quote_row_count,
                "error_message": error_message,
            },
        )


_INSERT_QUOTE_ROWS_SQL = text(
    """
    INSERT INTO easypost_rate_quotes (
        run_id, master_rate_id, row_order,
        from_zip, from_lat, from_lng, from_city,
        from_state_id, from_state_name, from_county_fips, from_county_name,
        to_zip, to_lat, to_lng, to_city,
        to_state_id, to_state_name, to_county_fips, to_county_name,
        lenght, width, height, weight,
        status, message, carrier, service, rate, currency,
        delivery_days, delivery_date, billing_type,
        carrier_account_id, shipment_id, weight_oz_sent
    )
    VALUES (
        :run_id, :master_rate_id, :row_order,
        :from_zip, :from_lat, :from_lng, :from_city,
        :from_state_id, :from_state_name, :from_county_fips, :from_county_name,
        :to_zip, :to_lat, :to_lng, :to_city,
        :to_state_id, :to_state_name, :to_county_fips, :to_county_name,
        :lenght, :width, :height, :weight,
        :status, :message, :carrier, :service, :rate, :currency,
        :delivery_days, :delivery_date, :billing_type,
        :carrier_account_id, :shipment_id, :weight_oz_sent
    )
    """
)


def _insert_quote_rows(
    run_id: int,
    records: list[dict[str, Any]],
    *,
    eng: Engine,
    chunk_size: int = QUOTE_INSERT_CHUNK_SIZE,
) -> None:
    if not records:
        return
    db_rows = [_quote_record_to_db(r, run_id=run_id, master_rate_id=r.get("master_rate_id")) for r in records]
    with eng.begin() as conn:
        conn.execute(text("SET statement_timeout = '900s'"))
        _execute_batched_insert(conn, _INSERT_QUOTE_ROWS_SQL, db_rows, chunk_size=chunk_size)


def persist_quote_run(
    records: list[dict[str, Any]],
    *,
    run_type: str,
    carrier_filter: str,
    input_row_count: int,
    eng: Engine | None = None,
) -> int:
    db = eng or engine
    ensure_easypost_schema(db)
    run_id = _create_quote_run(run_type=run_type, carrier_filter=carrier_filter, eng=db)
    try:
        _insert_quote_rows(run_id, records, eng=db)
        _finish_quote_run(
            run_id=run_id,
            status="success",
            input_row_count=input_row_count,
            quote_row_count=len(records),
            error_message=None,
            eng=db,
        )
    except Exception as exc:
        _finish_quote_run(
            run_id=run_id,
            status="error",
            input_row_count=input_row_count,
            quote_row_count=0,
            error_message=str(exc),
            eng=db,
        )
        raise
    return run_id


def list_quote_runs(*, limit: int = 50, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    ensure_easypost_schema(db)
    with db.connect() as conn:
        return pd.read_sql(
            text(
                """
                SELECT
                    id,
                    run_type,
                    carrier_filter,
                    status,
                    input_row_count,
                    quote_row_count,
                    started_at,
                    completed_at,
                    error_message
                FROM easypost_rate_quote_run
                ORDER BY started_at DESC
                LIMIT :limit
                """
            ),
            conn,
            params={"limit": limit},
        )


def load_quotes_for_run(run_id: int, *, eng: Engine | None = None) -> pd.DataFrame:
    db = eng or engine
    select_input = ", ".join(f"q.{COLUMN_TO_DB[c]} AS \"{c}\"" for c in INPUT_COLUMNS)
    sql = f"""
        SELECT
            q.row_order,
            {select_input},
            q.status,
            q.message,
            q.carrier,
            q.service,
            q.rate,
            q.currency,
            q.delivery_days,
            q.delivery_date,
            q.billing_type,
            q.carrier_account_id,
            q.shipment_id,
            q.weight_oz_sent,
            q.quoted_at,
            r.run_type,
            r.started_at AS run_started_at
        FROM easypost_rate_quotes q
        JOIN easypost_rate_quote_run r ON r.id = q.run_id
        WHERE q.run_id = :run_id
        ORDER BY q.row_order, q.id
    """
    with db.connect() as conn:
        return pd.read_sql(text(sql), conn, params={"run_id": run_id})


def run_weekly_master_quotes(
    *,
    carrier_filter: str = "FedEx",
    eng: Engine | None = None,
    progress: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Cotiza todas las filas de ``easypost_rates`` y persiste en ``easypost_rate_quotes``."""
    db = eng or engine
    ensure_easypost_schema(db)
    master_df = load_master_rates_dataframe(eng=db)
    input_count = len(master_df)
    if input_count == 0:
        raise RuntimeError("easypost_rates está vacía; cargue la base maestra antes de cotizar.")

    with db.connect() as conn:
        master_ids = conn.execute(
            text("SELECT id, row_order FROM easypost_rates ORDER BY row_order")
        ).fetchall()

    id_by_order = {int(r.row_order): int(r.id) for r in master_ids}

    records = quote_dataframe(master_df, carrier_filter=carrier_filter, progress=progress)
    for rec in records:
        order = rec.get("row_order")
        if order is not None:
            rec["master_rate_id"] = id_by_order.get(int(order))

    run_id = persist_quote_run(
        records,
        run_type=RUN_TYPE_WEEKLY,
        carrier_filter=carrier_filter,
        input_row_count=input_count,
        eng=db,
    )
    logger.info(
        "Weekly EasyPost quotes run_id=%s input_rows=%s quote_rows=%s",
        run_id,
        input_count,
        len(records),
    )
    return {
        "run_id": run_id,
        "input_row_count": input_count,
        "quote_row_count": len(records),
    }


def format_run_label(run_row: pd.Series) -> str:
    started = run_row["started_at"]
    if isinstance(started, datetime):
        started_s = started.strftime("%Y-%m-%d %H:%M")
    else:
        started_s = str(started)
    run_type = run_row.get("run_type", "")
    status = run_row.get("status", "")
    quotes = run_row.get("quote_row_count") or 0
    return f"#{int(run_row['id'])} · {run_type} · {started_s} · {status} · {quotes:,} filas"
