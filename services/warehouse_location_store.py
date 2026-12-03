"""Persist the Mintsoft location catalog and summarize rack aisles for the 3D map."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from psycopg2.extras import execute_values
from sqlalchemy import text
from sqlalchemy.engine import Engine

from qct.modules.warehouse.api import rack_match
from qct.modules.warehouse.infrastructure.raw_store import RawStoreError
from services.database import engine
from services.etl.json_safe import dumps_jsonb
from services.warehouse_schema_requirements import (
    WAREHOUSE_LOCATION,
    require_warehouse_relations,
)

WAREHOUSE_ID = 3
_INSERT_SQL = """
INSERT INTO warehouse.location (
    warehouse_id, mintsoft_id, name, location_name, simple_location_name,
    location_type_id, pick_sequence, last_updated, last_updated_by, captured_at
)
VALUES %s
"""
_INSERT_COLUMNS = (
    "warehouse_id",
    "mintsoft_id",
    "name",
    "location_name",
    "simple_location_name",
    "location_type_id",
    "pick_sequence",
    "last_updated",
    "last_updated_by",
    "captured_at",
)

_RAW_UPSERT_SQL = text(
    """
    INSERT INTO raw.mintsoft_location (source, external_id, warehouse_id, payload)
    VALUES (
        'mintsoft',
        :external_id,
        :warehouse_id,
        CAST(:payload AS jsonb)
    )
    ON CONFLICT (source, external_id)
    DO UPDATE SET
        warehouse_id = EXCLUDED.warehouse_id,
        payload = EXCLUDED.payload,
        ingested_at = now()
    """
)


def summarize_rack_aisles(names: list[str]) -> list[dict[str, Any]]:
    """Group ``A-01-A1`` codes into aisles. Other names stay in the table only."""
    racks: dict[str, set[int]] = {}
    levels: dict[str, set[str]] = {}
    counts: dict[str, int] = {}
    for raw in names:
        parsed = rack_match(raw)
        if parsed is None:
            continue
        aisle_id, column, letter, digit = parsed
        level = f"{letter}{digit}"
        racks.setdefault(aisle_id, set()).add(column)
        levels.setdefault(aisle_id, set()).add(level)
        counts[aisle_id] = counts.get(aisle_id, 0) + 1

    aisles: list[dict[str, Any]] = []
    for aisle_id in sorted(racks, key=lambda value: (len(value), value)):
        rack_numbers = racks[aisle_id]
        aisles.append(
            {
                "id": aisle_id,
                "columns": max(rack_numbers),
                "levels": sorted(levels[aisle_id], key=_level_sort_key),
                "locationCount": counts[aisle_id],
            }
        )
    return aisles


def upsert_raw_mintsoft_location(
    rows: list[dict[str, Any]],
    *,
    warehouse_id: int,
    eng: Engine | None = None,
) -> int:
    """Guarda la última versión del payload en ``raw.mintsoft_location``. Falla si falla."""
    params_list: list[dict[str, Any]] = []
    for row in rows:
        mintsoft_id = _coerce_int(row.get("ID") if "ID" in row else row.get("Id"))
        if mintsoft_id is None:
            continue
        params_list.append(
            {
                # PK de warehouse.location es (warehouse_id, mintsoft_id): el ID se prefija con la bodega.
                "external_id": f"{warehouse_id}:{mintsoft_id}",
                "warehouse_id": warehouse_id,
                "payload": dumps_jsonb(dict(row)),
            }
        )
    if not params_list:
        return 0
    db = eng or engine
    try:
        with db.begin() as conn:
            conn.execute(_RAW_UPSERT_SQL, params_list)
    except Exception as exc:
        raise RawStoreError(
            f"raw.mintsoft_location: no se pudo guardar warehouse {warehouse_id}: {exc}"
        ) from exc
    return len(params_list)


def replace_warehouse_locations(
    rows: list[dict[str, Any]],
    *,
    warehouse_id: int = WAREHOUSE_ID,
    eng: Engine | None = None,
) -> dict[str, Any]:
    """Replace the stored catalog for one warehouse. Refuses an empty payload."""
    if not rows:
        raise RuntimeError(f"Mintsoft returned no locations for warehouse {warehouse_id}")

    captured_at = datetime.now(timezone.utc)
    records = _records(rows, warehouse_id=warehouse_id, captured_at=captured_at)
    if not records:
        raise RuntimeError(f"Mintsoft locations for warehouse {warehouse_id} had no ids")

    require_warehouse_relations(eng or engine, WAREHOUSE_LOCATION)
    upsert_raw_mintsoft_location(rows, warehouse_id=warehouse_id, eng=eng)

    db = eng or engine
    values = [tuple(record[column] for column in _INSERT_COLUMNS) for record in records]
    with db.begin() as conn:
        conn.execute(
            text("DELETE FROM warehouse.location WHERE warehouse_id = :warehouse_id"),
            {"warehouse_id": warehouse_id},
        )
        cursor = conn.connection.cursor()
        try:
            execute_values(cursor, _INSERT_SQL, values, page_size=1000)
        finally:
            cursor.close()

    names = [record["name"] for record in records]
    aisles = summarize_rack_aisles(names)
    return {
        "warehouseId": warehouse_id,
        "capturedAt": captured_at.isoformat(),
        "locationCount": len(records),
        "rackLocationCount": sum(aisle["locationCount"] for aisle in aisles),
        "aisles": aisles,
    }


def load_location_layout(
    *,
    warehouse_id: int = WAREHOUSE_ID,
    eng: Engine | None = None,
) -> dict[str, Any]:
    require_warehouse_relations(eng or engine, WAREHOUSE_LOCATION)
    db = eng or engine
    with db.connect() as conn:
        captured_at = conn.execute(
            text(
                """
                SELECT MAX(captured_at)
                FROM warehouse.location
                WHERE warehouse_id = :warehouse_id
                """
            ),
            {"warehouse_id": warehouse_id},
        ).scalar()
        name_rows = conn.execute(
            text(
                """
                SELECT name
                FROM warehouse.location
                WHERE warehouse_id = :warehouse_id
                ORDER BY name
                """
            ),
            {"warehouse_id": warehouse_id},
        ).fetchall()

    names = [str(row[0]) for row in name_rows if row[0]]
    aisles = summarize_rack_aisles(names)
    captured = captured_at
    if isinstance(captured, datetime) and captured.tzinfo is None:
        captured = captured.replace(tzinfo=timezone.utc)
    return {
        "warehouseId": warehouse_id,
        "capturedAt": captured.isoformat() if isinstance(captured, datetime) else None,
        "locationCount": len(names),
        "rackLocationCount": sum(aisle["locationCount"] for aisle in aisles),
        "aisles": aisles,
    }


def parse_mintsoft_time(value: Any) -> datetime | None:
    if value is None:
        return None
    text_value = str(value).strip()
    if not text_value:
        return None
    normalized = text_value.replace("Z", "+00:00")
    if "." in normalized:
        head, fraction = normalized.split(".", 1)
        digits = []
        rest: list[str] = []
        for char in fraction:
            if char.isdigit() and not rest:
                digits.append(char)
            else:
                rest.append(char)
        fraction_digits = "".join(digits)[:6]
        normalized = f"{head}.{fraction_digits}{''.join(rest)}" if fraction_digits else f"{head}{''.join(rest)}"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _records(
    rows: list[dict[str, Any]],
    *,
    warehouse_id: int,
    captured_at: datetime,
) -> list[dict[str, Any]]:
    by_id: dict[int, dict[str, Any]] = {}
    for row in rows:
        mintsoft_id = _coerce_int(row.get("ID") if "ID" in row else row.get("Id"))
        name = str(row.get("Name") or row.get("LocationName") or "").strip()
        if mintsoft_id is None or not name:
            continue
        by_id[mintsoft_id] = {
            "warehouse_id": warehouse_id,
            "mintsoft_id": mintsoft_id,
            "name": name,
            "location_name": _optional_text(row.get("LocationName")),
            "simple_location_name": _optional_text(row.get("SimpleLocationName")),
            "location_type_id": _coerce_int(row.get("LocationTypeId")),
            "pick_sequence": _coerce_int(row.get("PickSequence")),
            "last_updated": parse_mintsoft_time(row.get("LastUpdated")),
            "last_updated_by": _optional_text(row.get("LastUpdatedByUser")),
            "captured_at": captured_at,
        }
    return [by_id[key] for key in sorted(by_id)]


def _level_sort_key(level: str) -> tuple[str, int]:
    return level[0], int(level[1:])


def _coerce_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text_value = str(value).strip()
    return text_value or None
