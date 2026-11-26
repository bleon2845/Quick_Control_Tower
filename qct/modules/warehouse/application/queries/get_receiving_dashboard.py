"""Arma el tablero de Receiving. Las cifras salen del dominio."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from qct.modules.warehouse.application.ports import ReceivingReadModel
from qct.modules.warehouse.domain.receiving import (
    DashboardSource,
    ReceivingDashboard,
    build_receiving_dashboard,
    measure_receiving,
    warehouse_today,
)
from qct.shared.ports import UnitOfWork


@dataclass(frozen=True, slots=True)
class GetReceivingDashboard:
    client_id: int | None
    limit: int
    today: date | None = None


class GetReceivingDashboardHandler:
    def __init__(self, uow: UnitOfWork, read_model: ReceivingReadModel) -> None:
        self._uow = uow
        self._read_model = read_model

    def __call__(self, query: GetReceivingDashboard) -> ReceivingDashboard:
        limit = min(max(query.limit, 1), 2000)
        today = query.today or warehouse_today()
        with self._uow:
            sources = tuple(self._read_model.list_receiving_lines(query.client_id, limit))
        lines = [
            DashboardSource(
                client_id=source.client_id,
                client_short_name=source.client_short_name,
                asn_id=source.asn_id,
                po_reference=source.po_reference,
                status_name=source.status_name,
                status_updated_at=source.status_updated_at,
                estimated_delivery_at=source.expected_delivery_at,
                estimated_time_to_dock_at=source.estimated_time_to_dock_at,
                warehouse_booked_at=source.warehouse_booked_at,
                quantity_expected=source.quantity_expected,
                measure=measure_receiving(
                    status_name=source.status_name,
                    estimated_delivery_at=source.expected_delivery_at,
                    status_updated_at=source.status_updated_at,
                    today=today,
                ),
            )
            for source in sources
        ]
        return build_receiving_dashboard(lines, today)
