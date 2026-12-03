"""Operational Overview — dashboard por secciones (tarjetas + filas para AG Grid)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.admin_users import list_active_clients
from services.database import engine
from services.etl.sync_run_log import PIPELINE_MINTSOFT_ORDERS_NEW
from services.operational_overview_charts import (
    build_picking_hourly_profile,
    build_section_overview_totals,
    build_unprocessed_order_arrival_profile,
)
from services.operational_overview_snapshot import (
    build_overview_section_deltas,
)
from services.operational_overview_metrics import (
    OPERATIONAL_OVERVIEW_STATUS_ORDER,
    PRIORITY_TIER_ORDER,
    _STATUS_AVG_METRIC,
    compute_priority,
    format_average_hours,
    format_operational_timestamp,
    parse_duration_text,
    parse_mintsoft_timestamp,
    priority_highlight_tier,
)

SectionKey = Literal["unprocessed", "in_process", "finished"]

_ACCENT_RED = "red"
_ACCENT_GREEN = "green"
_ACCENT_YELLOW = "yellow"
_PRIORITY_URGENT = "Priority Urgent"
_PRIORITY_1 = "Priority 1"
_PRIORITY_2 = "Priority 2"
_PRIORITY_3 = "Priority 3"

OPERATIONAL_SECTIONS: tuple[dict[str, Any], ...] = (
    {
        "key": "unprocessed",
        "title": "UNPROCESSED",
        "statuses": ("FRAUDRISK", "ONBACKORDER", "NEW", "PRINTED", "AWAITINGPICKING"),
        "timeHighlightField": "waitingtime",
    },
    {
        "key": "in_process",
        "title": "IN PROCESS",
        "statuses": ("PICKINGSTARTED", "PICKED", "PACKED"),
        "timeHighlightField": "pickingtime",
    },
    {
        "key": "finished",
        "title": "FINISHED",
        "statuses": ("DESPATCHED",),
        "timeHighlightField": None,
    },
)

_ORDERS_SQL = text(
    """
    SELECT
        UPPER(TRIM("ORDER_STATUS_NAME")) AS status_name,
        "CLIENTSHORTNAME" AS client_shortname,
        "ORDERNUMBER" AS order_number,
        "ITEM_SKU" AS qty_sku,
        "ITEM_QUANTITY" AS qty_units,
        "ORDERDATE" AS order_date,
        "REQUIREDDELIVERYDATE" AS required_delivery_date,
        "REQUIREDDESPATCHDATE" AS required_despatch_date,
        "WAITINGTIME" AS waitingtime,
        "PICKINGTIME" AS pickingtime,
        "PACKINGTIME" AS packingtime,
        "PICKINGSTARTTIME" AS picking_start_time,
        "PICKINGFINISHTIME" AS picking_finish_time,
        "PICKINGUSER" AS picking_user,
        "DESPATCHDATE" AS despatch_date,
        "DESPATCHEDBYUSER" AS despatched_by_user,
        "PRIORITY" AS priority
    FROM analytics.overview_order_line
    WHERE "ORDER_STATUS_NAME" IS NOT NULL
      AND TRIM("ORDER_STATUS_NAME") <> ''
    ORDER BY "CLIENTSHORTNAME", "ORDERNUMBER"
    """
)

_LAST_SYNC_SQL = text(
    """
    SELECT finished_at, rows_upserted, status
    FROM etl_sync_run
    WHERE pipeline = :pipeline
    ORDER BY finished_at DESC NULLS LAST
    LIMIT 1
    """
)

_ROW_COUNT_SQL = text("SELECT COUNT(*)::bigint FROM analytics.overview_order_line")


def operational_overview_status_accents(
    order_counts: dict[str, int],
) -> dict[str, str]:
    """Rojo = más órdenes, verde = menos, amarillo = valores intermedios."""
    if not order_counts:
        return {}

    labels = list(order_counts.keys())
    if len(labels) == 1:
        return {labels[0]: _ACCENT_YELLOW}

    max_count = max(order_counts.values())
    min_count = min(order_counts.values())
    if max_count == min_count:
        return {label: _ACCENT_YELLOW for label in labels}

    accents: dict[str, str] = {}
    for label, count in order_counts.items():
        if count == max_count:
            accents[label] = _ACCENT_RED
        elif count == min_count:
            accents[label] = _ACCENT_GREEN
        else:
            accents[label] = _ACCENT_YELLOW
    return accents


def _format_ts(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return format_operational_timestamp(value)
    return str(value)


def _priority_record_from_raw(raw: dict[str, Any]) -> dict[str, Any]:
    req_delivery = raw.get("required_delivery_date")
    req_despatch = raw.get("required_despatch_date")
    if isinstance(req_delivery, datetime):
        req_delivery = parse_mintsoft_timestamp(req_delivery)
    if isinstance(req_despatch, datetime):
        req_despatch = parse_mintsoft_timestamp(req_despatch)
    return {
        "client_shortname": raw.get("client_shortname"),
        "requireddeliverydate": req_delivery,
        "requireddespatchdate": req_despatch,
    }


def _serialize_order_row(raw: dict[str, Any]) -> dict[str, Any]:
    priority = compute_priority(_priority_record_from_raw(raw))
    return {
        "status": str(raw.get("status_name") or "").strip().upper(),
        "clientShortName": raw.get("client_shortname"),
        "orderNumber": raw.get("order_number"),
        "qtySku": float(raw.get("qty_sku") or 0),
        "qtyUnits": float(raw.get("qty_units") or 0),
        "orderDate": _format_ts(raw.get("order_date")),
        "requiredDeliveryDate": _format_ts(raw.get("required_delivery_date")),
        "requiredDespatchDate": _format_ts(raw.get("required_despatch_date")),
        "waitingTime": raw.get("waitingtime"),
        "pickingTime": raw.get("pickingtime"),
        "packingTime": raw.get("packingtime"),
        "pickingStartTime": _format_ts(raw.get("picking_start_time")),
        "pickingFinishTime": _format_ts(raw.get("picking_finish_time")),
        "pickingUser": raw.get("picking_user"),
        "despatchDate": _format_ts(raw.get("despatch_date")),
        "despatchUser": raw.get("despatched_by_user"),
        "priority": priority,
        "highlightWaitingTime": False,
        "highlightPickingTime": False,
        "highlightPriorityUrgent": priority == _PRIORITY_URGENT,
        "highlightPriorityTier": priority_highlight_tier(priority),
        "highlightMissingPickingStart": False,
        "highlightMissingPickingFinish": False,
        "highlightInvalidPickingUser": False,
    }


def _max_duration_hours(rows: list[dict[str, Any]], field: str) -> float | None:
    values = [
        parse_duration_text(str(row.get(field)) if row.get(field) is not None else None)
        for row in rows
    ]
    valid = [value for value in values if value is not None]
    return max(valid) if valid else None


def _apply_row_highlights(
    rows: list[dict[str, Any]],
    *,
    time_field: str | None,
    max_hours: float | None,
) -> list[dict[str, Any]]:
    highlighted: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        priority = item.get("priority")
        item["highlightPriorityUrgent"] = priority == _PRIORITY_URGENT
        item["highlightPriorityTier"] = priority_highlight_tier(priority)

        if time_field and max_hours is not None:
            hours = parse_duration_text(
                str(item.get(time_field)) if item.get(time_field) is not None else None
            )
            if hours is not None and abs(hours - max_hours) < 1e-9:
                if time_field == "waitingTime":
                    item["highlightWaitingTime"] = True
                elif time_field == "pickingTime":
                    item["highlightPickingTime"] = True

        highlighted.append(item)
    return highlighted


def _priority_breakdown_from_rows(rows: list[dict[str, Any]]) -> dict[str, int]:
    orders: dict[str, str] = {}
    for row in rows:
        order_number = str(row.get("orderNumber") or "").strip()
        if not order_number:
            continue
        if order_number not in orders:
            orders[order_number] = str(row.get("priority") or _PRIORITY_2)

    counts = {label: 0 for label in PRIORITY_TIER_ORDER}
    for priority in orders.values():
        if priority in counts:
            counts[priority] += 1

    return {
        "priorityUrgent": counts[_PRIORITY_URGENT],
        "priority1": counts[_PRIORITY_1],
        "priority2": counts[_PRIORITY_2],
        "priority3": counts[_PRIORITY_3],
    }


def _build_section_cards(
    rows: list[dict[str, Any]],
    statuses: tuple[str, ...],
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        status = str(row.get("status") or "").strip().upper()
        grouped.setdefault(status, []).append(row)

    order_counts = {status: len(grouped.get(status, [])) for status in statuses}
    accents = operational_overview_status_accents(order_counts)
    cards: list[dict[str, Any]] = []

    for status in statuses:
        status_rows = grouped.get(status, [])
        item_quantity_sum = sum(float(row.get("qtyUnits") or 0) for row in status_rows)
        item_sku_sum = sum(float(row.get("qtySku") or 0) for row in status_rows)
        metric_field = _STATUS_AVG_METRIC.get(status)
        avg_hours = None
        if metric_field:
            metric_key = {
                "waitingtime": "waitingTime",
                "pickingtime": "pickingTime",
                "packingtime": "packingTime",
            }.get(metric_field, metric_field)
            hours_list = [
                parse_duration_text(
                    str(row.get(metric_key)) if row.get(metric_key) is not None else None
                )
                for row in status_rows
            ]
            valid = [value for value in hours_list if value is not None]
            if valid:
                avg_hours = sum(valid) / len(valid)

        if status == "DESPATCHED":
            accent = _ACCENT_GREEN
        else:
            accent = accents.get(status, _ACCENT_YELLOW)

        cards.append(
            {
                "status": status,
                "orderCount": len(status_rows),
                "lineCount": len(status_rows),
                "itemQuantitySum": item_quantity_sum,
                "itemSkuSum": item_sku_sum,
                "avgDurationLabel": format_average_hours(avg_hours, include_prefix=False),
                "accent": accent,
                "priorityBreakdown": _priority_breakdown_from_rows(status_rows),
            }
        )
    return cards


_PICKING_DONE_STATUSES = frozenset({"PICKED", "PACKED", "DESPATCHED"})


def _picking_user_is_unassigned(value: object) -> bool:
    text = str(value or "").strip()
    if not text or text.lower() == "nan":
        return True
    return text.upper() == "ALL"


def _apply_finished_row_highlights(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    highlighted: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["highlightMissingPickingStart"] = not bool(item.get("pickingStartTime"))
        item["highlightMissingPickingFinish"] = not bool(item.get("pickingFinishTime"))
        item["highlightInvalidPickingUser"] = _picking_user_is_unassigned(item.get("pickingUser"))
        highlighted.append(item)
    return highlighted


def _apply_picking_done_highlights(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flag incomplete picking once the order is picked, or when the user is ALL."""
    highlighted: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        status = str(item.get("status") or "").strip().upper()
        user = item.get("pickingUser")
        user_all = str(user or "").strip().upper() == "ALL"
        if status in _PICKING_DONE_STATUSES or user_all:
            item["highlightMissingPickingStart"] = not bool(item.get("pickingStartTime"))
            item["highlightMissingPickingFinish"] = not bool(item.get("pickingFinishTime"))
            item["highlightInvalidPickingUser"] = _picking_user_is_unassigned(user)
        highlighted.append(item)
    return highlighted


