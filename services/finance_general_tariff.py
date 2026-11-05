"""Tarifario general de Summary: tarifas del archivo y semanas de lunes a domingo."""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text

_CELL_REF = re.compile(r"^[A-Z]+[0-9]+$")
_HEADER_ITEMS = frozenset({"item", "concepto", "servicio", "service", "fee", "tarifa"})
_CARD_GROUPS = (
    ("RECEIVING", "Receiving"),
    ("INBOUND", "Inbound"),
    ("STORAGE", "Storage"),
    ("FULLFILMENT", "Fullfilment"),
)
_BOGOTA = ZoneInfo("America/Bogota")
_ACTIVITY_SQL = text(
    """
    SELECT a.document_sha256 AS document_sha256,
           max(c.container_size) AS container_size,
           max(c.package_count) AS package_count,
           min(m.booked_in_date) AS booked
    FROM automation_import_asn a
    JOIN mintsoft_asn_list m
      ON split_part(m.po_reference, '-', 1) = a.asn_number
    LEFT JOIN automation_container_size c
      ON c.source_sha256 = a.document_sha256
    WHERE upper(m.client_short_name) = upper(:client)
    GROUP BY a.document_sha256
    """
)
_ACTIVITY_ALL_SQL = text(
    """
    SELECT a.document_sha256 AS document_sha256,
           max(c.container_size) AS container_size,
           max(c.package_count) AS package_count,
           min(m.booked_in_date) AS booked
    FROM automation_import_asn a
    JOIN mintsoft_asn_list m
      ON split_part(m.po_reference, '-', 1) = a.asn_number
    LEFT JOIN automation_container_size c
      ON c.source_sha256 = a.document_sha256
    GROUP BY a.document_sha256
    """
)

_SELECT_SQL = text(
    """
    SELECT service, item_name, fee, sort_order
    FROM finance_general_tariff_item
    ORDER BY sort_order, id
    """
)
_DELETE_SQL = text("DELETE FROM finance_general_tariff_item")
_INSERT_SQL = text(
    """
    INSERT INTO finance_general_tariff_item (service, item_name, fee, sort_order)
    VALUES (:service, :item_name, :fee, :sort_order)
    """
)


class TariffFileError(ValueError):
    """El archivo no trae filas de servicio, concepto y tarifa."""


def weeks_overlapping_month(year: int, month: int) -> list[tuple[date, date]]:
    """Semanas de lunes a domingo que tocan el mes."""
    first = date(year, month, 1)
    if month == 12:
        last = date(year, 12, 31)
    else:
        last = date(year, month + 1, 1) - timedelta(days=1)
    start = first - timedelta(days=first.weekday())
    weeks: list[tuple[date, date]] = []
    while start <= last:
        end = start + timedelta(days=6)
        weeks.append((start, end))
        start = end + timedelta(days=1)
    return weeks


def week_label(start: date, end: date) -> str:
    """Etiqueta como en el tarifario: 09 - 01 A 09-07."""
    return f"{start.month:02d} - {start.day:02d} A {end.month:02d}-{end.day:02d}"


def parse_tariff_file(content: bytes, filename: str) -> list[dict[str, Any]]:
    name = filename.lower()
    if name.endswith(".csv") or name.endswith(".txt"):
        return _parse_csv(content)
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return _parse_workbook(content)
    raise TariffFileError("Use un archivo .xlsx o .csv con servicio, concepto y tarifa.")


def parse_taxes_workbook(path: Path) -> list[dict[str, Any]]:
    return parse_tariff_file(path.read_bytes(), path.name)


def replace_tariff(conn: Any, rows: list[dict[str, Any]]) -> int:
    if not rows:
        raise TariffFileError("El archivo no tiene tarifas.")
    conn.execute(_DELETE_SQL)
    conn.execute(_INSERT_SQL, rows)
    return len(rows)


