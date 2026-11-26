"""Medición de ASN abiertos. La API no trae la fecha de creación."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from qct.modules.warehouse.domain.open_asn import compact_status

WAREHOUSE_TIMEZONE = ZoneInfo("America/New_York")

PRIORITY_URGENT = "Urgent"
PRIORITY_P1 = "P1"
PRIORITY_PENDING = "Pending Arrive"
PRIORITY_VALIDATE = "Validate"

DIAS_ESPERA = "espera"
DIAS_FALTAN = "faltan"

# Orden fijo del flujo. Un estado fuera de esta lista se agrega al final.
RECEIVING_FLOW = (
    ("NEW", "New", "yellow"),
    ("AWAITINGAPPROVAL", "Awaiting Approval", "yellow"),
    ("AWAITINGDELIVERY", "Awaiting Delivery", "yellow"),
    ("SHIPPED", "Shipped", "yellow"),
    ("DELIVERED", "Delivered", "green"),
    ("LATE", "Late", "red"),
    ("AWAITINGPUTAWAY", "Awaiting Putaway", "yellow"),
)

_AWAITING_PUTAWAY = "AWAITINGPUTAWAY"


@dataclass(frozen=True, slots=True)
class ReceivingMeasure:
    priority: str
    tiempo_asn_dias: int | None
    dias: int | None
    dias_tipo: str | None
    highlight_priority: str


@dataclass(frozen=True, slots=True)
class ReceivingPriorityCounts:
    urgent: int
    p1: int
    pending: int
    validate: int


@dataclass(frozen=True, slots=True)
class ReceivingFlowCard:
    status_key: str
    label: str
    accent: str
    asn_count: int
    line_count: int
    units: Decimal
    average_tiempo_dias: int | None
    priorities: ReceivingPriorityCounts


def warehouse_today(moment: datetime | None = None) -> date:
    """Día operativo del almacén. Los relojes del servidor no definen la fecha."""
    current = moment or datetime.now(WAREHOUSE_TIMEZONE)
    if current.tzinfo is None:
        current = current.replace(tzinfo=WAREHOUSE_TIMEZONE)
    return current.astimezone(WAREHOUSE_TIMEZONE).date()


def measure_receiving(
    *,
    status_name: str | None,
    estimated_delivery_at: datetime | None,
    status_updated_at: datetime | None,
    today: date,
) -> ReceivingMeasure:
    """Clasifica un ASN abierto con la entrega estimada y el último cambio de estado."""
    tiempo = _elapsed_days(status_updated_at, today)
    delivery = _as_date(estimated_delivery_at)
    putaway = compact_status(status_name or "") == _AWAITING_PUTAWAY
    if delivery is None:
        return ReceivingMeasure(PRIORITY_P1, tiempo, tiempo, DIAS_ESPERA if tiempo is not None else None, "p1")
    if delivery < today:
        priority = PRIORITY_URGENT if putaway else PRIORITY_P1
        highlight = "urgent" if putaway else "p1"
        return ReceivingMeasure(priority, tiempo, (today - delivery).days, DIAS_ESPERA, highlight)
    priority = PRIORITY_VALIDATE if putaway else PRIORITY_PENDING
    highlight = "validate" if putaway else "pending"
    return ReceivingMeasure(priority, tiempo, (delivery - today).days, DIAS_FALTAN, highlight)


def build_receiving_flow(
    rows: list[tuple[str | None, int, int, Decimal | None, ReceivingMeasure]],
) -> tuple[ReceivingFlowCard, ...]:
    """Una tarjeta por estado conocido, aunque no tenga ASN, y al final los estados nuevos."""
    grouped: dict[str, list[tuple[int, int, Decimal | None, ReceivingMeasure]]] = {}
    for status_name, client_id, asn_id, units, measure in rows:
        key = compact_status(status_name or "") or "UNKNOWN"
        grouped.setdefault(key, []).append((client_id, asn_id, units, measure))

    known = {key for key, _label, _accent in RECEIVING_FLOW}
    ordered = [key for key, _label, _accent in RECEIVING_FLOW]
    ordered.extend(sorted(key for key in grouped if key not in known))
    labels = {key: label for key, label, _accent in RECEIVING_FLOW}
    accents = {key: accent for key, _label, accent in RECEIVING_FLOW}
    return tuple(_card(key, labels.get(key, key), accents.get(key, "yellow"), grouped.get(key, [])) for key in ordered)


def _card(
    key: str,
    label: str,
    accent: str,
    rows: list[tuple[int, int, Decimal | None, ReceivingMeasure]],
) -> ReceivingFlowCard:
    asns = {(client_id, asn_id) for client_id, asn_id, _units, _measure in rows}
    units = sum((units or Decimal("0") for _client, _asn, units, _measure in rows), Decimal("0"))
    tiempos = [item[3].tiempo_asn_dias for item in rows if item[3].tiempo_asn_dias is not None]
    priorities = ReceivingPriorityCounts(
        urgent=_priority_asns(rows, PRIORITY_URGENT),
        p1=_priority_asns(rows, PRIORITY_P1),
        pending=_priority_asns(rows, PRIORITY_PENDING),
        validate=_priority_asns(rows, PRIORITY_VALIDATE),
    )
    average = round(sum(tiempos) / len(tiempos)) if tiempos else None
    return ReceivingFlowCard(key, label, accent, len(asns), len(rows), units, average, priorities)


def _priority_asns(rows: list[tuple[int, int, Decimal | None, ReceivingMeasure]], priority: str) -> int:
    return len({(client_id, asn_id) for client_id, asn_id, _units, measure in rows if measure.priority == priority})


def _elapsed_days(moment: datetime | None, today: date) -> int | None:
    started = _as_date(moment)
    if started is None:
        return None
    return max((today - started).days, 0)


def _as_date(moment: datetime | None) -> date | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=WAREHOUSE_TIMEZONE)
    return moment.astimezone(WAREHOUSE_TIMEZONE).date()


GOODS_ASN = "asn"
GOODS_RETURN = "return"
DOCK_FIRST_HOUR = 7
DOCK_LAST_HOUR = 17
DASHBOARD_ROW_CAP = 8

_STATUS_TONE = {
    "NEW": "info",
    "AWAITINGAPPROVAL": "warn",
    "AWAITINGDELIVERY": "y",
    "SHIPPED": "compare",
    "DELIVERED": "pos",
    "LATE": "neg",
    "AWAITINGPUTAWAY": "warn",
}


@dataclass(frozen=True, slots=True)
class DashboardSource:
    """Línea ya medida, lista para armar el tablero."""

    client_id: int
    client_short_name: str | None
    asn_id: int
    po_reference: str | None
    status_name: str
    status_updated_at: datetime | None
    estimated_delivery_at: datetime | None
    estimated_time_to_dock_at: datetime | None
    warehouse_booked_at: datetime | None
    quantity_expected: Decimal | None
    measure: ReceivingMeasure


@dataclass(frozen=True, slots=True)
class StatusSlice:
    status_key: str
    label: str
    asn_count: int
    tone: str


@dataclass(frozen=True, slots=True)
class DockHour:
    hour: int
    expected: int
    booked: int


@dataclass(frozen=True, slots=True)
class DashboardTableRow:
    asn_id: int
    client_short_name: str | None
    priority: str
    status_name: str
    waiting_days: int | None


@dataclass(frozen=True, slots=True)
class ReceivingDashboard:
    measured_on: date
    open_receipts: int
    open_lines: int
    urgent: int
    returns: int
    return_purchase_orders: int
    expected_today: int
    expected_units: Decimal
    asn_count: int
    statuses: tuple[StatusSlice, ...]
    hours: tuple[DockHour, ...]
    waiting: tuple[DashboardTableRow, ...]
    putaway: tuple[DashboardTableRow, ...]


def goods_kind(po_reference: str | None, client_short_name: str | None) -> str:
    """Return si la PO lo dice, o si LANDERS trae una PO que no empieza por dígito."""
    text = (po_reference or "").strip()
    folded = text.upper()
    if "RETURN" in folded or "RETORNOS" in folded:
        return GOODS_RETURN
    client = (client_short_name or "").strip().upper()
    if client == "LANDERS" and (not text or not text[0].isdigit()):
        return GOODS_RETURN
    return GOODS_ASN


def is_expected_on(moment: datetime | None, today: date) -> bool:
    return _as_date(moment) == today


def build_receiving_dashboard(lines: list[DashboardSource], today: date) -> ReceivingDashboard:
    """Cifras, distribución, muelle y las dos listas cortas. Sin corte anterior."""
    open_ids = {(line.client_id, line.asn_id) for line in lines}
    urgent_ids = {(line.client_id, line.asn_id) for line in lines if line.measure.priority == PRIORITY_URGENT}
    return_lines = [line for line in lines if goods_kind(line.po_reference, line.client_short_name) == GOODS_RETURN]
    return_ids = {(line.client_id, line.asn_id) for line in return_lines}
    return_orders = {line.po_reference.strip() for line in return_lines if line.po_reference and line.po_reference.strip()}
    expected_lines = [line for line in lines if is_expected_on(line.estimated_delivery_at, today)]
    expected_ids = {(line.client_id, line.asn_id) for line in expected_lines}
    expected_units = sum((line.quantity_expected or Decimal("0") for line in expected_lines), Decimal("0"))
    cards = build_receiving_flow(
        [
            (line.status_name, line.client_id, line.asn_id, line.quantity_expected, line.measure)
            for line in lines
        ]
    )
    statuses = tuple(
        StatusSlice(card.status_key, card.label, card.asn_count, _STATUS_TONE.get(card.status_key, "info"))
        for card in cards
        if card.asn_count > 0
    )
    return ReceivingDashboard(
        measured_on=today,
        open_receipts=len(open_ids),
        open_lines=len(lines),
        urgent=len(urgent_ids),
        returns=len(return_ids),
        return_purchase_orders=len(return_orders),
        expected_today=len(expected_ids),
        expected_units=expected_units,
        asn_count=len(open_ids - return_ids),
        statuses=statuses,
        hours=_dock_hours(lines, today),
        waiting=_short_rows(lines, _needs_action),
        putaway=_short_rows(lines, _needs_putaway),
    )


def _dock_hours(lines: list[DashboardSource], today: date) -> tuple[DockHour, ...]:
    expected: dict[int, set[tuple[int, int]]] = {hour: set() for hour in range(DOCK_FIRST_HOUR, DOCK_LAST_HOUR + 1)}
    booked: dict[int, set[tuple[int, int]]] = {hour: set() for hour in range(DOCK_FIRST_HOUR, DOCK_LAST_HOUR + 1)}
    for line in lines:
        identity = (line.client_id, line.asn_id)
        expected_hour = _dock_hour(line.estimated_time_to_dock_at, today)
        booked_hour = _dock_hour(line.warehouse_booked_at, today)
        if expected_hour is not None:
            expected[expected_hour].add(identity)
        if booked_hour is not None:
            booked[booked_hour].add(identity)
    return tuple(
        DockHour(hour, len(expected[hour]), len(booked[hour]))
        for hour in range(DOCK_FIRST_HOUR, DOCK_LAST_HOUR + 1)
    )


def _dock_hour(moment: datetime | None, today: date) -> int | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=WAREHOUSE_TIMEZONE)
    local = moment.astimezone(WAREHOUSE_TIMEZONE)
    if local.date() != today or local.hour < DOCK_FIRST_HOUR or local.hour > DOCK_LAST_HOUR:
        return None
    return local.hour


def _needs_action(line: DashboardSource) -> bool:
    return line.measure.priority in {PRIORITY_URGENT, PRIORITY_P1}


def _needs_putaway(line: DashboardSource) -> bool:
    return compact_status(line.status_name) == _AWAITING_PUTAWAY or line.measure.priority == PRIORITY_VALIDATE


def _short_rows(lines: list[DashboardSource], include) -> tuple[DashboardTableRow, ...]:
    chosen = sorted((line for line in lines if include(line)), key=_oldest_first)
    seen: set[tuple[int, int]] = set()
    rows: list[DashboardTableRow] = []
    for line in chosen:
        identity = (line.client_id, line.asn_id)
        if identity in seen:
            continue
        seen.add(identity)
        rows.append(
            DashboardTableRow(
                asn_id=line.asn_id,
                client_short_name=line.client_short_name,
                priority=line.measure.priority,
                status_name=line.status_name,
                waiting_days=line.measure.tiempo_asn_dias,
            )
        )
        if len(rows) == DASHBOARD_ROW_CAP:
            break
    return tuple(rows)


def _oldest_first(line: DashboardSource) -> tuple:
    moment = line.status_updated_at
    if moment is None:
        return (1, datetime.max.replace(tzinfo=WAREHOUSE_TIMEZONE), line.asn_id)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=WAREHOUSE_TIMEZONE)
    return (0, moment.astimezone(WAREHOUSE_TIMEZONE), line.asn_id)