def _compute_avg_picking_per_order(section_rows: list[dict[str, Any]]) -> str | None:
    """Promedio de PICKING TIME por orden (distinct ORDERNUMBER)."""
    hours_by_order: dict[str, float] = {}
    for row in section_rows:
        order_number = str(row.get("orderNumber") or "").strip()
        if not order_number or order_number in hours_by_order:
            continue
        hours = parse_duration_text(
            str(row.get("pickingTime")) if row.get("pickingTime") is not None else None
        )
        if hours is not None:
            hours_by_order[order_number] = hours

    if not hours_by_order:
        return None
    avg_hours = sum(hours_by_order.values()) / len(hours_by_order)
    return format_average_hours(avg_hours, include_prefix=False)


def _count_invalid_picking_orders(section_rows: list[dict[str, Any]]) -> int:
    invalid_orders: set[str] = set()
    for row in section_rows:
        order_number = str(row.get("orderNumber") or "").strip()
        if not order_number:
            continue
        if not row.get("pickingStartTime") or not row.get("pickingFinishTime"):
            invalid_orders.add(order_number)
    return len(invalid_orders)


def _normalize_client_filter(client: str | None) -> str | None:
    if client is None:
        return None
    normalized = str(client).strip()
    if not normalized or normalized.upper() == "ALL":
        return None
    return normalized.upper()


