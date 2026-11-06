"""Persistencia del tamaño de contenedor y de la ejecución."""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from services.database import engine

AUTOMATION_NAME = "container_size"
DUPLICATE = "duplicate"
ERROR = "error"


class DuplicateContainerSize(Exception):
    """El archivo ya fue procesado (misma huella SHA-256)."""


@dataclass(frozen=True)
class ContainerSizeRecord:
    source_sha256: str
    source_name: str
    container_size: str | None
    confidence: float
    review_status: str
    origin_port: str | None = None
    origin_city: str | None = None
    origin_country: str | None = None
    destination_port: str | None = None
    destination_city: str | None = None
    destination_country: str | None = None
    package_count: int | None = None
    package_type: str | None = None


# Columnas agregadas por scripts/103_automation_container_details.sql.
DETAIL_COLUMNS = (
    "origin_port",
    "origin_city",
    "origin_country",
    "destination_port",
    "destination_city",
    "destination_country",
    "package_count",
    "package_type",
)


@dataclass(frozen=True)
class NewRun:
    status: str
    source_name: str
    output: dict[str, Any]
    error_message: str | None
    duration_ms: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: Decimal | None
    triggered_by: str


class PostgresContainerSizeStore:
    def __init__(self, begin: Any = None) -> None:
        self._begin = begin or engine.begin

    def find_by_hash(self, source_sha256: str) -> ContainerSizeRecord | None:
        statement = text(
            """
            SELECT source_sha256, source_name, container_size, confidence, review_status,
                   origin_port, origin_city, origin_country,
                   destination_port, destination_city, destination_country,
                   package_count, package_type
            FROM automation_container_size
            WHERE source_sha256 = :source_sha256
            """
        )
        with self._begin() as conn:
            row = conn.execute(statement, {"source_sha256": source_sha256}).mappings().first()
        if row is None:
            return None
        return ContainerSizeRecord(
            source_sha256=str(row["source_sha256"]),
            source_name=str(row["source_name"]),
            container_size=row["container_size"],
            confidence=float(row["confidence"]),
            review_status=str(row["review_status"]),
            **{name: row[name] for name in DETAIL_COLUMNS},
        )

    def insert(self, record: ContainerSizeRecord, run: NewRun) -> int:
        try:
            with self._begin() as conn:
                run_id = _insert_run(conn, run)
                conn.execute(
                    text(
                        """
                        INSERT INTO automation_container_size (
                            run_id,
                            source_sha256,
                            source_name,
                            container_size,
                            confidence,
                            review_status,
                            origin_port,
                            origin_city,
                            origin_country,
                            destination_port,
                            destination_city,
                            destination_country,
                            package_count,
                            package_type
                        )
                        VALUES (
                            :run_id,
                            :source_sha256,
                            :source_name,
                            :container_size,
                            :confidence,
                            :review_status,
                            :origin_port,
                            :origin_city,
                            :origin_country,
                            :destination_port,
                            :destination_city,
                            :destination_country,
                            :package_count,
                            :package_type
                        )
                        """
                    ),
                    {
                        "run_id": run_id,
                        "source_sha256": record.source_sha256,
                        "source_name": record.source_name,
                        "container_size": record.container_size,
                        "confidence": record.confidence,
                        "review_status": record.review_status,
                        **{name: getattr(record, name) for name in DETAIL_COLUMNS},
                    },
                )
                return run_id
        except IntegrityError as error:
            if _is_unique_violation(error):
                raise DuplicateContainerSize(record.source_sha256) from error
            raise

    def insert_run(self, run: NewRun) -> int:
        with self._begin() as conn:
            return _insert_run(conn, run)


def _insert_run(conn: Any, run: NewRun) -> int:
    result = conn.execute(
        text(
            """
            INSERT INTO automation_run (
                automation,
                finished_at,
                status,
                input_ref,
                output_json,
                error_message,
                duration_ms,
                input_tokens,
                output_tokens,
                estimated_cost_usd,
                triggered_by
            )
            VALUES (
                :automation,
                now(),
                :status,
                :input_ref,
                CAST(:output_json AS jsonb),
                :error_message,
                :duration_ms,
                :input_tokens,
                :output_tokens,
                :estimated_cost_usd,
                :triggered_by
            )
            RETURNING id
            """
        ),
        {
            "automation": AUTOMATION_NAME,
            "status": run.status,
            "input_ref": run.source_name,
            "output_json": json.dumps(run.output),
            "error_message": run.error_message,
            "duration_ms": run.duration_ms,
            "input_tokens": run.input_tokens,
            "output_tokens": run.output_tokens,
            "estimated_cost_usd": run.estimated_cost_usd,
            "triggered_by": run.triggered_by,
        },
    )
    return int(result.scalar_one())


def _is_unique_violation(error: IntegrityError) -> bool:
    orig = getattr(error, "orig", None)
    if getattr(orig, "pgcode", None) == "23505":
        return True
    return "unique" in str(error).lower()
