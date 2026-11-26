"""Reglas de prioridad y flujo de Receiving."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from qct.modules.warehouse.domain.receiving import (
    GOODS_ASN,
    GOODS_RETURN,
    PRIORITY_P1,
    PRIORITY_PENDING,
    PRIORITY_URGENT,
    PRIORITY_VALIDATE,
    RECEIVING_FLOW,
    DashboardSource,
    build_receiving_dashboard,
    build_receiving_flow,
    goods_kind,
    measure_receiving,
)

_TODAY = date(2026, 11, 24)


def test_past_delivery_awaiting_putaway_is_urgent() -> None:
    measure = measure_receiving(
        status_name="Awaiting Putaway",
        estimated_delivery_at=_at(2026, 11, 20),
        status_updated_at=_at(2026, 11, 21),
        today=_TODAY,
    )
    assert measure.priority == PRIORITY_URGENT
    assert measure.tiempo_asn_dias == 3
    assert measure.dias == 4
    assert measure.dias_tipo == "espera"


def test_past_delivery_with_another_status_is_p1() -> None:
    measure = measure_receiving(
        status_name="Awaiting Delivery",
        estimated_delivery_at=_at(2026, 11, 22),
        status_updated_at=_at(2026, 11, 18),
        today=_TODAY,
    )
    assert measure.priority == PRIORITY_P1
    assert measure.dias == 2
    assert measure.dias_tipo == "espera"


def test_future_delivery_is_pending_arrive() -> None:
    measure = measure_receiving(
        status_name="Shipped",
        estimated_delivery_at=_at(2026, 11, 28),
        status_updated_at=_at(2026, 11, 23),
        today=_TODAY,
    )
    assert measure.priority == PRIORITY_PENDING
    assert measure.dias == 4
    assert measure.dias_tipo == "faltan"


def test_future_delivery_awaiting_putaway_is_validate() -> None:
    measure = measure_receiving(
        status_name="AWAITINGPUTAWAY",
        estimated_delivery_at=_at(2026, 11, 26),
        status_updated_at=_at(2026, 11, 24),
        today=_TODAY,
    )
    assert measure.priority == PRIORITY_VALIDATE
    assert measure.dias == 2
    assert measure.tiempo_asn_dias == 0


def test_missing_delivery_stays_visible_as_p1() -> None:
    measure = measure_receiving(
        status_name="New",
        estimated_delivery_at=None,
        status_updated_at=_at(2026, 11, 23),
        today=_TODAY,
    )
    assert measure.priority == PRIORITY_P1
    assert measure.tiempo_asn_dias == 1
    assert measure.dias == 1


def test_flow_keeps_every_known_status_and_an_unknown_one() -> None:
    cards = build_receiving_flow(
        [
            ("Late", 11, 1, Decimal("2"), measure_receiving(
                status_name="Late",
                estimated_delivery_at=_at(2026, 11, 1),
                status_updated_at=_at(2026, 11, 2),
                today=_TODAY,
            )),
            ("Customs", 11, 2, Decimal("1"), measure_receiving(
                status_name="Customs",
                estimated_delivery_at=_at(2026, 11, 30),
                status_updated_at=_at(2026, 11, 20),
                today=_TODAY,
            )),
        ]
    )
    keys = [card.status_key for card in cards]
    assert keys[: len(RECEIVING_FLOW)] == [item[0] for item in RECEIVING_FLOW]
    assert keys[-1] == "CUSTOMS"
    late = next(card for card in cards if card.status_key == "LATE")
    assert late.asn_count == 1
    empty = next(card for card in cards if card.status_key == "NEW")
    assert empty.asn_count == 0
    assert empty.line_count == 0


def test_return_po_and_landers_without_a_digit_are_returns() -> None:
    assert goods_kind("PO-RETURN-14", "ACME") == GOODS_RETURN
    assert goods_kind("RETORNOS 3", "ACME") == GOODS_RETURN
    assert goods_kind("18-440", "LANDERS") == GOODS_ASN
    assert goods_kind("L-440", "LANDERS") == GOODS_RETURN
    assert goods_kind("PO-18", "ACME") == GOODS_ASN


def test_dashboard_counts_dock_hours_and_caps_the_lists() -> None:
    lines = [
        _source(1, "Awaiting Putaway", "PO-RETURN-1", _at(2026, 11, 20), _at(2026, 11, 1), hour=8, units=Decimal("4")),
        _source(2, "Shipped", "PO-20", _at(2026, 11, 24), _at(2026, 11, 23), hour=8, booked_hour=9, units=Decimal("5")),
        _source(3, "Awaiting Delivery", "PO-3", _at(2026, 11, 22), _at(2026, 11, 2)),
        _source(20, "Shipped", "PO-NIGHT", _at(2026, 11, 26), _at(2026, 11, 20), hour=3),
        _source(21, "Shipped", "PO-YDAY", _at(2026, 11, 26), _miami(23, 10)),
    ]
    lines.extend(
        _source(asn_id, "New", f"PO-{asn_id}", _at(2026, 11, 10), _at(2026, 11, asn_id))
        for asn_id in range(4, 14)
    )
    board = build_receiving_dashboard(lines, _TODAY)
    assert board.open_receipts == 15
    assert board.returns == 1
    assert board.return_purchase_orders == 1
    assert board.expected_today == 1
    assert board.expected_units == Decimal("5")
    assert board.urgent == 1
    eight = next(item for item in board.hours if item.hour == 8)
    assert eight.expected == 2
    nine = next(item for item in board.hours if item.hour == 9)
    assert nine.booked == 1
    assert all(item.hour >= 7 for item in board.hours)
    assert sum(item.expected for item in board.hours) == 2
    assert len(board.waiting) == 8
    assert board.waiting[0].asn_id == 1
    assert [row.asn_id for row in board.putaway] == [1]
    assert all(item.asn_count > 0 for item in board.statuses)


def _source(
    asn_id: int,
    status_name: str,
    po_reference: str,
    delivery: datetime,
    updated: datetime,
    *,
    hour: int | None = None,
    booked_hour: int | None = None,
    units: Decimal | None = None,
    client: str = "ACME",
) -> DashboardSource:
    return DashboardSource(
        client_id=11,
        client_short_name=client,
        asn_id=asn_id,
        po_reference=po_reference,
        status_name=status_name,
        status_updated_at=updated,
        estimated_delivery_at=delivery,
        estimated_time_to_dock_at=None if hour is None else _miami(24, hour),
        warehouse_booked_at=None if booked_hour is None else _miami(24, booked_hour),
        quantity_expected=units,
        measure=measure_receiving(
            status_name=status_name,
            estimated_delivery_at=delivery,
            status_updated_at=updated,
            today=_TODAY,
        ),
    )


def _miami(day: int, hour: int) -> datetime:
    return datetime(2026, 11, day, hour, tzinfo=ZoneInfo("America/New_York"))


def _at(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, 15, tzinfo=timezone.utc)