def build_operational_overview_dashboard(
    *,
    client: str | None = None,
    eng: Engine | None = None,
) -> dict[str, Any]:
    db = eng or engine
    client_filter = _normalize_client_filter(client)
    with db.connect() as conn:
        raw_rows = [dict(row) for row in conn.execute(_ORDERS_SQL).mappings().all()]
        row_count = int(conn.execute(_ROW_COUNT_SQL).scalar() or 0)
        last_sync = conn.execute(
            _LAST_SYNC_SQL,
            {"pipeline": PIPELINE_MINTSOFT_ORDERS_NEW},
        ).mappings().first()

    clients = ["All"] + [c.short_name for c in list_active_clients(eng=db)]

    if client_filter:
        raw_rows = [
            row
            for row in raw_rows
            if str(row.get("client_shortname") or "").strip().upper() == client_filter
        ]

    grouped_by_status: dict[str, list[dict[str, Any]]] = {}
    for raw in raw_rows:
        status = str(raw.get("status_name") or "").strip().upper()
        grouped_by_status.setdefault(status, []).append(raw)

    sections: list[dict[str, Any]] = []
    for section_def in OPERATIONAL_SECTIONS:
        statuses = section_def["statuses"]
        section_rows: list[dict[str, Any]] = []
        for status in statuses:
            for raw in grouped_by_status.get(status, []):
                section_rows.append(_serialize_order_row(raw))

        time_field = section_def.get("timeHighlightField")
        api_time_field = None
        if time_field == "waitingtime":
            api_time_field = "waitingTime"
        elif time_field == "pickingtime":
            api_time_field = "pickingTime"

        max_hours = _max_duration_hours(section_rows, api_time_field) if api_time_field else None
        section_rows = _apply_row_highlights(
            section_rows,
            time_field=api_time_field,
            max_hours=max_hours,
        )
        section_rows = _apply_picking_done_highlights(section_rows)

        section_payload: dict[str, Any] = {
            "key": section_def["key"],
            "title": section_def["title"],
            "statuses": list(statuses),
            "cards": _build_section_cards(section_rows, statuses),
            "rows": section_rows,
        }
        if section_def["key"] == "unprocessed":
            section_payload["charts"] = {
                "orderArrivalHourly": build_unprocessed_order_arrival_profile(raw_rows),
            }
        elif section_def["key"] == "finished":
            finished_raw = [
                row
                for row in raw_rows
                if str(row.get("status_name") or "").strip().upper() == "DESPATCHED"
            ]
            section_payload["charts"] = {
                "pickingHourly": build_picking_hourly_profile(finished_raw),
            }
            section_payload["invalidPicking"] = {
                "orderCount": _count_invalid_picking_orders(section_rows),
            }
            avg_picking = _compute_avg_picking_per_order(section_rows)
            section_payload["avgPickingPerOrder"] = {
                "label": avg_picking,
            }
        sections.append(section_payload)

    current_order_sets: dict[str, set[str]] = {
        section["key"]: {
            str(row.get("orderNumber")).strip()
            for row in section["rows"]
            if row.get("orderNumber") not in (None, "")
        }
        for section in sections
    }
    overview_sections = [
        {
            "key": section["key"],
            **build_section_overview_totals(section["rows"]),
        }
        for section in sections
    ]
    if client_filter:
        total_filtered_orders = sum(int(section.get("orderCount") or 0) for section in overview_sections)
        enriched_sections = []
        for section in overview_sections:
            order_count = int(section.get("orderCount") or 0)
            share_pct = (order_count / total_filtered_orders * 100.0) if total_filtered_orders > 0 else 0.0
            enriched_sections.append(
                {
                    **section,
                    "sharePct": round(share_pct, 2),
                    "deltaOrders": None,
                    "deltaSharePct": None,
                    "deltaDirection": None,
                    "newOrdersSinceLastSync": None,
                }
            )
        previous_snapshot_at = None
    else:
        enriched_sections, previous_snapshot_at = build_overview_section_deltas(
            overview_sections,
            current_order_sets=current_order_sets,  # type: ignore[arg-type]
            eng=db,
        )

    return {
        "sections": sections,
        "overview": {
            "sections": enriched_sections,
            "previousSnapshotAt": (
                previous_snapshot_at.isoformat()
                if isinstance(previous_snapshot_at, datetime)
                else None
            ),
        },
        "clients": clients,
        "selectedClient": client_filter or "All",
        "totalOrders": row_count,
        "lastSync": (
            {
                "finishedAt": last_sync["finished_at"],
                "rowsUpserted": int(last_sync["rows_upserted"] or 0),
                "status": str(last_sync["status"]),
            }
            if last_sync is not None
            else None
        ),
    }


def build_operational_overview_summary(
    *,
    eng: Engine | None = None,
) -> dict[str, Any]:
    """Resumen plano de tarjetas (todas las secciones)."""
    dashboard = build_operational_overview_dashboard(eng=eng)
    cards: list[dict[str, Any]] = []
    for section in dashboard["sections"]:
        cards.extend(section["cards"])

    cards_by_status = {card["status"]: card for card in cards}
    ordered_cards = [
        cards_by_status.get(
            status,
            {
                "status": status,
                "orderCount": 0,
                "lineCount": 0,
                "itemQuantitySum": 0.0,
                "itemSkuSum": 0.0,
                "avgDurationLabel": None,
                "accent": "yellow",
                "priorityBreakdown": {
                    "priorityUrgent": 0,
                    "priority1": 0,
                    "priority2": 0,
                    "priority3": 0,
                },
            },
        )
        for status in OPERATIONAL_OVERVIEW_STATUS_ORDER
    ]

    return {
        "cards": ordered_cards,
        "totalOrders": dashboard["totalOrders"],
        "lastSync": dashboard["lastSync"],
    }
