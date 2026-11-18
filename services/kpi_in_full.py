"""Customer KPI IN FULL novedades — Excel + alta manual, clave ORDER + SKU."""

from __future__ import annotations

import io
import math
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import bindparam, text
from sqlalchemy.engine import Engine

from services.database import engine

_SCHEMA_READY = False

EXCEL_COLUMNS: tuple[str, ...] = (
    "CUSTOMER",
    "REPORT DATE",
    "RESOLUTION DATE",
    "ORDER",
    "TYPE",
    "RESPONSIBLE",
    "SKU",
    "QTY",
    "COST",
    "STATUS",
    "COMMENTS",
)

MAX_UPLOAD_ROWS = 10_000
TEMPLATE_FILENAME = "kpi_in_full_plantilla.xlsx"
TEMPLATE_SHEET = "IN FULL"

_KPI_MONTHS: dict[str, int] = {
    "January": 1,
    "February": 2,
    "March": 3,
    "April": 4,
    "May": 5,
    "June": 6,
    "July": 7,
    "August": 8,
    "September": 9,
    "October": 10,
    "November": 11,
    "December": 12,
}


def parse_kpi_year_month(year: str = "", month: str = "") -> tuple[int, int]:
    year_text = str(year or "").strip()
    month_text = str(month or "").strip()
    year_num = int(year_text) if year_text.isdigit() else 0
    month_num = _KPI_MONTHS.get(month_text, 0)
    return year_num, month_num

_HEADER_ALIASES: dict[str, str] = {
    "CUSTOMER": "customer",
    "REPORT_DATE": "report_date",
    "ORDER_DATE": "order_date",
    "RESOLUTION_DATE": "resolution_date",
    "ORDER": "order_number",
    "ORDER_NUMBER": "order_number",
    "ORDER_NO": "order_number",
    "TYPE": "issue_type",
    "ISSUE_TYPE": "issue_type",
    "RESPONSIBLE": "responsible",
    "SKU": "sku",
    "QTY": "qty",
    "QUANTITY": "qty",
    "COST": "cost",
    "STATUS": "status",
    "COMMENTS": "comments",
    "COMMENT": "comments",
}

_REQUIRED_MAPPED = ("order_number", "sku")

