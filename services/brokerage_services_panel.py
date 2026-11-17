"""Transport Summary services report: Primus + QuickApp with catalog BDM match.

Includes still-open services from any booked month through the selected month-end,
plus Invoiced / Canceled from the selected month only (same rule as Services By Stage).
"""

from __future__ import annotations

import calendar
import math
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import text

from services.brokerage_quotes_panel import resolve_quickapp_quote_service_line
from services.brokerage_summary_panel import (
    OPEN_STAGES,
    _PRIMUS_STAGE,
    _prev_month,
    _workdays_elapsed,
    quickapp_stage,
)
from services.database import engine
from services.finance_customer_quickbooks import (
    load_customer_assigned_bdm_lookup,
    load_customer_bdm_lookup,
    load_customer_name_spelling_lookup,
    lookup_catalog_value,
)
from services.finance_services_summary import (
    PAYLOAD_PRECIO_TOTAL,
    PAYLOAD_TIPO_SERVICIO,
    _payload_value,
    _snapshot_service_id,
)

_PRIMUS_SQL = text(
    """
    SELECT
        bol_number,
        bol_id,
        linea,
        third_party_name,
        user_name,
        etapa,
        status,
        bill_to_amount,
        track_book_date,
        db_updated_at
    FROM primus_shipments_analytics
    WHERE track_book_date IS NOT NULL
      AND track_book_date::date >= :date_from
      AND track_book_date::date <= :date_to
    """
)

_QUICKAPP_SQL = text(
    """
    SELECT
        fecha_solicitud,
        services_lines_name,
        estado,
        invoicing_status,
        row_payload,
        synced_at
    FROM bi_smart_services_report_all
    WHERE services_lines_name IN (
            'FLORIDA LOCAL INLAND FREIGHT',
            'INTERSTATE INLAND FREIGHT'
        )
      AND fecha_solicitud IS NOT NULL
      AND fecha_solicitud::date >= :date_from
      AND fecha_solicitud::date <= :date_to
    """
)

_LAST_SYNC_SQL = text(
    """
    SELECT
        (SELECT MAX(db_updated_at) FROM primus_shipments_analytics) AS primus_synced_at,
        (SELECT MAX(synced_at) FROM bi_smart_services_report_all) AS quickapp_synced_at
    """
)

CLOSED_STAGES = frozenset({"invoiced", "canceled"})
REVIEW_CURRENT = "currentMonth"
REVIEW_PRIOR = "priorMonth"
REVIEW_OLDER = "older"


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def _iso_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    raw = str(value).strip()
    return raw[:10] if raw else None


def _iso_ts(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number):
        return None
    return number


def _selected_line(mode: str | None) -> str | None:
    raw = str(mode or "").strip().upper()
    if not raw or raw == "ALL":
        return None
    return raw


def _parse_service_date(value: Any) -> date | None:
    raw = _iso_date(value)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _review_bucket(service_day: date, year: int, month: int) -> str:
    if service_day.year == year and service_day.month == month:
        return REVIEW_CURRENT
    prev_y, prev_m = _prev_month(year, month)
    if service_day.year == prev_y and service_day.month == prev_m:
        return REVIEW_PRIOR
    return REVIEW_OLDER


def _include_in_report(stage: str, service_day: date, month_start: date, month_end: date) -> bool:
    """Open stages: any booked month through month_end. Closed: selected month only."""
    if stage in OPEN_STAGES:
        return service_day <= month_end
    if stage in CLOSED_STAGES:
        return month_start <= service_day <= month_end
    return False


def _enrich_client(
    client: str,
    *,
    name_lookup: dict[str, str],
    bdm_lookup: dict[str, str],
    assigned_lookup: dict[str, str],
) -> dict[str, Any]:
    catalog_name = lookup_catalog_value(name_lookup, client) if client else ""
    matched = bool(catalog_name)
    bdm = lookup_catalog_value(bdm_lookup, client) if matched else ""
    assigned_bdm = lookup_catalog_value(assigned_lookup, client) if matched else ""
    return {
        "client": catalog_name or client or "—",
        "catalogMatched": matched,
        "bdm": bdm or None,
        "assignedBdm": assigned_bdm or None,
        "missingBdm": matched and not bdm,
        "missingAssignedBdm": matched and not assigned_bdm,
    }


