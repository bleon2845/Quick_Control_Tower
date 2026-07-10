"""Operational Overview — dashboard por secciones (tarjetas + filas para AG Grid)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine
from services.etl.sync_run_log import PIPELINE_MINTSOFT_ORDERS_NEW
from services.operational_overview_metrics import (
    OPERATIONAL_OVERVIEW_STATUS_ORDER,
    _STATUS_AVG_METRIC,
    format_average_hours,
    parse_duration_text,
)

_ACCENT_RED = "red"
_ACCENT_GREEN = "green"
_ACCENT_YELLOW = "yellow"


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


SectionKey = Literal["unprocessed", "in_process", "finished"]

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
        "PRIORITY" AS priority
    FROM mintsoft_orders_new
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

_ROW_COUNT_SQL = text("SELECT COUNT(*)::bigint FROM mintsoft_orders_new")

_PRIORITY_URGENT = "Priority Urgent"


def _format_ts(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return str(value)


def _serialize_order_row(raw: dict[str, Any]) -> dict[str, Any]:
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
        "priority": raw.get("priority"),
        "highlightWaitingTime": False,
        "highlightPickingTime": False,
        "highlightPriorityUrgent": False,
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
        if item.get("priority") == _PRIORITY_URGENT:
            item["highlightPriorityUrgent"] = True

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


def _build_section_cards(
    grouped: dict[str, list[dict[str, Any]]],
    statuses: tuple[str, ...],
) -> list[dict[str, Any]]:
    order_counts = {status: len(grouped.get(status, [])) for status in statuses}
    accents = operational_overview_status_accents(order_counts)
    cards: list[dict[str, Any]] = []

    for status in statuses:
        status_rows = grouped.get(status, [])
        item_quantity_sum = sum(float(row.get("qty_units") or 0) for row in status_rows)
        item_sku_sum = sum(float(row.get("qty_sku") or 0) for row in status_rows)
        metric_field = _STATUS_AVG_METRIC.get(status)
        avg_hours = None
        if metric_field:
            hours_list = [
                parse_duration_text(
                    str(row.get(metric_field)) if row.get(metric_field) is not None else None
                )
                for row in status_rows
            ]
            valid = [value for value in hours_list if value is not None]
            if valid:
                avg_hours = sum(valid) / len(valid)

        cards.append(
            {
                "status": status,
                "orderCount": len(status_rows),
                "itemQuantitySum": item_quantity_sum,
                "itemSkuSum": item_sku_sum,
                "avgDurationLabel": format_average_hours(avg_hours),
                "accent": accents.get(status, "yellow"),
            }
        )
    return cards


def build_operational_overview_dashboard(
    *,
    eng: Engine | None = None,
) -> dict[str, Any]:
    db = eng or engine
    with db.connect() as conn:
        raw_rows = [dict(row) for row in conn.execute(_ORDERS_SQL).mappings().all()]
        row_count = int(conn.execute(_ROW_COUNT_SQL).scalar() or 0)
        last_sync = conn.execute(
            _LAST_SYNC_SQL,
            {"pipeline": PIPELINE_MINTSOFT_ORDERS_NEW},
        ).mappings().first()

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

        sections.append(
            {
                "key": section_def["key"],
                "title": section_def["title"],
                "statuses": list(statuses),
                "cards": _build_section_cards(grouped_by_status, statuses),
                "rows": section_rows,
            }
        )

    return {
        "sections": sections,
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
    """Compatibilidad: resumen plano de tarjetas (todas las secciones)."""
    dashboard = build_operational_overview_dashboard(eng=eng)
    cards: list[dict[str, Any]] = []
    for section in dashboard["sections"]:
        cards.extend(section["cards"])

    ordered_cards: list[dict[str, Any]] = []
    cards_by_status = {card["status"]: card for card in cards}
    for status in OPERATIONAL_OVERVIEW_STATUS_ORDER:
        ordered_cards.append(
            cards_by_status.get(
                status,
                {
                    "status": status,
                    "orderCount": 0,
                    "itemQuantitySum": 0.0,
                    "itemSkuSum": 0.0,
                    "avgDurationLabel": None,
                    "accent": "yellow",
                },
            )
        )

    return {
        "cards": ordered_cards,
        "totalOrders": dashboard["totalOrders"],
        "lastSync": dashboard["lastSync"],
    }
