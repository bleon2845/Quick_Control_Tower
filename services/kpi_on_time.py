"""Customer KPI On Time justifications — Excel + alta manual, clave STREAM + ORDER."""

from __future__ import annotations

import io
import math
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal

import pandas as pd
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from services.database import engine
from services.kpi_in_full import (
    _as_text,
    _parse_date,
    lookup_order_dates_map,
    normalize_customer_filter,
    normalize_in_full_order_number,
)

OnTimeStream = Literal["outbound", "inbound"]

_SCHEMA_READY = False

STREAMS: tuple[str, ...] = ("outbound", "inbound")

ON_TIME_NOVEDAD_OPTIONS: tuple[str, ...] = (
    "Retraso en Asignación de Vehículo",
    "Cliente Modifica Fecha de Entrega",
)

ON_TIME_RESPONSIBLE_OPTIONS: tuple[str, ...] = ("Quick", "Customer")

EXCEL_COLUMNS: tuple[str, ...] = (
    "CUSTOMER",
    "REPORT DATE",
    "RESOLUTION DATE",
    "ORDER",
    "TYPE",
    "RESPONSIBLE",
    "STATUS",
    "COMMENTS",
)

MAX_UPLOAD_ROWS = 10_000

_HEADER_ALIASES: dict[str, str] = {
    "CUSTOMER": "customer",
    "REPORT_DATE": "report_date",
    "ORDER_DATE": "order_date",
    "RESOLUTION_DATE": "resolution_date",
    "ORDER": "order_number",
    "ORDER_NUMBER": "order_number",
    "ORDER_NO": "order_number",
    "ASN": "order_number",
    "ASN_ID": "order_number",
    "PO": "order_number",
    "PO_REFERENCE": "order_number",
    "POREFERENCE": "order_number",
    "TYPE": "issue_type",
    "ISSUE_TYPE": "issue_type",
    "RESPONSIBLE": "responsible",
    "STATUS": "status",
    "COMMENTS": "comments",
    "COMMENT": "comments",
}

_UPSERT_SQL = text(
    """
    INSERT INTO kpi_on_time_novedad (
        stream, order_number, customer, report_date, order_date, event_date, resolution_date,
        issue_type, responsible, status, comments,
        source, created_by, updated_by
    ) VALUES (
        :stream, :order_number, :customer, :report_date, :order_date, :event_date, :resolution_date,
        :issue_type, :responsible, :status, :comments,
        :source, :created_by, :updated_by
    )
    ON CONFLICT (stream, order_number) DO UPDATE SET
        customer = EXCLUDED.customer,
        report_date = EXCLUDED.report_date,
        order_date = EXCLUDED.order_date,
        event_date = EXCLUDED.event_date,
        resolution_date = EXCLUDED.resolution_date,
        issue_type = EXCLUDED.issue_type,
        responsible = EXCLUDED.responsible,
        status = EXCLUDED.status,
        comments = EXCLUDED.comments,
        source = EXCLUDED.source,
        updated_at = NOW(),
        updated_by = EXCLUDED.updated_by
    """
)

_CUSTOMER_FILTER = """
    (
        :customer = ''
        OR UPPER(BTRIM(customer)) = UPPER(BTRIM(:customer))
    )
"""

_SEARCH_FILTER = """
    (
        :q = ''
        OR order_number ILIKE :like
        OR customer ILIKE :like
        OR status ILIKE :like
        OR responsible ILIKE :like
    )
"""

_LIST_SQL = text(
    f"""
    SELECT
        stream, order_number, customer, report_date, order_date, event_date, resolution_date,
        issue_type, responsible, status, comments,
        source, created_at, updated_at, created_by, updated_by
    FROM kpi_on_time_novedad
    WHERE stream = :stream
      AND {_CUSTOMER_FILTER}
      AND {_SEARCH_FILTER}
    ORDER BY updated_at DESC, order_number
    LIMIT :limit OFFSET :offset
    """
)

