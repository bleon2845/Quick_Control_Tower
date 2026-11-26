"""Contrato HTTP de los ASN abiertos y de Receiving."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel

from qct.modules.warehouse.application.dto import OpenAsnLineView
from qct.modules.warehouse.application.queries.get_receiving_board import ReceivingBoard, ReceivingReportRow
from qct.modules.warehouse.domain.receiving import (
    WAREHOUSE_TIMEZONE,
    DashboardTableRow,
    ReceivingDashboard,
    goods_kind,
    is_expected_on,
)


class OpenAsnLineOut(BaseModel):
    client_id: int
    asn_id: int
    asn_item_id: int
    status_name: str
    po_reference: str | None
    sku: str | None
    quantity_expected: str | None
    quantity_received: str | None
    expected_delivery_at: datetime | None
    extracted_at: datetime

    @classmethod
    def from_view(cls, view: OpenAsnLineView) -> OpenAsnLineOut:
        return cls(
            client_id=view.client_id,
            asn_id=view.asn_id,
            asn_item_id=view.asn_item_id,
            status_name=view.status_name,
            po_reference=view.po_reference,
            sku=view.sku,
            quantity_expected=None if view.quantity_expected is None else str(view.quantity_expected),
            quantity_received=None if view.quantity_received is None else str(view.quantity_received),
            expected_delivery_at=view.expected_delivery_at,
            extracted_at=view.extracted_at,
        )


class ReceivingPriorityOut(BaseModel):
    urgent: int
    p1: int
    pending: int
    validate: int


class ReceivingCardOut(BaseModel):
    status_key: str
    label: str
    accent: str
    asn_count: int
    line_count: int
    units: str
    average_tiempo_dias: int | None
    priorities: ReceivingPriorityOut


class ReceivingRowOut(BaseModel):
    client_id: int
    client_short_name: str | None
    asn_id: int
    asn_item_id: int
    po_reference: str | None
    supplier: str | None
    product_supplier: str | None
    estimated_delivery: datetime | None
    goods_in_type: str | None
    quantity: str | None
    status_name: str
    status_updated_at: datetime | None
    status_updated_by: str | None
    warehouse_id: int | None
    sku: str | None
    product_name: str | None
    ean: str | None
    upc: str | None
    quantity_expected: str | None
    quantity_received: str | None
    quantity_booked: str | None
    on_order: str | None
    sscc_number: str | None
    tiempo_asn_dias: int | None
    priority: str
    dias: int | None
    dias_tipo: str | None
    highlight_priority: str
    goods_kind: str
    expected_today: bool


class ReceivingBoardOut(BaseModel):
    measured_on: date
    timezone: str
    cards: list[ReceivingCardOut]
    rows: list[ReceivingRowOut]

    @classmethod
    def from_board(cls, board: ReceivingBoard) -> ReceivingBoardOut:
        return cls(
            measured_on=board.measured_on,
            timezone=str(WAREHOUSE_TIMEZONE),
            cards=[
                ReceivingCardOut(
                    status_key=card.status_key,
                    label=card.label,
                    accent=card.accent,
                    asn_count=card.asn_count,
                    line_count=card.line_count,
                    units=_decimal_text(card.units),
                    average_tiempo_dias=card.average_tiempo_dias,
                    priorities=ReceivingPriorityOut(
                        urgent=card.priorities.urgent,
                        p1=card.priorities.p1,
                        pending=card.priorities.pending,
                        validate=card.priorities.validate,
                    ),
                )
                for card in board.cards
            ],
            rows=[_row(item, board.measured_on) for item in board.rows],
        )


class DockHourOut(BaseModel):
    hour: int
    expected: int
    booked: int


class StatusSliceOut(BaseModel):
    status_key: str
    label: str
    asn_count: int
    tone: str


class DashboardTableRowOut(BaseModel):
    asn_id: int
    client_short_name: str | None
    priority: str
    status_name: str
    waiting_days: int | None


class ReceivingDashboardOut(BaseModel):
    measured_on: date
    timezone: str
    open_receipts: int
    open_lines: int
    urgent: int
    returns: int
    return_purchase_orders: int
    expected_today: int
    expected_units: str
    asn_count: int
    statuses: list[StatusSliceOut]
    hours: list[DockHourOut]
    waiting: list[DashboardTableRowOut]
    putaway: list[DashboardTableRowOut]

    @classmethod
    def from_dashboard(cls, board: ReceivingDashboard) -> ReceivingDashboardOut:
        return cls(
            measured_on=board.measured_on,
            timezone=str(WAREHOUSE_TIMEZONE),
            open_receipts=board.open_receipts,
            open_lines=board.open_lines,
            urgent=board.urgent,
            returns=board.returns,
            return_purchase_orders=board.return_purchase_orders,
            expected_today=board.expected_today,
            expected_units=str(board.expected_units),
            asn_count=board.asn_count,
            statuses=[
                StatusSliceOut(
                    status_key=item.status_key,
                    label=item.label,
                    asn_count=item.asn_count,
                    tone=item.tone,
                )
                for item in board.statuses
            ],
            hours=[DockHourOut(hour=item.hour, expected=item.expected, booked=item.booked) for item in board.hours],
            waiting=[_table_row(item) for item in board.waiting],
            putaway=[_table_row(item) for item in board.putaway],
        )


def _table_row(item: DashboardTableRow) -> DashboardTableRowOut:
    return DashboardTableRowOut(
        asn_id=item.asn_id,
        client_short_name=item.client_short_name,
        priority=item.priority,
        status_name=item.status_name,
        waiting_days=item.waiting_days,
    )


def _row(item: ReceivingReportRow, today: date) -> ReceivingRowOut:
    source = item.source
    measure = item.measure
    return ReceivingRowOut(
        client_id=source.client_id,
        client_short_name=source.client_short_name,
        asn_id=source.asn_id,
        asn_item_id=source.asn_item_id,
        po_reference=source.po_reference,
        supplier=source.supplier,
        product_supplier=source.product_supplier,
        estimated_delivery=source.expected_delivery_at,
        goods_in_type=source.goods_in_type,
        quantity=_decimal_text(source.quantity),
        status_name=source.status_name,
        status_updated_at=source.status_updated_at,
        status_updated_by=source.status_updated_by,
        warehouse_id=source.warehouse_id,
        sku=source.sku,
        product_name=source.product_name,
        ean=source.ean,
        upc=source.upc,
        quantity_expected=_decimal_text(source.quantity_expected),
        quantity_received=_decimal_text(source.quantity_received),
        quantity_booked=_decimal_text(source.quantity_booked),
        on_order=_decimal_text(source.on_order),
        sscc_number=source.sscc_number,
        tiempo_asn_dias=measure.tiempo_asn_dias,
        priority=measure.priority,
        dias=measure.dias,
        dias_tipo=measure.dias_tipo,
        highlight_priority=measure.highlight_priority,
        goods_kind=goods_kind(source.po_reference, source.client_short_name),
        expected_today=is_expected_on(source.expected_delivery_at, today),
    )


def _decimal_text(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return str(value)