def _load_primus_rows(date_from: date, date_to: date) -> list[dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(
            _PRIMUS_SQL,
            {"date_from": date_from.isoformat(), "date_to": date_to.isoformat()},
        ).mappings().all()
    out: list[dict[str, Any]] = []
    for row in rows:
        line = str(row.get("linea") or "").strip().upper() or "OTRO"
        service_number = str(row.get("bol_number") or "").strip()
        if not service_number and row.get("bol_id") is not None:
            service_number = str(row.get("bol_id"))
        stage = _PRIMUS_STAGE.get(str(row.get("etapa") or ""))
        if stage is None:
            continue
        out.append(
            {
                "dataOrigin": "Primus",
                "line": line,
                "serviceNumber": service_number or None,
                "serviceDate": _iso_date(row.get("track_book_date")),
                "status": str(row.get("etapa") or row.get("status") or "").strip() or None,
                "stage": stage,
                "amount": _safe_float(row.get("bill_to_amount")),
                "salesRep": str(row.get("user_name") or "").strip() or None,
                "clientRaw": str(row.get("third_party_name") or "").strip(),
            }
        )
    return out


def _load_quickapp_rows(date_from: date, date_to: date) -> list[dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(
            _QUICKAPP_SQL,
            {"date_from": date_from.isoformat(), "date_to": date_to.isoformat()},
        ).mappings().all()
    out: list[dict[str, Any]] = []
    for row in rows:
        payload = row.get("row_payload") or {}
        if not isinstance(payload, dict):
            payload = {}
        service_type = str(_payload_value(payload, PAYLOAD_TIPO_SERVICIO) or "").strip()
        line = resolve_quickapp_quote_service_line(
            str(row.get("services_lines_name") or ""),
            service_type,
        )
        if not line:
            continue
        amount_raw = _payload_value(payload, PAYLOAD_PRECIO_TOTAL)
        try:
            amount = float(str(amount_raw).replace(",", "").strip()) if amount_raw not in (None, "") else None
        except (TypeError, ValueError):
            amount = None
        stage, _ = quickapp_stage(
            row.get("estado") or _payload_value(payload, "Estado"),
            row.get("invoicing_status") or _payload_value(payload, "Invoicing status"),
        )
        out.append(
            {
                "dataOrigin": "QuickApp",
                "line": line,
                "serviceNumber": _snapshot_service_id(payload) or None,
                "serviceDate": _iso_date(row.get("fecha_solicitud")),
                "status": str(row.get("estado") or _payload_value(payload, "Estado") or "").strip()
                or None,
                "stage": stage,
                "amount": amount,
                "salesRep": str(_payload_value(payload, "BDM") or "").strip() or None,
                "clientRaw": str(_payload_value(payload, "Empresa") or "").strip(),
            }
        )
    return out


def _last_sync() -> dict[str, str | None]:
    try:
        with engine.connect() as conn:
            row = conn.execute(_LAST_SYNC_SQL).mappings().one()
        return {
            "primus": _iso_ts(row.get("primus_synced_at")),
            "quickApp": _iso_ts(row.get("quickapp_synced_at")),
        }
    except Exception:
        return {"primus": None, "quickApp": None}


def build_transport_services_panel(
    *,
    year: int,
    month: int,
    page: int = 1,
    page_size: int = 100,
    mode: str | None = None,
    bdm: str | None = None,
    assigned_bdm: str | None = None,
    client: str | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """
    Primus + QuickApp services aligned with Services By Stage:

    - Open (pending / transit / delivered): any booked month through month-end
    - Invoiced / Canceled: selected month only

    Adds days-open (workdays) and review bucket for open-service triage.
    """
    as_of = today or date.today()
    month_start, month_end = _month_bounds(year, month)
    # Prior calendar year catches lingering opens; selected month closed stages included.
    date_from = date(year - 1, 1, 1)
    date_to = month_end

    name_lookup = load_customer_name_spelling_lookup()
    bdm_lookup = load_customer_bdm_lookup()
    assigned_lookup = load_customer_assigned_bdm_lookup()

    rows: list[dict[str, Any]] = []
    for raw in (*_load_primus_rows(date_from, date_to), *_load_quickapp_rows(date_from, date_to)):
        service_day = _parse_service_date(raw.get("serviceDate"))
        stage = str(raw.get("stage") or "")
        if service_day is None or not _include_in_report(stage, service_day, month_start, month_end):
            continue
        enriched = _enrich_client(
            raw["clientRaw"],
            name_lookup=name_lookup,
            bdm_lookup=bdm_lookup,
            assigned_lookup=assigned_lookup,
        )
        is_open = stage in OPEN_STAGES
        review_bucket = _review_bucket(service_day, year, month) if is_open else REVIEW_CURRENT
        days_open = _workdays_elapsed(service_day, as_of) if is_open else None
        rows.append(
            {
                "dataOrigin": raw["dataOrigin"],
                "line": raw["line"],
                "serviceNumber": raw["serviceNumber"],
                "serviceDate": raw["serviceDate"],
                "status": raw["status"],
                "stage": stage,
                "amount": raw["amount"],
                "salesRep": raw["salesRep"],
                "client": enriched["client"],
                "catalogMatched": enriched["catalogMatched"],
                "bdm": enriched["bdm"],
                "assignedBdm": enriched["assignedBdm"],
                "missingBdm": enriched["missingBdm"],
                "missingAssignedBdm": enriched["missingAssignedBdm"],
                "daysOpen": days_open,
                "reviewBucket": review_bucket,
                "isOpen": is_open,
            }
        )

    selected = _selected_line(mode)
    if selected:
        rows = [row for row in rows if str(row.get("line") or "").upper() == selected]

    bdm_filter = str(bdm or "").strip()
    if bdm_filter and bdm_filter.upper() != "ALL":
        rows = [row for row in rows if str(row.get("bdm") or "") == bdm_filter]

    assigned_filter = str(assigned_bdm or "").strip()
    if assigned_filter and assigned_filter.upper() != "ALL":
        rows = [row for row in rows if str(row.get("assignedBdm") or "") == assigned_filter]

    client_filter = str(client or "").strip()
    if client_filter and client_filter.upper() != "ALL":
        rows = [row for row in rows if str(row.get("client") or "") == client_filter]

    # Review priority: older open first, then prior month, then current; closed last.
    bucket_rank = {REVIEW_OLDER: 0, REVIEW_PRIOR: 1, REVIEW_CURRENT: 2}
    rows.sort(
        key=lambda row: (
            0 if row.get("isOpen") else 1,
            bucket_rank.get(str(row.get("reviewBucket") or ""), 9),
            -(row.get("daysOpen") or 0),
            str(row.get("serviceDate") or ""),
            str(row.get("dataOrigin") or ""),
            str(row.get("serviceNumber") or ""),
        ),
    )

    unmatched_map: dict[str, dict[str, Any]] = {}
    for row in rows:
        if row.get("catalogMatched"):
            continue
        name = str(row.get("client") or "").strip()
        if not name or name == "—":
            continue
        info = unmatched_map.setdefault(
            name,
            {"client": name, "serviceCount": 0, "origins": set()},
        )
        info["serviceCount"] += 1
        info["origins"].add(str(row.get("dataOrigin") or ""))

    unmatched_clients = [
        {
            "client": item["client"],
            "serviceCount": item["serviceCount"],
            "origins": sorted(item["origins"]),
        }
        for item in unmatched_map.values()
    ]
    unmatched_clients.sort(key=lambda item: (-item["serviceCount"], item["client"].lower()))

    open_rows = [row for row in rows if row.get("isOpen")]
    missing_bdm_count = sum(1 for row in rows if row.get("missingBdm") or not row.get("bdm"))
    missing_assigned_count = sum(
        1 for row in rows if row.get("missingAssignedBdm") or not row.get("assignedBdm")
    )

    page = max(1, int(page or 1))
    page_size = max(1, min(200, int(page_size or 100)))
    total_rows = len(rows)
    total_pages = max(1, math.ceil(total_rows / page_size)) if total_rows else 0
    if total_pages and page > total_pages:
        page = total_pages
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]

    return {
        "year": year,
        "month": month,
        "table": {
            "rows": page_rows,
            "page": page,
            "pageSize": page_size,
            "totalRows": total_rows,
            "totalPages": total_pages,
        },
        "alert": {
            "unmatchedClientCount": len(unmatched_clients),
            "unmatchedClients": unmatched_clients,
            "missingBdmServiceCount": missing_bdm_count,
            "missingAssignedBdmServiceCount": missing_assigned_count,
            "openCurrentMonthCount": sum(1 for r in open_rows if r.get("reviewBucket") == REVIEW_CURRENT),
            "openPriorMonthCount": sum(1 for r in open_rows if r.get("reviewBucket") == REVIEW_PRIOR),
            "openOlderCount": sum(1 for r in open_rows if r.get("reviewBucket") == REVIEW_OLDER),
        },
        "lastSync": _last_sync(),
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
