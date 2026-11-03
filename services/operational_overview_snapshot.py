"""Snapshots de Operational Overview por corte ETL (conteos + órdenes por sección)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

from services.database import engine

SectionKey = Literal["unprocessed", "in_process", "finished"]

_SECTION_KEYS: tuple[SectionKey, ...] = ("unprocessed", "in_process", "finished")

_ORDERS_BY_SECTION_SQL = text(
    """
    SELECT
        UPPER(TRIM("ORDER_STATUS_NAME")) AS status_name,
        TRIM("ORDERNUMBER") AS order_number,
        COALESCE("ITEM_QUANTITY", 0)::numeric AS qty_units,
        UPPER(TRIM(COALESCE("CLIENTSHORTNAME", ''))) AS client_shortname
    FROM mintsoft_orders_new
    WHERE "ORDER_STATUS_NAME" IS NOT NULL
      AND TRIM("ORDER_STATUS_NAME") <> ''
      AND "ORDERNUMBER" IS NOT NULL
      AND TRIM("ORDERNUMBER") <> ''
    """
)

_INSERT_RUN_SQL = text(
    """
    INSERT INTO operational_overview_snapshot_run (captured_at, etl_finished_at, total_orders)
    VALUES (now(), :etl_finished_at, :total_orders)
    RETURNING id
    """
)

_INSERT_SECTION_SQL = text(
    """
    INSERT INTO operational_overview_snapshot_section (
        snapshot_run_id,
        section_key,
        order_count,
        line_count,
        unit_count,
        share_pct
    )
    VALUES (
        :snapshot_run_id,
        :section_key,
        :order_count,
        :line_count,
        :unit_count,
        :share_pct
    )
    """
)

_INSERT_STATUS_SQL = text(
    """
    INSERT INTO operational_overview_snapshot_status (
        snapshot_run_id,
        client_shortname,
        status,
        order_count
    )
    VALUES (
        :snapshot_run_id,
        :client_shortname,
        :status,
        :order_count
    )
    ON CONFLICT DO NOTHING
    """
)

_INSERT_ORDER_SQL = text(
    """
    INSERT INTO operational_overview_snapshot_order (
        snapshot_run_id,
        section_key,
        order_number
    )
    VALUES (
        :snapshot_run_id,
        :section_key,
        :order_number
    )
    ON CONFLICT DO NOTHING
    """
)

_PREVIOUS_SECTIONS_SQL = text(
    """
    SELECT section_key, order_count, line_count, unit_count, share_pct
    FROM operational_overview_snapshot_section
    WHERE snapshot_run_id = (
        SELECT id
        FROM operational_overview_snapshot_run
        ORDER BY captured_at DESC
        OFFSET 1
        LIMIT 1
    )
    """
)

_PREVIOUS_ORDERS_SQL = text(
    """
    SELECT section_key, order_number
    FROM operational_overview_snapshot_order
    WHERE snapshot_run_id = (
        SELECT id
        FROM operational_overview_snapshot_run
        ORDER BY captured_at DESC
        OFFSET 1
        LIMIT 1
    )
    """
)

_PREVIOUS_CAPTURED_AT_SQL = text(
    """
    SELECT captured_at
    FROM operational_overview_snapshot_run
    ORDER BY captured_at DESC
    OFFSET 1
    LIMIT 1
    """
)


def ensure_operational_overview_snapshot_schema(eng: Engine | None = None) -> None:
    db = eng or engine
    from services.etl.schema_bootstrap import _project_root, _sql_statements

    scripts_dir = _project_root() / "scripts"
    for name in (
        "061_operational_overview_snapshots.sql",
        "102_operational_overview_snapshot_status.sql",
    ):
        path = scripts_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"Missing DDL file: {path}")
        body = path.read_text(encoding="utf-8")
        with db.begin() as conn:
            for stmt in _sql_statements(body):
                conn.execute(text(stmt))


def build_status_counts(
    raw_rows: list[dict[str, Any]],
) -> dict[tuple[str, str], int]:
    """Distinct orders per (client, status) for one ETL cut."""
    orders: dict[tuple[str, str], set[str]] = {}
    for raw in raw_rows:
        status = str(raw.get("status_name") or "").strip().upper()
        order_number = str(raw.get("order_number") or "").strip()
        if not status or not order_number:
            continue
        client = str(raw.get("client_shortname") or "").strip().upper()
        orders.setdefault((client, status), set()).add(order_number)
    return {key: len(values) for key, values in orders.items()}


def _status_to_section() -> dict[str, SectionKey]:
    from services.operational_overview_dashboard import OPERATIONAL_SECTIONS

    mapping: dict[str, SectionKey] = {}
    for section in OPERATIONAL_SECTIONS:
        key = section["key"]
        for status in section["statuses"]:
            mapping[str(status).upper()] = key
    return mapping


def _build_section_payloads(
    raw_rows: list[dict[str, Any]],
) -> dict[SectionKey, dict[str, Any]]:
    status_to_section = _status_to_section()
    payloads: dict[SectionKey, dict[str, Any]] = {
        key: {
            "orderNumbers": set(),
            "lineCount": 0,
            "unitCount": 0.0,
        }
        for key in _SECTION_KEYS
    }

    for raw in raw_rows:
        status = str(raw.get("status_name") or "").strip().upper()
        section_key = status_to_section.get(status)
        if section_key is None:
            continue

        order_number = str(raw.get("order_number") or "").strip()
        if order_number:
            payloads[section_key]["orderNumbers"].add(order_number)
        payloads[section_key]["lineCount"] += 1
        payloads[section_key]["unitCount"] += float(raw.get("qty_units") or 0)

    total_orders = sum(len(payload["orderNumbers"]) for payload in payloads.values())
    result: dict[SectionKey, dict[str, Any]] = {}
    for key in _SECTION_KEYS:
        payload = payloads[key]
        order_count = len(payload["orderNumbers"])
        share_pct = (order_count / total_orders * 100.0) if total_orders > 0 else 0.0
        result[key] = {
            "orderCount": order_count,
            "lineCount": int(payload["lineCount"]),
            "unitCount": float(payload["unitCount"]),
            "sharePct": round(share_pct, 2),
            "orderNumbers": payload["orderNumbers"],
        }
    return result


def capture_operational_overview_snapshot(
    *,
    eng: Engine | None = None,
    etl_finished_at: datetime | None = None,
) -> int | None:
    """Persist current section counts and order keys after a successful ETL cut."""
    db = eng or engine
    ensure_operational_overview_snapshot_schema(db)

    with db.connect() as conn:
        raw_rows = [dict(row) for row in conn.execute(_ORDERS_BY_SECTION_SQL).mappings().all()]

    section_payloads = _build_section_payloads(raw_rows)
    total_orders = sum(item["orderCount"] for item in section_payloads.values())

    with db.begin() as conn:
        snapshot_run_id = conn.execute(
            _INSERT_RUN_SQL,
            {
                "etl_finished_at": etl_finished_at,
                "total_orders": total_orders,
            },
        ).scalar_one()

        for section_key in _SECTION_KEYS:
            payload = section_payloads[section_key]
            conn.execute(
                _INSERT_SECTION_SQL,
                {
                    "snapshot_run_id": snapshot_run_id,
                    "section_key": section_key,
                    "order_count": payload["orderCount"],
                    "line_count": payload["lineCount"],
                    "unit_count": payload["unitCount"],
                    "share_pct": payload["sharePct"],
                },
            )
            for order_number in payload["orderNumbers"]:
                conn.execute(
                    _INSERT_ORDER_SQL,
                    {
                        "snapshot_run_id": snapshot_run_id,
                        "section_key": section_key,
                        "order_number": order_number,
                    },
                )

        for (client, status), order_count in build_status_counts(raw_rows).items():
            conn.execute(
                _INSERT_STATUS_SQL,
                {
                    "snapshot_run_id": snapshot_run_id,
                    "client_shortname": client,
                    "status": status,
                    "order_count": order_count,
                },
            )

    return int(snapshot_run_id)


def _delta_direction(delta: float) -> Literal["up", "down", "flat"] | None:
    if abs(delta) < 1e-9:
        return "flat"
    return "up" if delta > 0 else "down"


def build_overview_section_deltas(
    current_sections: list[dict[str, Any]],
    *,
    current_order_sets: dict[SectionKey, set[str]],
    eng: Engine | None = None,
) -> tuple[list[dict[str, Any]], datetime | None]:
    """Compare live overview totals against the previous ETL snapshot cut."""
    db = eng or engine
    ensure_operational_overview_snapshot_schema(db)

    with db.connect() as conn:
        previous_rows = conn.execute(_PREVIOUS_SECTIONS_SQL).mappings().all()
        previous_orders = conn.execute(_PREVIOUS_ORDERS_SQL).mappings().all()
        previous_captured_at = conn.execute(_PREVIOUS_CAPTURED_AT_SQL).scalar()

    if not previous_rows:
        enriched = []
        total_orders = sum(int(section.get("orderCount") or 0) for section in current_sections)
        for section in current_sections:
            key = section["key"]
            order_count = int(section.get("orderCount") or 0)
            share_pct = (order_count / total_orders * 100.0) if total_orders > 0 else 0.0
            enriched.append(
                {
                    **section,
                    "sharePct": round(share_pct, 2),
                    "deltaOrders": None,
                    "deltaSharePct": None,
                    "deltaDirection": None,
                    "newOrdersSinceLastSync": None,
                }
            )
        return enriched, None

    previous_by_key = {str(row["section_key"]): dict(row) for row in previous_rows}
    previous_order_sets: dict[SectionKey, set[str]] = {key: set() for key in _SECTION_KEYS}
    for row in previous_orders:
        section_key = str(row["section_key"])
        if section_key in previous_order_sets:
            previous_order_sets[section_key].add(str(row["order_number"]))

    total_orders = sum(int(section.get("orderCount") or 0) for section in current_sections)
    enriched: list[dict[str, Any]] = []

    for section in current_sections:
        key = section["key"]
        order_count = int(section.get("orderCount") or 0)
        share_pct = (order_count / total_orders * 100.0) if total_orders > 0 else 0.0
        previous = previous_by_key.get(key)
        previous_count = int(previous["order_count"]) if previous else 0
        previous_share = float(previous["share_pct"]) if previous else 0.0
        delta_orders = order_count - previous_count
        delta_share = round(share_pct - previous_share, 2)
        current_orders = current_order_sets.get(key, set())
        previous_orders_for_section = previous_order_sets.get(key, set())
        new_orders = len(current_orders - previous_orders_for_section)

        enriched.append(
            {
                **section,
                "sharePct": round(share_pct, 2),
                "deltaOrders": delta_orders,
                "deltaSharePct": delta_share,
                "deltaDirection": _delta_direction(float(delta_orders)),
                "newOrdersSinceLastSync": new_orders,
            }
        )

    captured_at = previous_captured_at
    if isinstance(captured_at, datetime):
        return enriched, captured_at
    return enriched, None