_UPSERT_SQL = text(
    """
    INSERT INTO kpi_in_full_novedad (
        order_number, sku, customer, report_date, order_date, despatch_date, resolution_date,
        issue_type, responsible, qty, cost, status, comments,
        source, created_by, updated_by
    ) VALUES (
        :order_number, :sku, :customer, :report_date, :order_date, :despatch_date, :resolution_date,
        :issue_type, :responsible, :qty, :cost, :status, :comments,
        :source, :created_by, :updated_by
    )
    ON CONFLICT (order_number, sku) DO UPDATE SET
        customer = EXCLUDED.customer,
        report_date = EXCLUDED.report_date,
        order_date = EXCLUDED.order_date,
        despatch_date = EXCLUDED.despatch_date,
        resolution_date = EXCLUDED.resolution_date,
        issue_type = EXCLUDED.issue_type,
        responsible = EXCLUDED.responsible,
        qty = EXCLUDED.qty,
        cost = EXCLUDED.cost,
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
        OR sku ILIKE :like
        OR customer ILIKE :like
        OR status ILIKE :like
        OR responsible ILIKE :like
    )
"""

_DATE_FILTER = """
    (
        :year_num = 0
        OR EXTRACT(YEAR FROM COALESCE(report_date, order_date, despatch_date)) = :year_num
    )
    AND (
        :month_num = 0
        OR EXTRACT(MONTH FROM COALESCE(report_date, order_date, despatch_date)) = :month_num
    )
"""

_LIST_SQL = text(
    f"""
    SELECT
        order_number, sku, customer, report_date, order_date, despatch_date, resolution_date,
        issue_type, responsible, qty, cost, status, comments,
        source, created_at, updated_at, created_by, updated_by
    FROM kpi_in_full_novedad
    WHERE {_CUSTOMER_FILTER}
      AND {_SEARCH_FILTER}
      AND {_DATE_FILTER}
    ORDER BY updated_at DESC, order_number, sku
    LIMIT :limit OFFSET :offset
    """
)

_COUNT_SQL = text(
    f"""
    SELECT COUNT(*)
    FROM kpi_in_full_novedad
    WHERE {_CUSTOMER_FILTER}
      AND {_SEARCH_FILTER}
      AND {_DATE_FILTER}
    """
)

_ORDER_KEYS_SQL = text(
    """
    SELECT DISTINCT
        UPPER(BTRIM(customer)) AS customer,
        BTRIM(order_number) AS order_number
    FROM kpi_in_full_novedad
    WHERE BTRIM(COALESCE(order_number, '')) <> ''
      AND (
          :customer = ''
          OR UPPER(BTRIM(customer)) = UPPER(BTRIM(:customer))
      )
      AND (
          :approved_only = 0
          OR UPPER(REGEXP_REPLACE(BTRIM(COALESCE(status, '')), '[^A-Za-z]', '', 'g'))
             IN ('APPROVED', 'APROVED')
      )
      AND (
          :exclude_customer = 0
          OR UPPER(BTRIM(COALESCE(responsible, ''))) <> 'CUSTOMER'
      )
    """
)

_LOAD_RECORDS_SQL = text(
    """
    SELECT
        order_number, sku, customer, report_date, order_date, despatch_date, resolution_date,
        issue_type, responsible, qty, cost, status, comments
    FROM kpi_in_full_novedad
    WHERE BTRIM(COALESCE(order_number, '')) <> ''
      AND (
          :customer = ''
          OR UPPER(BTRIM(customer)) = UPPER(BTRIM(:customer))
      )
    ORDER BY updated_at DESC, order_number, sku
    """
)

ORDER_SUFFIX_RE = re.compile(r"-(?:SO|ST)-\d+$", re.IGNORECASE)
APPROVED_STATUS_KEYS = frozenset({"APPROVED", "APROVED"})
SHORTAGE_TYPE_KEYS = frozenset(
    {"MISSING PART", "MISSING", "SHORTAGE", "SHORT", "FALTANTE", "FALTANTES"}
)
OVERAGE_TYPE_KEYS = frozenset({"OVERAGE", "EXCESS", "OVER", "SOBRANTE", "SOBRANTES"})
BLANK_FILTER = "__blank__"

_REFRESH_TOKEN_SQL = text(
    """
    SELECT COALESCE(MAX(updated_at)::text, '0')
    FROM kpi_in_full_novedad
    """
)


def ensure_kpi_in_full_schema(eng: Engine | None = None) -> None:
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    db = eng or engine
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    with db.begin() as conn:
        for name in ("077_kpi_in_full.sql", "078_kpi_in_full_order.sql", "079_kpi_in_full_despatch_date.sql"):
            body = (scripts / name).read_text(encoding="utf-8")
            statements = [
                s.strip()
                for s in body.split(";")
                if s.strip() and not s.strip().startswith("--")
            ]
            for stmt in statements:
                conn.execute(text(stmt))
    _SCHEMA_READY = True


def _norm_header(value: object) -> str:
    text = str(value or "").strip().upper()
    text = re.sub(r"[^A-Z0-9]+", "_", text)
    return text.strip("_")


def _is_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and (math.isnan(value) or pd.isna(value)):
        return True
    if pd.isna(value):
        return True
    return str(value).strip() == "" or str(value).strip().lower() in {"nan", "none", "nat"}


def _as_text(value: object) -> str:
    if _is_blank(value):
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return format(value, "g")
    text = str(value).strip()
    if re.fullmatch(r"-?\d+\.0", text):
        return text[:-2]
    return text


def _parse_date(value: object) -> date | None:
    if _is_blank(value):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        serial = float(value)
        if 20000 <= serial <= 80000:
            parsed = pd.to_datetime(serial, unit="D", origin="1899-12-30", errors="coerce")
            if not pd.isna(parsed):
                return parsed.date()
    parsed = pd.to_datetime(value, errors="coerce", dayfirst=False)
    if pd.isna(parsed):
        parsed = pd.to_datetime(value, errors="coerce", dayfirst=True)
    if pd.isna(parsed):
        return None
    return parsed.date()


def _parse_number(value: object) -> float | None:
    if _is_blank(value):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        number = float(value)
        if math.isnan(number) or math.isinf(number):
            return None
        return number
    text = str(value).strip().replace(",", "")
    try:
        number = float(text)
    except ValueError:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def map_excel_headers(columns: list[object]) -> dict[str, str]:
    mapped: dict[str, str] = {}
    for col in columns:
        alias = _HEADER_ALIASES.get(_norm_header(col))
        if alias:
            mapped[alias] = str(col)
    return mapped


def missing_required_headers(columns: list[object]) -> list[str]:
    mapped = map_excel_headers(columns)
    missing: list[str] = []
    if "order_number" not in mapped:
        missing.append("ORDER")
    if "sku" not in mapped:
        missing.append("SKU")
    return missing


def parse_in_full_dataframe(df: pd.DataFrame) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if len(df.index) > MAX_UPLOAD_ROWS:
        raise ValueError(f"File has more than {MAX_UPLOAD_ROWS} data rows")
    missing = missing_required_headers(list(df.columns))
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))

    header_map = map_excel_headers(list(df.columns))
    records_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    errors: list[dict[str, Any]] = []

    for offset, row in df.iterrows():
        excel_row = int(offset) + 2 if isinstance(offset, (int, float)) else 2
        order_number = _as_text(row.get(header_map["order_number"]))
        sku = _as_text(row.get(header_map["sku"]))
        if not order_number or not sku:
            errors.append(
                {
                    "row": excel_row,
                    "message": "ORDER and SKU are required",
                }
            )
            continue

        qty_raw = row.get(header_map["qty"]) if "qty" in header_map else None
        cost_raw = row.get(header_map["cost"]) if "cost" in header_map else None
        qty = _parse_number(qty_raw) if not _is_blank(qty_raw) else None
        cost = _parse_number(cost_raw) if not _is_blank(cost_raw) else None
        if not _is_blank(qty_raw) and qty is None:
            errors.append({"row": excel_row, "message": f"Invalid QTY for {order_number}/{sku}"})
        if not _is_blank(cost_raw) and cost is None:
            errors.append({"row": excel_row, "message": f"Invalid COST for {order_number}/{sku}"})

        record = {
            "order_number": order_number,
            "sku": sku,
            "customer": _as_text(row.get(header_map["customer"])) if "customer" in header_map else "",
            "report_date": _parse_date(row.get(header_map["report_date"])) if "report_date" in header_map else None,
            "order_date": _parse_date(row.get(header_map["order_date"])) if "order_date" in header_map else None,
            "resolution_date": (
                _parse_date(row.get(header_map["resolution_date"])) if "resolution_date" in header_map else None
            ),
            "issue_type": _as_text(row.get(header_map["issue_type"])) if "issue_type" in header_map else "",
            "responsible": _as_text(row.get(header_map["responsible"])) if "responsible" in header_map else "",
            "qty": qty,
            "cost": cost,
            "status": _as_text(row.get(header_map["status"])) if "status" in header_map else "",
            "comments": _as_text(row.get(header_map["comments"])) if "comments" in header_map else "",
        }
        records_by_key[(order_number, sku)] = record

    return list(records_by_key.values()), errors


