"""Arma el flujo y el reporte de Receiving. La medición vive en el dominio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from qct.modules.warehouse.application.dto import ReceivingSourceLine
from qct.modules.warehouse.application.ports import ReceivingReadModel
from qct.modules.warehouse.domain.receiving import (
    ReceivingFlowCard,
    ReceivingMeasure,
    build_receiving_flow,
    measure_receiving,
    warehouse_today,
)
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class GetReceivingBoard:
    client_id: int | None
    limit: int
    today: date | None = None


@dataclass(frozen=True, slots=True)
class ReceivingReportRow:
    source: ReceivingSourceLine
    measure: ReceivingMeasure


@dataclass(frozen=True, slots=True)
class ReceivingBoard:
    measured_on: date
    cards: tuple[ReceivingFlowCard, ...]
    rows: tuple[ReceivingReportRow, ...]


class GetReceivingBoardHandler:
    def __init__(self, uow: UnitOfWork, read_model: ReceivingReadModel) -> None:
        self._uow = uow
        self._read_model = read_model

    def __call__(self, query: GetReceivingBoard) -> ReceivingBoard:
        limit = min(max(query.limit, 1), 2000)
        today = query.today or warehouse_today()
        with self._uow:
            sources = tuple(self._read_model.list_receiving_lines(query.client_id, limit))
        rows = tuple(ReceivingReportRow(source, _measure(source, today)) for source in sources)
        cards = build_receiving_flow(
            [
                (
                    row.source.status_name,
                    row.source.client_id,
                    row.source.asn_id,
                    row.source.quantity_expected,
                    row.measure,
                )
                for row in rows
            ]
        )
        return ReceivingBoard(today, cards, rows)


def _measure(source: ReceivingSourceLine, today: date) -> ReceivingMeasure:
    return measure_receiving(
        status_name=source.status_name,
        estimated_delivery_at=source.expected_delivery_at,
        status_updated_at=source.status_updated_at,
        today=today,
    )

