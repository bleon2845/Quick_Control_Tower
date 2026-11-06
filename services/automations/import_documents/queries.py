"""Consultas del panel: desempeño de la automatización, correos y resultados por ASN."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text

from services.automations.claude_client import ClaudeUsage, estimate_cost_usd
from services.automations.import_documents.store import AUTOMATION_NAME
from services.finance_general_tariff import is_return_asn

MAX_ROWS = 500

_MAIL_COUNTS_SQL = text(
    """
    SELECT status, count(*) AS total,
           COALESCE(sum(input_tokens), 0) AS input_tokens,
           COALESCE(sum(output_tokens), 0) AS output_tokens,
           sum(estimated_cost_usd) AS cost
    FROM automation_import_mail
    WHERE COALESCE(received_at, first_attempt_at) >= :since
    GROUP BY status
    """
)

_FAILED_STEPS_SQL = text(
    """
    SELECT failed_step, count(*) AS total
    FROM automation_import_mail
    WHERE status = 'failed' AND COALESCE(received_at, first_attempt_at) >= :since
    GROUP BY failed_step
    """
)

_ASN_COUNTS_SQL = text(
    """
    SELECT a.review_status, count(*) AS total
    FROM automation_import_asn a
    JOIN automation_import_mail m ON m.id = a.mail_id
    WHERE COALESCE(m.received_at, a.created_at) >= :since
    GROUP BY a.review_status
    """
)

_LAST_RUN_SQL = text(
    """
    SELECT started_at, finished_at, status, output_json, error_message, duration_ms, triggered_by
    FROM automation_run
    WHERE automation = :automation
    ORDER BY started_at DESC
    LIMIT 1
    """
)

_MAILS_SQL = """
    SELECT id, subject, sender, received_at, asn_numbers, documents, status, failed_step,
           error_message, attempts, input_tokens, output_tokens, estimated_cost_usd,
           first_attempt_at, last_attempt_at
    FROM automation_import_mail
    WHERE COALESCE(received_at, first_attempt_at) >= :since
    {status_filter}
    ORDER BY received_at DESC NULLS LAST, id DESC
    LIMIT :limit
"""

_INBOUND_ASN_SQL = text(
    """
    -- inbound asn billing
    SELECT
        m.asn_id AS id,
        max(m.client_short_name) AS client,
        max(m.asn_status_name) AS status,
        max(m.warehouse_name) AS warehouse,
        max(m.supplier) AS supplier,
        max(m.po_reference) AS po_reference,
        max(m.estimated_delivery) AS estimated_delivery,
        max(m.comments) AS comments,
        max(m.goodsintype) AS goods_in_type,
        count(*) AS lines,
        max(m.quantity) AS goods_qty,
        sum(m.item_quantityreceieved) AS qty_units,
        max(m.booked_in_date) AS date_booked,
        max(a.asn_number) AS asn_number,
        max(a.document_name) AS document_name,
        max(c.package_count) AS package_count,
        max(c.package_type) AS package_type,
        max(c.container_size) AS container_size
    FROM mintsoft_asn_list m
    LEFT JOIN automation_import_asn a
      ON a.asn_number = split_part(m.po_reference, '-', 1)
    LEFT JOIN automation_container_size c
      ON c.source_sha256 = a.document_sha256
    GROUP BY m.asn_id
    ORDER BY m.asn_id
    """
)

_CLAUDE_BILLING_SQL = text(
    """
    -- claude billing log
    SELECT id, subject, received_at, asn_numbers, status,
           input_tokens, output_tokens, estimated_cost_usd
    FROM automation_import_mail
    ORDER BY received_at DESC NULLS LAST, id DESC
    """
)

_ASNS_SQL = """
    SELECT asn_number, mintsoft_asn_ids, client_short_name, container_size,
           origin_port, origin_city, origin_country,
           destination_port, destination_city, destination_country,
           package_count, package_type, review_status, review_reason,
           document_name, match_rule, confidence, mail_subject, mail_received_at, updated_at
    FROM v_automation_import_asn
    WHERE COALESCE(mail_received_at, created_at) >= :since
    {filters}
    ORDER BY asn_number DESC
    LIMIT :limit