def parse_in_full_excel(file_bytes: bytes) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    try:
        df = pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl")
    except Exception as exc:
        raise ValueError("Could not read Excel file. Use .xlsx with the IN FULL template columns.") from exc
    df = df.dropna(how="all")
    return parse_in_full_dataframe(df)


def record_from_manual(payload: dict[str, Any]) -> dict[str, Any]:
    order_number = _as_text(payload.get("orderNumber") or payload.get("order_number"))
    sku = _as_text(payload.get("sku"))
    if not order_number or not sku:
        raise ValueError("ORDER and SKU are required")
    qty_raw = payload.get("qty")
    cost_raw = payload.get("cost")
    return {
        "order_number": order_number,
        "sku": sku,
        "customer": _as_text(payload.get("customer")),
        "report_date": _parse_date(payload.get("reportDate") or payload.get("report_date")),
        "order_date": None,
        "despatch_date": None,
        "resolution_date": _parse_date(payload.get("resolutionDate") or payload.get("resolution_date")),
        "issue_type": _as_text(payload.get("type") or payload.get("issue_type")),
        "responsible": _as_text(payload.get("responsible")),
        "qty": _parse_number(qty_raw) if not _is_blank(qty_raw) else None,
        "cost": _parse_number(cost_raw) if not _is_blank(cost_raw) else None,
        "status": _as_text(payload.get("status")),
        "comments": _as_text(payload.get("comments")),
    }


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

    qty = mapping.get("qty")
    cost = mapping.get("cost")
    return {
        "orderNumber": mapping.get("order_number") or "",
        "sku": mapping.get("sku") or "",
        "customer": mapping.get("customer") or "",
        "reportDate": _date(mapping.get("report_date")),
        "orderDate": _date(mapping.get("order_date")),
        "despatchDate": _date(mapping.get("despatch_date")),
        "resolutionDate": _date(mapping.get("resolution_date")),
        "type": mapping.get("issue_type") or "",
        "responsible": mapping.get("responsible") or "",
        "qty": float(qty) if qty is not None else None,
        "cost": float(cost) if cost is not None else None,
        "status": mapping.get("status") or "",
        "comments": mapping.get("comments") or "",
        "source": mapping.get("source") or "",
        "createdAt": _ts(mapping.get("created_at")),
        "updatedAt": _ts(mapping.get("updated_at")),
        "createdBy": mapping.get("created_by") or "",
        "updatedBy": mapping.get("updated_by") or "",
    }


