"""Join the location catalog with the latest Storage billing snapshot."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.modules.warehouse.api import (
    dominant_client,
    is_multi_sku,
    multi_sku_count,
    occupancy_pct,
    rack_match,
    rank_clients,
    warehouse_occupancy,
)
from services.database import engine
from services.warehouse_location_store import WAREHOUSE_ID

_BILLING = text(
    """
    SELECT
        UPPER(TRIM(location)) AS code,
        client_shortname,
        sku,
        product_name,
        quantity
    FROM analytics.storage_location_snapshot
    WHERE etl_date = (
        SELECT MAX(etl_date) FROM analytics.storage_location_snapshot
    )
    """
)

_CATALOG = text(
    """
    SELECT name
    FROM warehouse.location
    WHERE warehouse_id = :warehouse_id
    """
)

_LATEST = text("SELECT MAX(etl_date) FROM analytics.storage_location_snapshot")


def build_occupancy_report(
    names: list[str],
    billing_rows: list[dict[str, Any]],
    etl_date: str | None,
) -> dict[str, Any]:
    """Match rack codes to billing lines and summarize each aisle."""
    slots_by_aisle: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for raw in names:
        parsed = rack_match(code := raw.strip().upper())
        if parsed is None:
            continue
        aisle_id, column, letter, digit = parsed
        slots_by_aisle[aisle_id].append(
            {
                "code": code,
                "column": column,
                "level": f"{letter}{digit}",
                "beam": letter,
            }
        )

    lines_by_code: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in billing_rows:
        code = str(row.get("code") or "").strip().upper()
        if rack_match(code) is None:
            continue
        quantity = row.get("quantity")
        lines_by_code[code].append(
            {
                "client": str(row.get("client") or "").strip() or "Sin cliente",
                "sku": str(row.get("sku") or "").strip(),
                "description": str(row.get("description") or "").strip(),
                "quantity": float(quantity or 0),
            }
        )

    aisles: list[dict[str, Any]] = []
    occupied_slots: list[dict[str, Any]] = []
    for aisle_id in sorted(slots_by_aisle, key=lambda value: (len(value), value)):
        slots = slots_by_aisle[aisle_id]
        client_codes: dict[str, set[str]] = defaultdict(set)
        level_total: dict[str, int] = defaultdict(int)
        level_occupied: dict[str, int] = defaultdict(int)
        occupied_count = 0
        for slot in slots:
            level_total[slot["beam"]] += 1
            lines = lines_by_code.get(slot["code"])
            if not lines:
                continue
            occupied_count += 1
            level_occupied[slot["beam"]] += 1
            for line in lines:
                client_codes[line["client"]].add(slot["code"])
            occupied_slots.append(
                {
                    "code": slot["code"],
                    "aisleId": aisle_id,
                    "column": slot["column"],
                    "level": slot["level"],
                    "lines": lines,
                    "dominantClient": dominant_client(lines),
                    "multiSku": is_multi_sku(lines),
                }
            )
        location_count = len(slots)
        aisles.append(
            {
                "id": aisle_id,
                "locations": location_count,
                "occupied": occupied_count,
                "occupancyPct": occupancy_pct(occupied_count, location_count),
                "levels": [
                    {
                        "level": beam,
                        "locations": level_total[beam],
                        "occupied": level_occupied[beam],
                        "pct": occupancy_pct(level_occupied[beam], level_total[beam]),
                    }
                    for beam in sorted(level_total)
                ],
                "clients": [
                    {
                        "client": client,
                        "locations": len(codes),
                        "pct": occupancy_pct(len(codes), occupied_count),
                    }
                    for client, codes in sorted(
                        client_codes.items(),
                        key=lambda item: (-len(item[1]), item[0]),
                    )
                ],
            }
        )

    rack_count = sum(len(slots) for slots in slots_by_aisle.values())
    summary = warehouse_occupancy(rack_count, len(occupied_slots))
    return {
        "etlDate": etl_date,
        "occupiedCount": len(occupied_slots),
        "occupancyPct": summary["occupancyPct"],
        "freeCount": summary["freeCount"],
        "rackCount": summary["rackCount"],
        "multiSkuCount": multi_sku_count(occupied_slots),
        "clients": rank_clients(occupied_slots),
        "aisles": aisles,
        "slots": occupied_slots,
    }


def load_storage_occupancy(
    *,
    warehouse_id: int = WAREHOUSE_ID,
    eng: Engine | None = None,
) -> dict[str, Any]:
    db = eng or engine
    with db.connect() as conn:
        latest = conn.execute(_LATEST).scalar()
        name_rows = conn.execute(_CATALOG, {"warehouse_id": warehouse_id}).fetchall()
        billing = conn.execute(_BILLING).mappings().all()
    names = [str(row[0]) for row in name_rows if row[0]]
    rows = [
        {
            "code": row["code"],
            "client": row["client_shortname"],
            "sku": row["sku"],
            "description": row["product_name"],
            "quantity": row["quantity"],
        }
        for row in billing
    ]
    return build_occupancy_report(names, rows, _date_text(latest))


def _date_text(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if value is None:
        return None
    return str(value)