"""


def _since(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def fetch_summary(conn: Any, *, days: int) -> dict[str, Any]:
    since = _since(days)
    mails = {"processed": 0, "needs_review": 0, "failed": 0}
    input_tokens = output_tokens = 0
    cost: Decimal | None = None
    for row in conn.execute(_MAIL_COUNTS_SQL, {"since": since}).mappings():
        mails[str(row["status"])] = int(row["total"])
        group_in = int(row["input_tokens"])
        group_out = int(row["output_tokens"])
        input_tokens += group_in
        output_tokens += group_out
        group_cost = row["cost"]
        if group_cost is None and (group_in or group_out):
            group_cost = estimate_cost_usd(
                ClaudeUsage(model="", input_tokens=group_in, output_tokens=group_out)
            )
        if group_cost is not None:
            cost = (cost or Decimal("0")) + Decimal(group_cost)
    failed_steps = {
        str(row["failed_step"] or "unknown"): int(row["total"])
        for row in conn.execute(_FAILED_STEPS_SQL, {"since": since}).mappings()
    }
    asns = {"accepted": 0, "needs_review": 0}
    for row in conn.execute(_ASN_COUNTS_SQL, {"since": since}).mappings():
        asns[str(row["review_status"])] = int(row["total"])
    last = conn.execute(_LAST_RUN_SQL, {"automation": AUTOMATION_NAME}).mappings().first()
    total = sum(mails.values())
    return {
        "days": days,
        "mails": {**mails, "total": total},
        "successRate": round(mails["processed"] / total, 4) if total else None,
        "failedSteps": failed_steps,
        "asns": {**asns, "total": sum(asns.values())},
        "inputTokens": input_tokens,
        "outputTokens": output_tokens,
        "estimatedCostUsd": float(cost) if cost is not None else None,
        "lastRun": _serialize_run(last),
    }


def fetch_mails(conn: Any, *, days: int, status: str | None = None) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"since": _since(days), "limit": MAX_ROWS}
    status_filter = ""
    if status:
        status_filter = "AND status = :status"
        params["status"] = status
    rows = conn.execute(text(_MAILS_SQL.format(status_filter=status_filter)), params).mappings()
    return [
        {
            "id": int(r["id"]),
            "subject": r["subject"],
            "sender": r["sender"],
            "receivedAt": _iso(r["received_at"]),
            "asnNumbers": list(r["asn_numbers"] or []),
            "documents": list(r["documents"] or []),
            "status": r["status"],
            "failedStep": r["failed_step"],
            "errorMessage": r["error_message"],
            "attempts": int(r["attempts"]),
            "inputTokens": int(r["input_tokens"] or 0),
            "outputTokens": int(r["output_tokens"] or 0),
            "estimatedCostUsd": _float(
                resolve_mail_cost(int(r["input_tokens"] or 0), int(r["output_tokens"] or 0), r["estimated_cost_usd"])
            ),
            "firstAttemptAt": _iso(r["first_attempt_at"]),
            "lastAttemptAt": _iso(r["last_attempt_at"]),
        }
        for r in rows
    ]


def fetch_asns(
    conn: Any, *, days: int, status: str | None = None, search: str | None = None
) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"since": _since(days), "limit": MAX_ROWS}
    filters: list[str] = []
    if status:
        filters.append("AND review_status = :status")
        params["status"] = status
    if search and search.strip():
        filters.append(
            "AND (asn_number ILIKE :search OR document_name ILIKE :search"
            " OR mail_subject ILIKE :search)"
        )
        params["search"] = f"%{search.strip()}%"
    sql = text(_ASNS_SQL.format(filters=" ".join(filters)))
    return [
        {
            "asnNumber": r["asn_number"],
            "mintsoftAsnIds": list(r["mintsoft_asn_ids"] or []),
            "client": r["client_short_name"],
            "containerSize": r["container_size"],
            "originPort": r["origin_port"],
            "originCity": r["origin_city"],
            "originCountry": r["origin_country"],
            "destinationPort": r["destination_port"],
            "destinationCity": r["destination_city"],
            "destinationCountry": r["destination_country"],
            "packageCount": r["package_count"],
            "packageType": r["package_type"],
            "reviewStatus": r["review_status"],
            "reviewReason": r["review_reason"],
            "documentName": r["document_name"],
            "matchRule": r["match_rule"],
            "confidence": _float(r["confidence"]),
            "mailSubject": r["mail_subject"],
            "mailReceivedAt": _iso(r["mail_received_at"]),
            "updatedAt": _iso(r["updated_at"]),
        }
        for r in conn.execute(sql, params).mappings()
    ]


def _serialize_run(row: Any) -> dict[str, Any] | None:
    if row is None:
        return None
    output = row["output_json"] if isinstance(row["output_json"], dict) else {}
    return {
        "startedAt": _iso(row["started_at"]),
        "finishedAt": _iso(row["finished_at"]),
        "status": row["status"],
        "found": int(output.get("found") or 0),
        "processed": int(output.get("processed") or 0),
        "needsReview": int(output.get("needs_review") or 0),
        "failed": int(output.get("failed") or 0),
        "errorMessage": row["error_message"],
        "durationMs": row["duration_ms"],
        "triggeredBy": row["triggered_by"],
    }


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def resolve_mail_cost(input_tokens: int, output_tokens: int, stored: Any) -> Decimal | None:
    """Usa el costo guardado. Si falta, lo calcula con las tarifas actuales."""
    if stored is not None:
        return Decimal(stored)
    if input_tokens == 0 and output_tokens == 0:
        return Decimal("0.000000")
    from services.automations.claude_client import ClaudeUsage, estimate_cost_usd

    return estimate_cost_usd(
        ClaudeUsage(model="", input_tokens=input_tokens, output_tokens=output_tokens)
    )


_BL_NOISE = frozenset(
    {"BL", "HBL", "MBL", "BOL", "MULTBL", "BILL", "LADING", "DRAFT", "PDF", "OF", "HOUSE", "OI"}
)
_BL_TOKEN = re.compile(r"[A-Z]{2,}\d{4,}|\d{6,}[A-Z0-9]*")


def bill_of_lading_number(document_name: str | None, asn_number: str | None = None) -> str | None:
    """Saca la referencia del BL del nombre del archivo. No usa el número de ASN."""
    if not document_name:
        return None
    stem = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", document_name)
    asn = (asn_number or "").upper()
    for token in re.findall(r"[A-Za-z0-9]+", stem):
        upper = token.upper()
        if upper in _BL_NOISE or upper == asn:
            continue
        if _BL_TOKEN.fullmatch(upper):
            return upper
    return None


def _blank(value: Any) -> str | None:
    if value is None:
        return None
    text_value = str(value).strip()
    return text_value or None


def inbound_billing_status(
    asn_number: str | None,
    po_reference: str | None,
    client: str | None,
) -> str:
    """Un Return queda Invoiced con Mintsoft. El resto, solo si tiene BL."""
    if is_return_asn(po_reference, client) or asn_number:
        return "Invoiced"
    return "Pending"


def fetch_inbound_asn_billing(
    conn: Any,
    *,
    year: int | None = None,
    month: int | None = None,
    client: str | None = None,
) -> dict[str, Any]:
    """Un ASN de Mintsoft por fila. Return o con BL queda Invoiced; el resto, Pending."""
    rows = conn.execute(_INBOUND_ASN_SQL).mappings()
    seen_asn: set[str] = set()
    selected_client = (client or "").strip()
    asns = []
    for row in rows:
        if year is not None and month is not None and not _booked_in_month(row["date_booked"], year, month):
            continue
        row_client = _blank(row["client"])
        if selected_client and selected_client.lower() != "all":
            if (row_client or "").upper() != selected_client.upper():
                continue
        asn_number = str(row["asn_number"] or "")
        group_key = asn_number or f"asn:{row['id']}"
        first_of_asn = group_key not in seen_asn
        seen_asn.add(group_key)
        asns.append(
            {
                "id": int(row["id"]),
                "client": row_client,
                "status": inbound_billing_status(asn_number, _blank(row["po_reference"]), row_client),
                "warehouse": _blank(row["warehouse"]),
                "supplier": _blank(row["supplier"]),
                "poReference": _blank(row["po_reference"]),
                "estimatedDelivery": _iso(row["estimated_delivery"]),
                "comments": _blank(row["comments"]),
                "goodsInType": _blank(row["goods_in_type"]),
                "lines": int(row["lines"] or 0),
                "goodsQty": _float(row["goods_qty"]),
                "qtyUnits": _float(row["qty_units"]),
                "dateBooked": _iso(row["date_booked"]),
                "billOfLading": bill_of_lading_number(row["document_name"], row["asn_number"]),
                "packageCount": int(row["package_count"]) if first_of_asn and row["package_count"] is not None else None,
                "packageType": _blank(row["package_type"]) if first_of_asn else None,
                "containerSize": _blank(row["container_size"]) if first_of_asn else None,
            }
        )
    return {"asns": asns}


def _booked_in_month(value: Any, year: int, month: int) -> bool:
    """La fecha de reserva se lee en Colombia, igual que la columna de la tabla."""
    if value is None:
        return False
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        booked = value.astimezone(ZoneInfo("America/Bogota")).date()
    elif isinstance(value, date):
        booked = value
    else:
        return False
    return booked.year == year and booked.month == month


def fetch_claude_billing_log(conn: Any) -> dict[str, Any]:
    """Log de tokens y costo por correo, con todo lo guardado hasta ahora."""
    rows = conn.execute(_CLAUDE_BILLING_SQL).mappings()
    mails: list[dict[str, Any]] = []
    input_tokens = output_tokens = 0
    total_cost = Decimal("0")
    cost_complete = True
    for row in rows:
        tokens_in = int(row["input_tokens"] or 0)
        tokens_out = int(row["output_tokens"] or 0)
        cost = resolve_mail_cost(tokens_in, tokens_out, row["estimated_cost_usd"])
        input_tokens += tokens_in
        output_tokens += tokens_out
        if cost is None:
            cost_complete = False
        else:
            total_cost += cost
        mails.append(
            {
                "id": int(row["id"]),
                "receivedAt": _iso(row["received_at"]),
                "asnNumbers": list(row["asn_numbers"] or []),
                "subject": row["subject"],
                "status": row["status"],
                "inputTokens": tokens_in,
                "outputTokens": tokens_out,
                "estimatedCostUsd": _float(cost),
            }
        )
    return {
        "asOf": datetime.now(timezone.utc).isoformat(),
        "mailCount": len(mails),
        "inputTokens": input_tokens,
        "outputTokens": output_tokens,
        "estimatedCostUsd": _float(total_cost) if cost_complete else None,
        "mails": mails,
    }


def _float(value: Any) -> float | None:
    return float(value) if value is not None else None
