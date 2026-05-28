"""Persistencia PostgreSQL para Inventory (modo online)."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import text

from services.database import engine
from services.etl.schema_bootstrap import ensure_inventory_schema


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _schema_ready() -> None:
    ensure_inventory_schema(engine)


def ensure_online_inventory_schema() -> None:
    """API pública para asegurar DDL de Inventory online."""
    _schema_ready()


def save_inventory_snapshot(
    df_inventory: pd.DataFrame,
    *,
    source_filename: str,
    file_hash: str,
) -> int:
    """Guarda snapshot completo del archivo cargado y devuelve ``inventory_upload_run.id``."""
    _schema_ready()
    rows = df_inventory.to_dict(orient="records")
    with engine.begin() as conn:
        upload_id = conn.execute(
            text(
                """
                INSERT INTO inventory_upload_run (
                    source_filename,
                    file_hash,
                    row_count
                )
                VALUES (:source_filename, :file_hash, :row_count)
                RETURNING id
                """
            ),
            {
                "source_filename": source_filename,
                "file_hash": file_hash,
                "row_count": len(rows),
            },
        ).scalar_one()

        if rows:
            payload = []
            for idx, item in enumerate(rows, start=1):
                payload.append(
                    {
                        "inventory_upload_id": upload_id,
                        "row_num": idx,
                        "location": str(item.get("LOCATION", "") or "").strip(),
                        "sku": str(item.get("SKU", "") or "").strip(),
                        "cases": _to_float(item.get("CASES")),
                        "units": _to_float(item.get("UNITS")),
                        "pallet_qty": _to_float(item.get("PALLET_QTY")),
                    }
                )
            conn.execute(
                text(
                    """
                    INSERT INTO inventory_upload_row (
                        inventory_upload_id,
                        row_num,
                        location,
                        sku,
                        cases,
                        units,
                        pallet_qty
                    )
                    VALUES (
                        :inventory_upload_id,
                        :row_num,
                        :location,
                        :sku,
                        :cases,
                        :units,
                        :pallet_qty
                    )
                    """
                ),
                payload,
            )
    return int(upload_id)


def load_latest_inventory_snapshot() -> tuple[pd.DataFrame, dict[str, Any]] | None:
    """Devuelve el último snapshot de inventario (DataFrame + metadatos)."""
    _schema_ready()
    with engine.connect() as conn:
        run_row = conn.execute(
            text(
                """
                SELECT id, source_filename, file_hash, row_count, uploaded_at
                FROM inventory_upload_run
                ORDER BY uploaded_at DESC, id DESC
                LIMIT 1
                """
            )
        ).mappings().first()
        if not run_row:
            return None

        data_rows = conn.execute(
            text(
                """
                SELECT
                    location AS "LOCATION",
                    sku AS "SKU",
                    cases AS "CASES",
                    units AS "UNITS",
                    pallet_qty AS "PALLET_QTY"
                FROM inventory_upload_row
                WHERE inventory_upload_id = :upload_id
                ORDER BY row_num
                """
            ),
            {"upload_id": run_row["id"]},
        ).mappings().all()

    df = pd.DataFrame(data_rows)
    metadata = {
        "upload_id": int(run_row["id"]),
        "source_filename": run_row["source_filename"],
        "file_hash": run_row["file_hash"],
        "row_count": int(run_row["row_count"] or 0),
        "uploaded_at": run_row["uploaded_at"],
    }
    return df, metadata


def insert_scan_validation(
    *,
    inventory_upload_id: int | None,
    location: str,
    sku: str,
    cases: float,
    units: float,
    pallet_qty: float,
) -> None:
    """Registra validación exitosa de pistoleo."""
    _schema_ready()
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO inventory_scan_validation (
                    inventory_upload_id,
                    location,
                    sku,
                    cases,
                    units,
                    pallet_qty
                )
                VALUES (
                    :inventory_upload_id,
                    :location,
                    :sku,
                    :cases,
                    :units,
                    :pallet_qty
                )
                """
            ),
            {
                "inventory_upload_id": inventory_upload_id,
                "location": location,
                "sku": sku,
                "cases": _to_float(cases),
                "units": _to_float(units),
                "pallet_qty": _to_float(pallet_qty),
            },
        )