_COUNT_SQL = text(
    f"""
    SELECT COUNT(*)
    FROM kpi_on_time_novedad
    WHERE stream = :stream
      AND {_CUSTOMER_FILTER}
      AND {_SEARCH_FILTER}
    """
)

_EXISTING_KEYS_SQL = text(
    """
    SELECT order_number
    FROM kpi_on_time_novedad
    WHERE stream = :stream
      AND order_number IN :orders
    """
).bindparams(bindparam("orders", expanding=True))

_CUSTOMER_RESPONSIBLE_SQL = text(
    """
    SELECT order_number
    FROM kpi_on_time_novedad
    WHERE stream = :stream
      AND UPPER(BTRIM(COALESCE(responsible, ''))) = 'CUSTOMER'
    """
)

_JUSTIFICATIONS_SQL = text(
    """
    SELECT order_number, issue_type, responsible, comments
    FROM kpi_on_time_novedad
    WHERE stream = :stream
      AND order_number IN :orders
    """
).bindparams(bindparam("orders", expanding=True))

_INBOUND_DATES_SQL = text(
    """
    SELECT
        UPPER(BTRIM(client_shortname)) AS customer,
        BTRIM(CAST(asn_id AS text)) AS order_number,
        (booked_in_date)::date AS event_date
    FROM mintsoft_asn_analytics
    WHERE (
        :has_customers = 0
        OR UPPER(BTRIM(client_shortname)) IN :customers
    )
      AND (
        BTRIM(CAST(asn_id AS text)) IN :orders
        OR BTRIM(COALESCE(po_reference, '')) IN :orders
      )
    """
).bindparams(bindparam("customers", expanding=True), bindparam("orders", expanding=True))

_REFRESH_TOKEN_SQL = text(
    """
    SELECT COALESCE(MAX(updated_at)::text, '0')
    FROM kpi_on_time_novedad
    WHERE stream = :stream
    """
)


def _sql_statements(body: str) -> list[str]:
    statements: list[str] = []
    for raw in body.split(";"):
        lines = [
            line
            for line in raw.splitlines()
            if line.strip() and not line.strip().startswith("--")
        ]
        stmt = "\n".join(lines).strip()
        if stmt:
            statements.append(stmt)
    return statements


def ensure_kpi_on_time_schema(eng: Engine | None = None) -> None:
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    db = eng or engine
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    body = (scripts / "109_kpi_on_time.sql").read_text(encoding="utf-8")
    with db.begin() as conn:
        for stmt in _sql_statements(body):
            conn.execute(text(stmt))
    _SCHEMA_READY = True


def normalize_stream(value: object) -> OnTimeStream:
    text = str(value or "").strip().lower()
    if text not in STREAMS:
        raise ValueError("stream must be outbound or inbound")
    return text  # type: ignore[return-value]


def _norm_header(value: object) -> str:
    text = str(value or "").strip().upper()
    text = "".join(ch if ch.isalnum() else "_" for ch in text)
    return text.strip("_")


def _as_order(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and (math.isnan(value) or pd.isna(value)):
        return ""
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "<na>", "nat"}:
        return ""
    if text.endswith(".0") and text[:-2].lstrip("-").isdigit():
        text = text[:-2]
    return text


def record_from_manual(payload: dict[str, Any], *, stream: str) -> dict[str, Any]:
    order_number = _as_order(payload.get("orderNumber") or payload.get("order_number"))
    if not order_number:
        raise ValueError("ORDER is required")
    return {
        "stream": normalize_stream(stream),
        "order_number": order_number,
        "customer": _as_text(payload.get("customer")),
        "report_date": _parse_date(payload.get("reportDate") or payload.get("report_date")),
        "order_date": None,
        "event_date": None,
        "resolution_date": _parse_date(payload.get("resolutionDate") or payload.get("resolution_date")),
        "issue_type": _as_text(payload.get("type") or payload.get("issue_type")),
        "responsible": _as_text(payload.get("responsible")),
        "status": _as_text(payload.get("status")),
        "comments": _as_text(payload.get("comments")),
    }