_LOOKUP_ORDER_DATES_SQL = text(
    """
    SELECT
        UPPER(BTRIM(client_shortname)) AS customer,
        BTRIM(order_number) AS order_number,
        (order_date)::date AS order_date,
        (despatch_date)::date AS despatch_date
    FROM mintsoft_orders_analytics
    WHERE (
        :has_customers = 0
        OR UPPER(BTRIM(client_shortname)) IN :customers
    )
      AND (
        BTRIM(order_number) IN :orders
        OR REGEXP_REPLACE(BTRIM(COALESCE(order_number, '')), '-(SO|ST)-[0-9]+$', '', 'i') IN :orders
      )
    """
).bindparams(bindparam("customers", expanding=True), bindparam("orders", expanding=True))


def lookup_order_dates_map(
    records: list[dict[str, Any]],
    *,
    eng: Engine | None = None,
) -> dict[tuple[str, str], tuple[date | None, date | None]]:
    orders = sorted(
        {
            normalize_in_full_order_number(record.get("order_number"))
            for record in records
            if normalize_in_full_order_number(record.get("order_number"))
        }
    )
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
    params = {
        "has_customers": 1 if customers else 0,
        "customers": customers or [""],
        "orders": orders,
    }
    found: dict[tuple[str, str], tuple[date | None, date | None]] = {}
    try:
        with db.connect() as conn:
            rows = conn.execute(_LOOKUP_ORDER_DATES_SQL, params).mappings().all()
    except Exception:
        return {}
    for row in rows:
        key = in_full_order_key(row.get("customer"), row.get("order_number"))
        if not key[1] or key in found:
            continue
        found[key] = (row.get("order_date"), row.get("despatch_date"))
    return found


def enrich_in_full_order_dates(
    records: list[dict[str, Any]],
    *,
    eng: Engine | None = None,
) -> list[dict[str, Any]]:
    found = lookup_order_dates_map(records, eng=eng)
    for record in records:
        key = in_full_order_key(record.get("customer"), record.get("order_number"))
        order_date, despatch_date = found.get(key, (None, None))
        if order_date is not None:
            record["order_date"] = order_date
        if despatch_date is not None:
            record["despatch_date"] = despatch_date
        record.setdefault("despatch_date", None)
        record.setdefault("order_date", None)
    return records