def build_summary(
    conn: Any,
    *,
    year: int,
    month: int,
    client: str | None = None,
    seed_path: Path | None = None,
) -> dict[str, Any]:
    stored = list(conn.execute(_SELECT_SQL).mappings())
    if not stored and seed_path is not None and seed_path.is_file():
        replace_tariff(conn, parse_taxes_workbook(seed_path))
        stored = list(conn.execute(_SELECT_SQL).mappings())
    ranges = weeks_overlapping_month(year, month)
    weeks = [
        {"start": start.isoformat(), "end": end.isoformat(), "label": week_label(start, end)}
        for start, end in ranges
    ]
    items = [
        {
            "service": row["service"],
            "item": row["item_name"],
            "fee": float(row["fee"]),
            "weeks": [_empty_cell() for _ in ranges],
        }
        for row in stored
    ]
    chosen = (client or "").strip()
    apply_receiving(items, ranges, _activity_records(conn, chosen))
    cards = [_cards_for_week(items, index) for index in range(len(ranges))]
    return {
        "year": year,
        "month": month,
        "client": chosen or None,
        "weeks": weeks,
        "items": items,
        "cards": [
            {"label": week["label"], "lines": cards[index]}
            for index, week in enumerate(weeks)
        ],
    }


def _activity_records(conn: Any, client: str) -> list[Any]:
    """ASN + BL de importación. Si aún no existen esas tablas, el Summary queda en cero."""
    from sqlalchemy.exc import ProgrammingError

    try:
        rows = (
            conn.execute(_ACTIVITY_SQL, {"client": client}).mappings()
            if client
            else conn.execute(_ACTIVITY_ALL_SQL).mappings()
        )
        return list(rows)
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            return []
        raise