def parse_on_time_dataframe(df: pd.DataFrame, *, stream: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    stream_value = normalize_stream(stream)
    if df is None or df.empty:
        return [], []
    if len(df.index) > MAX_UPLOAD_ROWS:
        raise ValueError(f"Excel exceeds {MAX_UPLOAD_ROWS} rows")
    header_map: dict[str, str] = {}
    for column in df.columns:
        mapped = _HEADER_ALIASES.get(_norm_header(column))
        if mapped:
            header_map[mapped] = column
    if "order_number" not in header_map:
        raise ValueError("Excel must include an ORDER column")

    records: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen: dict[str, int] = {}
    for index, row in df.iterrows():
        excel_row = int(index) + 2 if isinstance(index, int) else len(records) + 2
        order_number = _as_order(row.get(header_map["order_number"]))
        if not order_number:
            errors.append({"row": excel_row, "message": "ORDER is required"})
            continue
        record = {
            "stream": stream_value,
            "order_number": order_number,
            "customer": _as_text(row.get(header_map["customer"])) if "customer" in header_map else "",
            "report_date": _parse_date(row.get(header_map["report_date"])) if "report_date" in header_map else None,
            "order_date": _parse_date(row.get(header_map["order_date"])) if "order_date" in header_map else None,
            "event_date": None,
            "resolution_date": (
                _parse_date(row.get(header_map["resolution_date"])) if "resolution_date" in header_map else None
            ),
            "issue_type": _as_text(row.get(header_map["issue_type"])) if "issue_type" in header_map else "",
            "responsible": _as_text(row.get(header_map["responsible"])) if "responsible" in header_map else "",
            "status": _as_text(row.get(header_map["status"])) if "status" in header_map else "",
            "comments": _as_text(row.get(header_map["comments"])) if "comments" in header_map else "",
        }
        if order_number in seen:
            records[seen[order_number]] = record
        else:
            seen[order_number] = len(records)
            records.append(record)
    return records, errors


def parse_on_time_excel(content: bytes, *, stream: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    try:
        df = pd.read_excel(io.BytesIO(content), dtype=object)
    except Exception as error:
        raise ValueError(f"Could not read Excel: {error}") from error
    return parse_on_time_dataframe(df, stream=stream)


def template_excel_bytes(*, stream: str) -> tuple[bytes, str]:
    stream_value = normalize_stream(stream)
    buffer = io.BytesIO()
    frame = pd.DataFrame(columns=list(EXCEL_COLUMNS))
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name=stream_value.upper())
    filename = f"kpi_on_time_{stream_value}_plantilla.xlsx"
    return buffer.getvalue(), filename


def _to_api_row(row: Any) -> dict[str, Any]:
    mapping = row._mapping if hasattr(row, "_mapping") else row

    def _date(value: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        return str(value)[:10]

    def _ts(value: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.isoformat()
        return str(value)

    return {
        "stream": mapping.get("stream") or "",
        "orderNumber": mapping.get("order_number") or "",
        "customer": mapping.get("customer") or "",
        "reportDate": _date(mapping.get("report_date")),
        "orderDate": _date(mapping.get("order_date")),
        "eventDate": _date(mapping.get("event_date")),
        "resolutionDate": _date(mapping.get("resolution_date")),
        "type": mapping.get("issue_type") or "",
        "responsible": mapping.get("responsible") or "",
        "status": mapping.get("status") or "",
        "comments": mapping.get("comments") or "",
        "source": mapping.get("source") or "",
        "createdAt": _ts(mapping.get("created_at")),
        "updatedAt": _ts(mapping.get("updated_at")),
        "createdBy": mapping.get("created_by") or "",
        "updatedBy": mapping.get("updated_by") or "",
    }


def list_on_time_novedades(
    *,
    stream: str,
    limit: int = 200,
    offset: int = 0,
    q: str = "",
    customer: str = "",
    eng: Engine | None = None,
) -> dict[str, Any]:
    stream_value = normalize_stream(stream)
    db = eng or engine
    ensure_kpi_on_time_schema(db)
    params = {
        "stream": stream_value,
        "limit": max(1, min(limit, 2000)),
        "offset": max(0, offset),
        "q": (q or "").strip(),
        "like": f"%{(q or '').strip()}%",
        "customer": normalize_customer_filter(customer),
    }
    with db.connect() as conn:
        total = int(conn.execute(_COUNT_SQL, params).scalar() or 0)
        rows = conn.execute(_LIST_SQL, params).fetchall()
    return {"total": total, "rows": [_to_api_row(row) for row in rows]}


def load_existing_on_time_keys(
    stream: str,
    orders: list[str],
    *,
    eng: Engine | None = None,
) -> set[str]:
    unique = [order for order in dict.fromkeys(orders) if order]
    if not unique:
        return set()
    db = eng or engine
    ensure_kpi_on_time_schema(db)
    with db.connect() as conn:
        rows = conn.execute(
            _EXISTING_KEYS_SQL,
            {"stream": normalize_stream(stream), "orders": unique},
        ).fetchall()
    return {str(row.order_number) for row in rows}


def lookup_inbound_event_dates(
    records: list[dict[str, Any]],
    *,
    eng: Engine | None = None,
) -> dict[tuple[str, str], date | None]:
    orders = sorted({_as_order(record.get("order_number")) for record in records if _as_order(record.get("order_number"))})
    customers = sorted(
        {
            str(record.get("customer") or "").strip().upper()
            for record in records
            if str(record.get("customer") or "").strip()
        }
    )
    if not orders:
        return {}
    db = eng or engine
    found: dict[tuple[str, str], date | None] = {}
    try:
        with db.connect() as conn:
            rows = conn.execute(
                _INBOUND_DATES_SQL,
                {
                    "has_customers": 1 if customers else 0,
                    "customers": customers or [""],
                    "orders": orders,
                },
            ).fetchall()
    except Exception:
        return {}
    for row in rows:
        customer = str(row.customer or "").strip().upper()
        order_number = _as_order(row.order_number)
        if order_number:
            found[(customer, order_number)] = row.event_date
    return found


def enrich_on_time_dates(records: list[dict[str, Any]], *, stream: str, eng: Engine | None = None) -> None:
    stream_value = normalize_stream(stream)
    if stream_value == "outbound":
        dates = lookup_order_dates_map(records, eng=eng)
        for record in records:
            customer = str(record.get("customer") or "").strip().upper()
            order_number = normalize_in_full_order_number(record.get("order_number"))
            pair = dates.get((customer, order_number)) or dates.get(("", order_number))
            if not pair:
                continue
            order_date, despatch_date = pair
            record["order_date"] = order_date
            record["event_date"] = despatch_date
        return
    dates = lookup_inbound_event_dates(records, eng=eng)
    for record in records:
        customer = str(record.get("customer") or "").strip().upper()
        order_number = _as_order(record.get("order_number"))
        event_date = dates.get((customer, order_number)) or dates.get(("", order_number))
        if event_date:
            record["event_date"] = event_date


def duplicate_on_time_upload_message(order_number: str) -> str:
    return f"Order {order_number} already exists in the database. The file was not loaded."


def upsert_on_time_records(
    records: list[dict[str, Any]],
    *,
    stream: str,
    source: str,
    actor: str,
    eng: Engine | None = None,
    reject_existing: bool = False,
) -> dict[str, Any]:
    if source not in {"excel", "manual"}:
        raise ValueError("Invalid source")
    stream_value = normalize_stream(stream)
    db = eng or engine
    ensure_kpi_on_time_schema(db)
    if not records:
        return {"inserted": 0, "updated": 0}

    keys = [str(record["order_number"]) for record in records]
    existing = load_existing_on_time_keys(stream_value, keys, eng=db)
    if reject_existing:
        duplicate = next((key for key in keys if key in existing), None)
        if duplicate is not None:
            raise ValueError(duplicate_on_time_upload_message(duplicate))

    enrich_on_time_dates(records, stream=stream_value, eng=db)
    params = [{**record, "stream": stream_value, "source": source, "created_by": actor, "updated_by": actor} for record in records]
    with db.begin() as conn:
        conn.execute(_UPSERT_SQL, params)
    inserted = sum(1 for key in keys if key not in existing)
    return {"inserted": inserted, "updated": len(keys) - inserted}


_PATCH_COLUMNS: dict[str, str] = {
    "customer": "customer",
    "reportDate": "report_date",
    "report_date": "report_date",
    "resolutionDate": "resolution_date",
    "resolution_date": "resolution_date",
    "type": "issue_type",
    "issue_type": "issue_type",
    "novedad": "issue_type",
    "responsible": "responsible",
    "status": "status",
    "comments": "comments",
    "observation": "comments",
}


def sanitize_on_time_patch(patch: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in patch.items():
        column = _PATCH_COLUMNS.get(key)
        if column is None:
            continue
        if column in {"report_date", "resolution_date"}:
            cleaned[column] = _parse_date(value)
        else:
            cleaned[column] = _as_text(value)
    return cleaned


def patch_on_time_records(
    keys: list[str],
    patch: dict[str, Any],
    *,
    stream: str,
    actor: str,
    eng: Engine | None = None,
) -> dict[str, Any]:
    fields = sanitize_on_time_patch(patch)
    unique_keys = [key.strip() for key in dict.fromkeys(keys) if str(key).strip()]
    if not unique_keys:
        return {"updated": 0}
    if not fields:
        raise ValueError("No fields to update")
    db = eng or engine
    ensure_kpi_on_time_schema(db)
    stream_value = normalize_stream(stream)
    assignments = [f"{column} = :{column}" for column in fields]
    assignments.append("updated_at = NOW()")
    assignments.append("updated_by = :updated_by")
    sql = text(
        f"""
        UPDATE kpi_on_time_novedad
        SET {", ".join(assignments)}
        WHERE stream = :stream AND order_number = :order_number
        """
    )
    updated = 0
    with db.begin() as conn:
        for order_number in unique_keys:
            result = conn.execute(
                sql,
                {**fields, "updated_by": actor, "stream": stream_value, "order_number": order_number},
            )
            updated += int(result.rowcount or 0)
    return {"updated": updated}


def delete_on_time_records(
    keys: list[str],
    *,
    stream: str,
    eng: Engine | None = None,
) -> dict[str, Any]:
    unique_keys = [key.strip() for key in dict.fromkeys(keys) if str(key).strip()]
    if not unique_keys:
        return {"deleted": 0}
    db = eng or engine
    ensure_kpi_on_time_schema(db)
    stream_value = normalize_stream(stream)
    sql = text(
        """
        DELETE FROM kpi_on_time_novedad
        WHERE stream = :stream AND order_number = :order_number
        """
    )
    deleted = 0
    with db.begin() as conn:
        for order_number in unique_keys:
            result = conn.execute(sql, {"stream": stream_value, "order_number": order_number})
            deleted += int(result.rowcount or 0)
    return {"deleted": deleted}


def on_time_refresh_token(*, stream: str, eng: Engine | None = None) -> str:
    db = eng or engine
    ensure_kpi_on_time_schema(db)
    with db.connect() as conn:
        value = conn.execute(_REFRESH_TOKEN_SQL, {"stream": normalize_stream(stream)}).scalar()
    return str(value or "0")


def row_order_number(row: dict[str, Any], stream: str) -> str:
    stream_value = normalize_stream(stream)
    keys = ("ID", "orderNumber", "ASN_ID", "asnId") if stream_value == "inbound" else ("ORDERNUMBER", "orderNumber")
    for key in keys:
        value = _as_order(row.get(key))
        if value:
            return value
    return ""


def load_customer_responsible_orders(
    stream: str,
    *,
    eng: Engine | None = None,
) -> set[str]:
    db = eng or engine
    ensure_kpi_on_time_schema(db)
    with db.connect() as conn:
        rows = conn.execute(
            _CUSTOMER_RESPONSIBLE_SQL,
            {"stream": normalize_stream(stream)},
        ).fetchall()
    return {str(row.order_number).strip() for row in rows if str(row.order_number or "").strip()}


def apply_on_time_net(
    summary: dict[str, Any],
    late_order_ids: set[str],
    customer_orders: set[str],
) -> dict[str, Any]:
    """Treat Customer-responsible late orders as on time for the Net KPI."""
    total = int(summary.get("total_orders") or 0)
    on_time = int(summary.get("on_time_orders") or 0)
    late = int(summary.get("late_orders") or 0)
    excused = len({order for order in late_order_ids if order in customer_orders})
    excused = min(excused, late)
    net_on_time = min(on_time + excused, total) if total else 0
    net_late = max(total - net_on_time, 0)
    summary["on_time_net_orders"] = net_on_time
    summary["late_net_orders"] = net_late
    summary["on_time_net_pct"] = round((net_on_time / total) * 100, 1) if total else 0
    summary["late_net_pct"] = round((net_late / total) * 100, 1) if total else 0
    summary["on_time_customer_excused"] = excused
    return summary


def load_justification_map(
    stream: str,
    orders: list[str],
    *,
    eng: Engine | None = None,
) -> dict[str, dict[str, str]]:
    unique = [order for order in dict.fromkeys(orders) if order]
    if not unique:
        return {}
    db = eng or engine
    ensure_kpi_on_time_schema(db)
    with db.connect() as conn:
        rows = conn.execute(
            _JUSTIFICATIONS_SQL,
            {"stream": normalize_stream(stream), "orders": unique},
        ).fetchall()
    found: dict[str, dict[str, str]] = {}
    for row in rows:
        found[str(row.order_number)] = {
            "issue_type": str(row.issue_type or ""),
            "responsible": str(row.responsible or ""),
            "comments": str(row.comments or ""),
        }
    return found


def attach_justifications(
    stream: str,
    rows: list[dict[str, Any]],
    *,
    justifications: dict[str, dict[str, str]] | None = None,
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    stream_value = normalize_stream(stream)
    if not rows:
        return []
    mapping = justifications
    if mapping is None:
        mapping = load_justification_map(
            stream_value,
            [row_order_number(row, stream_value) for row in rows],
            eng=eng,
        )
    attached: list[dict[str, Any]] = []
    for row in rows:
        key = row_order_number(row, stream_value)
        just = mapping.get(key) or {}
        attached.append(
            {
                **row,
                "NOVEDAD": just.get("issue_type") or "",
                "RESPONSIBLE": just.get("responsible") or "",
                "OBSERVATION": just.get("comments") or "",
            }
        )
    return attached


def justification_report_headers(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """English Late On Time report columns: Responsible, Observation, Novedad."""
    remapped: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        novedad = item.pop("NOVEDAD", "")
        if "Novedad" in item:
            novedad = item.pop("Novedad") or novedad
        responsible = item.pop("RESPONSIBLE", "")
        if "Responsible" in item:
            responsible = item.pop("Responsible") or responsible
        observation = item.pop("OBSERVATION", "")
        if "Observation" in item:
            observation = item.pop("Observation") or observation
        item["Responsible"] = responsible or ""
        item["Observation"] = observation or ""
        item["Novedad"] = novedad or ""
        remapped.append(item)
    return remapped


def upsert_on_time_justification(
    *,
    stream: str,
    order_number: str,
    customer: str = "",
    novedad: str = "",
    responsible: str = "",
    observation: str = "",
    actor: str = "",
    eng: Engine | None = None,
) -> dict[str, Any]:
    record = record_from_manual(
        {
            "orderNumber": order_number,
            "customer": customer,
            "type": novedad,
            "responsible": responsible,
            "comments": observation,
        },
        stream=stream,
    )
    return upsert_on_time_records([record], stream=stream, source="manual", actor=actor, eng=eng)