def load_existing_in_full_keys(
    keys: list[tuple[str, str]],
    *,
    eng: Engine | None = None,
) -> set[tuple[str, str]]:
    if not keys:
        return set()
    wanted = set(keys)
    db = eng or engine
    with db.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT order_number, sku
                FROM kpi_in_full_novedad
                WHERE order_number = ANY(:orders)
                """
            ),
            {"orders": [key[0] for key in keys]},
        ).fetchall()
    return {(str(row[0]), str(row[1])) for row in rows if (str(row[0]), str(row[1])) in wanted}


def first_existing_in_full_key(
    keys: list[tuple[str, str]],
    *,
    existing: set[tuple[str, str]] | None = None,
    eng: Engine | None = None,
) -> tuple[str, str] | None:
    found = existing if existing is not None else load_existing_in_full_keys(keys, eng=eng)
    for key in keys:
        if key in found:
            return key
    return None


def duplicate_in_full_upload_message(order_number: str, sku: str) -> str:
    return (
        f"Order {order_number} and SKU {sku} already exist in the database. "
        "The file was not loaded."
    )


def upsert_in_full_records(
    records: list[dict[str, Any]],
    *,
    source: str,
    actor: str,
    eng: Engine | None = None,
    reject_existing: bool = False,
) -> dict[str, Any]:
    if source not in {"excel", "manual"}:
        raise ValueError("Invalid source")
    db = eng or engine
    ensure_kpi_in_full_schema(db)
    if not records:
        return {"inserted": 0, "updated": 0, "rows": []}

    keys = [(r["order_number"], r["sku"]) for r in records]
    existing = load_existing_in_full_keys(keys, eng=db)
    if reject_existing:
        duplicate = first_existing_in_full_key(keys, existing=existing)
        if duplicate is not None:
            raise ValueError(duplicate_in_full_upload_message(duplicate[0], duplicate[1]))

    enrich_in_full_order_dates(records, eng=db)
    params = [
        {
            **record,
            "source": source,
            "created_by": actor,
            "updated_by": actor,
        }
        for record in records
    ]

    with db.begin() as conn:
        conn.execute(_UPSERT_SQL, params)

    inserted = sum(1 for key in keys if key not in existing)
    updated = len(keys) - inserted
    return {"inserted": inserted, "updated": updated}


_PATCH_COLUMNS: dict[str, str] = {
    "customer": "customer",
    "reportDate": "report_date",
    "report_date": "report_date",
    "orderDate": "order_date",
    "order_date": "order_date",
    "resolutionDate": "resolution_date",
    "resolution_date": "resolution_date",
    "type": "issue_type",
    "issue_type": "issue_type",
    "responsible": "responsible",
    "qty": "qty",
    "cost": "cost",
    "status": "status",
    "comments": "comments",
}


def sanitize_in_full_patch(patch: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in patch.items():
        column = _PATCH_COLUMNS.get(key)
        if column is None:
            continue
        if column in {"report_date", "order_date", "resolution_date"}:
            cleaned[column] = _parse_date(value)
        elif column in {"qty", "cost"}:
            cleaned[column] = _parse_number(value) if not _is_blank(value) else None
        elif column in {"customer", "issue_type", "responsible", "status", "comments"}:
            cleaned[column] = _as_text(value)
        else:
            cleaned[column] = value
    return cleaned


def patch_in_full_records(
    keys: list[tuple[str, str]],
    patch: dict[str, Any],
    *,
    actor: str,
    eng: Engine | None = None,
) -> dict[str, Any]:
    fields = sanitize_in_full_patch(patch)
    if not keys:
        return {"updated": 0}
    if not fields:
        raise ValueError("No fields to update")
    db = eng or engine
    ensure_kpi_in_full_schema(db)
    assignments = [f"{column} = :{column}" for column in fields]
    assignments.append("updated_at = NOW()")
    assignments.append("updated_by = :updated_by")
    sql = text(
        f"""
        UPDATE kpi_in_full_novedad
        SET {", ".join(assignments)}
        WHERE order_number = :order_number AND sku = :sku
        """
    )
    updated = 0
    with db.begin() as conn:
        for order_number, sku in keys:
            result = conn.execute(
                sql,
                {
                    **fields,
                    "updated_by": actor,
                    "order_number": order_number,
                    "sku": sku,
                },
            )
            updated += int(result.rowcount or 0)
    return {"updated": updated}


def delete_in_full_records(
    keys: list[tuple[str, str]],
    *,
    eng: Engine | None = None,
) -> dict[str, Any]:
    unique_keys = [(order_number, sku) for order_number, sku in keys if order_number and sku]
    if not unique_keys:
        return {"deleted": 0}
    db = eng or engine
    ensure_kpi_in_full_schema(db)
    sql = text(
        """
        DELETE FROM kpi_in_full_novedad
        WHERE order_number = :order_number AND sku = :sku
        """
    )
    deleted = 0
    with db.begin() as conn:
        for order_number, sku in unique_keys:
            result = conn.execute(sql, {"order_number": order_number, "sku": sku})
            deleted += int(result.rowcount or 0)
    return {"deleted": deleted}


def normalize_customer_filter(customer: str | None) -> str:
    """Empty / All means no CUSTOMER restriction; otherwise trim the client name."""
    value = (customer or "").strip()
    if not value or value.upper() == "ALL":
        return ""
    return value


def in_full_refresh_token(*, eng: Engine | None = None) -> str:
    """Cache-bust token when IN FULL novedades change."""
    db = eng or engine
    ensure_kpi_in_full_schema(db)
    with db.connect() as conn:
        value = conn.execute(_REFRESH_TOKEN_SQL).scalar()
    return str(value or "0")


def normalize_in_full_order_number(value: object) -> str:
    """Strip Mintsoft suffixes such as ``-SO-00011`` / ``-ST-00011`` so ORDER matches analytics."""
    if value is None:
        return ""
    if isinstance(value, float) and (math.isnan(value) or pd.isna(value)):
        return ""
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "<na>", "nat"}:
        return ""
    if re.fullmatch(r"-?\d+\.0", text):
        text = text[:-2]
    return ORDER_SUFFIX_RE.sub("", text).strip()


def compact_status_key(value: object) -> str:
    return re.sub(r"[^A-Z]", "", str(value or "").upper())


def is_approved_status(value: object) -> bool:
    """Excel exports use APROVED (missing P); the form uses Approved."""
    return compact_status_key(value) in APPROVED_STATUS_KEYS


def canonical_status_label(value: object) -> str:
    key = compact_status_key(value)
    if key in APPROVED_STATUS_KEYS:
        return "Approved"
    if key == "DENIED":
        return "Denied"
    if key == "PENDING":
        return "Pending"
    text = str(value or "").strip()
    return text or "(Blank)"


def classify_issue_family(value: object) -> str:
    text = " ".join(str(value or "").strip().upper().split())
    if not text:
        return "other"
    if text in SHORTAGE_TYPE_KEYS or "MISSING" in text or "SHORT" in text or "FALTANTE" in text:
        return "shortage"
    if text in OVERAGE_TYPE_KEYS or "EXCESS" in text or "SOBRANTE" in text:
        return "overage"
    if text == "OVER" or text.startswith("OVER "):
        return "overage"
    return "other"


def in_full_order_key(customer: object, order_number: object) -> tuple[str, str]:
    return (
        str(customer or "").strip().upper(),
        normalize_in_full_order_number(order_number),
    )


def load_in_full_order_keys(
    *,
    customer: str = "",
    approved_only: bool = True,
    exclude_customer_responsible: bool = False,
    eng: Engine | None = None,
) -> set[tuple[str, str]]:
    """Distinct (CUSTOMER, ORDER) pairs. Multiple SKUs on one order count once."""
    db = eng or engine
    ensure_kpi_in_full_schema(db)
    customer_filter = normalize_customer_filter(customer)
    with db.connect() as conn:
        rows = conn.execute(
            _ORDER_KEYS_SQL,
            {
                "customer": customer_filter,
                "approved_only": 1 if approved_only else 0,
                "exclude_customer": 1 if exclude_customer_responsible else 0,
            },
        ).fetchall()
    keys: set[tuple[str, str]] = set()
    for row in rows:
        customer_name = str(row.customer or "").strip().upper()
        order_number = normalize_in_full_order_number(row.order_number)
        if customer_name and order_number:
            keys.add((customer_name, order_number))
        elif order_number:
            keys.add(("", order_number))
    return keys


def load_in_full_novedad_records(*, customer: str = "", eng: Engine | None = None) -> list[dict[str, Any]]:
    db = eng or engine
    ensure_kpi_in_full_schema(db)
    customer_filter = normalize_customer_filter(customer)
    with db.connect() as conn:
        rows = conn.execute(_LOAD_RECORDS_SQL, {"customer": customer_filter}).mappings().all()
    return [dict(row) for row in rows]


def list_in_full_novedades(
    *,
    limit: int = 200,
    offset: int = 0,
    q: str = "",
    customer: str = "",
    year: str = "",
    month: str = "",
    eng: Engine | None = None,
) -> dict[str, Any]:
    db = eng or engine
    ensure_kpi_in_full_schema(db)
    limit = max(1, min(int(limit), 2000))
    offset = max(0, int(offset))
    query = (q or "").strip()
    like = f"%{query}%"
    customer_filter = normalize_customer_filter(customer)
    year_num, month_num = parse_kpi_year_month(year, month)
    params = {
        "q": query,
        "like": like,
        "customer": customer_filter,
        "year_num": year_num,
        "month_num": month_num,
    }
    with db.connect() as conn:
        total = int(conn.execute(_COUNT_SQL, params).scalar() or 0)
        rows = conn.execute(
            _LIST_SQL,
            {**params, "limit": limit, "offset": offset},
        ).fetchall()
    return {
        "total": total,
        "rows": [_to_api_row(row) for row in rows],
    }


def template_excel_bytes() -> tuple[bytes, str]:
    output = io.BytesIO()
    df = pd.DataFrame(columns=list(EXCEL_COLUMNS))
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=TEMPLATE_SHEET)
    return output.getvalue(), TEMPLATE_FILENAME