def booked_day(value: datetime) -> date:
    """Fecha de reserva en Colombia, la misma que muestra la tabla."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(_BOGOTA).date()


def apply_receiving(items: list[dict[str, Any]], ranges: list[tuple[date, date]], records: Any) -> None:
    """Cuenta un contenedor y sus cajas una vez por BL, en la semana del Booked Date."""
    box_index = _box_receiving_index(items)
    for record in records:
        booked = record["booked"]
        if booked is None:
            continue
        index = _week_index(booked_day(booked), ranges)
        if index is None:
            continue
        size = str(record["container_size"] or "").strip()
        container_index = _container_floor_index(items, size)
        if container_index is not None:
            _add_quantity(items[container_index], index, 1)
        boxes = record["package_count"]
        if box_index is not None and boxes is not None:
            _add_quantity(items[box_index], index, int(boxes))


def _cards_for_week(items: list[dict[str, Any]], week_index: int) -> list[dict[str, Any]]:
    lines = []
    total = Decimal("0")
    has_amount = False
    for service, label in _CARD_GROUPS:
        amount = Decimal("0")
        found = False
        for item in items:
            if not _service_matches(item["service"], service):
                continue
            monthly = item["weeks"][week_index]["monthly"]
            if monthly is None:
                continue
            amount += Decimal(str(monthly))
            found = True
        cost = float(amount) if found else None
        if found:
            total += amount
            has_amount = True
        lines.append({"item": label, "cost": cost})
    lines.append({"item": "Total", "cost": float(total) if has_amount else None})
    return lines


def _empty_cell() -> dict[str, Any]:
    return {"quantity": None, "orders": None, "monthly": None}


def _add_quantity(item: dict[str, Any], week_index: int, amount: int) -> None:
    cell = item["weeks"][week_index]
    cell["quantity"] = int(cell["quantity"] or 0) + amount
    cell["monthly"] = float(Decimal(str(item["fee"])) * Decimal(cell["quantity"]))


def _week_index(day: date, ranges: list[tuple[date, date]]) -> int | None:
    for index, (start, end) in enumerate(ranges):
        if start <= day <= end:
            return index
    return None


def _container_floor_index(items: list[dict[str, Any]], size: str) -> int | None:
    if not size:
        return None
    needle = f"{size}'"
    for index, item in enumerate(items):
        if not _service_matches(item["service"], "RECEIVING"):
            continue
        name = item["item"].lower()
        if "container" not in name or needle.lower() not in name:
            continue
        if size == "53":
            return index
        if "floor" in name:
            return index
    return None


def _box_receiving_index(items: list[dict[str, Any]]) -> int | None:
    for index, item in enumerate(items):
        name = item["item"].lower()
        if "box in" in name and "receiving" in name:
            return index
    return None


def _service_matches(service: str, expected: str) -> bool:
    return service.upper().strip().startswith(expected[:5])


def default_taxes_path() -> Path:
    return Path(__file__).resolve().parents[1] / "data" / "Taxes.xlsx"


def _parse_csv(content: bytes) -> list[dict[str, Any]]:
    text_body = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text_body))
    if not reader.fieldnames:
        raise TariffFileError("El CSV no tiene encabezados.")
    fields = {_norm(name): name for name in reader.fieldnames}
    service_key = fields.get("service") or fields.get("servicio")
    item_key = fields.get("item") or fields.get("concepto")
    fee_key = fields.get("fee") or fields.get("tarifa")
    if not item_key or not fee_key:
        raise TariffFileError("El CSV necesita las columnas Item y Fee.")
    rows: list[dict[str, Any]] = []
    current_service = ""
    for raw in reader:
        service = str(raw.get(service_key) or "").strip() if service_key else ""
        if service:
            current_service = service
        item = str(raw.get(item_key) or "").strip()
        fee = _decimal(raw.get(fee_key))
        _append(rows, current_service, item, fee)
    if not rows:
        raise TariffFileError("El CSV no tiene tarifas.")
    return rows


def _parse_workbook(content: bytes) -> list[dict[str, Any]]:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(content), data_only=False, read_only=False)
    sheet = workbook["Summary"] if "Summary" in workbook.sheetnames else workbook[workbook.sheetnames[0]]
    header = _header_columns(sheet)
    if header is not None:
        service_col, item_col, fee_col = header
    else:
        service_col, item_col, fee_col = 2, 3, 4
    rows: list[dict[str, Any]] = []
    current_service = ""
    for cells in sheet.iter_rows(min_row=1, max_col=max(service_col, item_col, fee_col)):
        service = _cell_text(_value(cells, service_col))
        item = _cell_text(_value(cells, item_col))
        if _norm(item) in _HEADER_ITEMS or _norm(service) in _HEADER_ITEMS:
            continue
        if service:
            current_service = service
        fee = _resolve_fee(sheet, _value(cells, fee_col))
        _append(rows, current_service, item, fee)
    if not rows:
        raise TariffFileError("El archivo no tiene tarifas.")
    return rows


def _header_columns(sheet: Any) -> tuple[int, int, int] | None:
    for cells in sheet.iter_rows(min_row=1, max_row=5, max_col=8):
        found: dict[str, int] = {}
        for cell in cells:
            key = _norm(cell.value)
            if key in {"service", "servicio", "item", "concepto", "fee", "tarifa"}:
                found[key] = cell.column
        item_col = found.get("item") or found.get("concepto")
        fee_col = found.get("fee") or found.get("tarifa")
        if item_col and fee_col:
            return found.get("service") or found.get("servicio") or item_col, item_col, fee_col
    return None


def _append(rows: list[dict[str, Any]], service: str, item: str, fee: Decimal | None) -> None:
    if not item or fee is None or item.lower().startswith("total "):
        return
    rows.append(
        {
            "service": service or "GENERAL",
            "item_name": item,
            "fee": fee,
            "sort_order": len(rows) + 1,
        }
    )


def _resolve_fee(sheet: Any, value: Any) -> Decimal | None:
    if isinstance(value, str) and value.startswith("="):
        expr = value.lstrip("=").lstrip("+").strip().upper()
        if not _CELL_REF.fullmatch(expr):
            return None
        return _decimal(sheet[expr].value)
    return _decimal(value)


def _decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str):
        cleaned = value.strip().replace("$", "").replace(",", "")
        if not cleaned or cleaned.startswith("="):
            return None
        value = cleaned
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _value(cells: tuple[Any, ...], column: int) -> Any:
    index = column - 1
    if index < 0 or index >= len(cells):
        return None
    return cells[index].value


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _norm(value: Any) -> str:
    return _cell_text(value).lower()
