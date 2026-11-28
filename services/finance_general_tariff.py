"""Tarifario general de Summary: tarifas del archivo y semanas de lunes a domingo."""

from __future__ import annotations

import calendar
import csv
import io
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from qct.modules.finance.api import month_tariff_card
from sqlalchemy import text

_CELL_REF = re.compile(r"^[A-Z]+[0-9]+$")
_HEADER_ITEMS = frozenset({"item", "concepto", "servicio", "service", "fee", "tarifa"})
_CARD_GROUPS = (
    ("RECEIVING", "Receiving"),
    ("INBOUND", "Inbound"),
    ("STORAGE", "Storage"),
    ("FULLFILMENT", "Fullfilment"),
)
TARIFF_CLIENTS = ("Keramer", "Landers", "Salonin")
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
    SELECT upper(m.client_short_name) AS client_name,
           a.document_sha256 AS document_sha256,
           max(c.container_size) AS container_size,
           max(c.package_count) AS package_count,
           min(m.booked_in_date) AS booked
    FROM automation_import_asn a
    JOIN mintsoft_asn_list m
      ON split_part(m.po_reference, '-', 1) = a.asn_number
    LEFT JOIN automation_container_size c
      ON c.source_sha256 = a.document_sha256
    GROUP BY upper(m.client_short_name), a.document_sha256
    """
)

_RETURN_SQL = text(
    """
    SELECT max(client_short_name) AS client_name,
           max(po_reference) AS po_reference,
           max(goodsintype) AS goods_in_type,
           max(quantity) AS quantity,
           sum(item_quantityreceieved) AS units_received,
           min(booked_in_date) AS booked
    FROM mintsoft_asn_list
    GROUP BY asn_id
    """
)
_RETURN_PO = re.compile(r"\b(?:RETURN|RETURNS|RETORNOS)\b", re.IGNORECASE)

_SELECT_SQL = text(
    """
    SELECT service, item_name, fee, sort_order
    FROM finance_general_tariff_item
    WHERE upper(client_name) = upper(:client)
    ORDER BY sort_order, id
    """
)
_DELETE_SQL = text(
    "DELETE FROM finance_general_tariff_item WHERE upper(client_name) = upper(:client)"
)
_INSERT_SQL = text(
    """
    INSERT INTO finance_general_tariff_item (client_name, service, item_name, fee, sort_order)
    VALUES (:client_name, :service, :item_name, :fee, :sort_order)
    """
)


class TariffFileError(ValueError):
    """El archivo no trae filas de servicio, concepto y tarifa."""


def weeks_overlapping_month(year: int, month: int) -> list[tuple[date, date]]:
    """Semanas de lunes a domingo dentro del mes.

    Si el día 1 no es lunes, la primera semana arranca ese día y cierra el domingo.
    La última semana cierra el último día del mes.
    """
    first = date(year, month, 1)
    if month == 12:
        last = date(year, 12, 31)
    else:
        last = date(year, month + 1, 1) - timedelta(days=1)
    weeks: list[tuple[date, date]] = []
    start = first
    while start <= last:
        end = start + timedelta(days=6 - start.weekday())
        if end > last:
            end = last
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


_UNKNOWN_CLIENT = object()


def resolve_tariff_client(name: str | None) -> str | None | object:
    """None es el Summary de todos. Un cliente fuera del tarifario no hereda tarifas ajenas."""
    cleaned = (name or "").strip()
    if not cleaned or cleaned.lower() == "all":
        return None
    for client in TARIFF_CLIENTS:
        if client.lower() == cleaned.lower():
            return client
    return _UNKNOWN_CLIENT


def canonical_client(name: str) -> str:
    cleaned = name.strip()
    for client in TARIFF_CLIENTS:
        if client.lower() == cleaned.lower():
            return client
    raise TariffFileError("El cliente debe ser Keramer, Landers o Salonin.")


def replace_tariff(conn: Any, client: str, rows: list[dict[str, Any]]) -> int:
    if not rows:
        raise TariffFileError("El archivo no tiene tarifas.")
    chosen = canonical_client(client)
    payload = [{**row, "client_name": chosen} for row in rows]
    conn.execute(_DELETE_SQL, {"client": chosen})
    conn.execute(_INSERT_SQL, payload)
    return len(rows)


def tariff_rows_for_template(conn: Any, client: str, seed_path: Path | None = None) -> list[dict[str, Any]]:
    """Últimas tarifas del cliente. Si aún no hay, el ejemplo de Taxes.xlsx."""
    chosen = canonical_client(client)
    stored = _stored_rows(conn, chosen)
    if stored:
        return stored
    if seed_path is not None and seed_path.is_file():
        return parse_taxes_workbook(seed_path)
    return []


def render_tariff_csv(rows: list[dict[str, Any]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Service", "Item", "Fee"])
    for row in rows:
        fee = row["fee"]
        writer.writerow([row["service"], row["item_name"], format(Decimal(str(fee)), "f")])
    return buffer.getvalue().encode("utf-8-sig")


def build_summary(
    conn: Any,
    *,
    year: int,
    month: int,
    client: str | None = None,
    seed_path: Path | None = None,
) -> dict[str, Any]:
    ranges = weeks_overlapping_month(year, month)
    weeks = [
        {"start": start.isoformat(), "end": end.isoformat(), "label": week_label(start, end)}
        for start, end in ranges
    ]
    chosen = resolve_tariff_client(client)
    returns = _return_records(conn)
    fulfillment = _fulfillment_records(conn, year, month)
    if chosen is _UNKNOWN_CLIENT:
        items = []
    elif chosen:
        items = _priced_items(
            conn,
            chosen,
            ranges,
            _activity_records(conn, chosen),
            _records_for_client(returns, chosen),
            _records_for_client(fulfillment, chosen),
            seed_path,
        )
    else:
        records = _activity_records(conn, "")
        groups = [
            _priced_items(
                conn,
                name,
                ranges,
                _records_for_client(records, name),
                _records_for_client(returns, name),
                _records_for_client(fulfillment, name),
                seed_path,
            )
            for name in TARIFF_CLIENTS
        ]
        items = merge_client_items(groups)
    for item in items:
        item.pop("sort", None)
    cards = [_cards_for_week(items, index) for index in range(len(ranges))]
    week_cards = [
        {"label": week["label"], "lines": cards[index]}
        for index, week in enumerate(weeks)
    ]
    return {
        "year": year,
        "month": month,
        "client": None if chosen is _UNKNOWN_CLIENT else chosen,
        "weeks": weeks,
        "items": items,
        "cards": week_cards,
        "monthCard": month_tariff_card(
            [card["lines"] for card in week_cards],
            label=f"{calendar.month_name[month]} {year}",
        ),
    }


def merge_client_items(groups: list[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Suma cantidades y montos. El Summary no tiene una tarifa única."""
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for items in groups:
        for item in items:
            key = (item["service"], item["item"])
            current = merged.get(key)
            if current is None:
                current = {
                    "service": item["service"],
                    "item": item["item"],
                    "fee": None,
                    "sort": item.get("sort", len(merged)),
                    "weeks": [_empty_cell() for _ in item["weeks"]],
                }
                merged[key] = current
            current["sort"] = min(current["sort"], item.get("sort", current["sort"]))
            for index, cell in enumerate(item["weeks"]):
                _add_merged(current["weeks"][index], "quantity", cell["quantity"])
                _add_merged(current["weeks"][index], "monthly", cell["monthly"])
    ordered = sorted(merged.values(), key=lambda row: (row["sort"], row["service"], row["item"]))
    for row in ordered:
        row.pop("sort", None)
    return ordered


def _stored_rows(conn: Any, client: str) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute(_SELECT_SQL, {"client": client}).mappings()]


def _priced_items(
    conn: Any,
    client: str,
    ranges: list[tuple[date, date]],
    records: Any,
    returns: Any,
    fulfillment: Any,
    seed_path: Path | None,
) -> list[dict[str, Any]]:
    stored = _stored_rows(conn, client)
    if not stored and seed_path is not None and seed_path.is_file():
        replace_tariff(conn, client, parse_taxes_workbook(seed_path))
        stored = _stored_rows(conn, client)
    items = [
        {
            "service": row["service"],
            "item": row["item_name"],
            "fee": float(row["fee"]),
            "sort": int(row["sort_order"]),
            "weeks": [_empty_cell() for _ in ranges],
        }
        for row in stored
    ]
    apply_receiving(items, ranges, records)
    apply_returns(items, ranges, returns)
    apply_fulfillment(items, ranges, fulfillment)
    return items


def _records_for_client(records: list[Any], client: str) -> list[Any]:
    expected = client.upper()
    return [row for row in records if str(row["client_name"] or "").upper() == expected]


def _add_merged(cell: dict[str, Any], key: str, value: Any) -> None:
    if value is None:
        return
    current = cell[key]
    if key == "monthly":
        amount = Decimal(str(current or 0)) + Decimal(str(value))
        cell[key] = float(amount)
        return
    cell[key] = int(current or 0) + int(value)


def _fulfillment_records(conn: Any, year: int, month: int) -> list[Any]:
    """Pedidos B2C de Landers. Si la tabla de órdenes no existe, Fullfilment queda en cero."""
    from services.finance_fulfillment import load_fulfillment_orders

    return load_fulfillment_orders(conn, year=year, month=month)["records"]


def apply_fulfillment(items: list[dict[str, Any]], ranges: list[tuple[date, date]], records: Any) -> None:
    """Suma los pedidos B2C en la semana del despacho.

    Primer Picking recibe un conteo por orden. Extra Item recibe las unidades
    despachadas menos ese conteo.
    """
    picking_index = _named_index(
        items,
        "FULLFILMENT",
        lambda name: "primer picking" in name and "b2c" in name,
    )
    extra_index = _named_index(
        items,
        "FULLFILMENT",
        lambda name: "extra item" in name and "b2c" in name,
    )
    buckets: dict[int, dict[str, Any]] = {}
    for record in records:
        despatch = record["despatch"]
        if despatch is None:
            continue
        index = _week_index(booked_day(despatch), ranges)
        if index is None:
            continue
        bucket = buckets.setdefault(index, {"orders": set(), "qty": 0})
        bucket["orders"].add(record["order_id"])
        units = _whole(record["quantity"])
        if units is not None:
            bucket["qty"] += units
    for index, bucket in buckets.items():
        order_count = len(bucket["orders"])
        if picking_index is not None and order_count:
            _add_quantity(items[picking_index], index, order_count)
        extra_units = bucket["qty"] - order_count
        if extra_index is not None and extra_units > 0:
            _add_quantity(items[extra_index], index, extra_units)


def _return_records(conn: Any) -> list[Any]:
    """Un ASN de Mintsoft por fila, con la cantidad del encabezado y las unidades recibidas."""
    from sqlalchemy.exc import ProgrammingError

    try:
        return list(conn.execute(_RETURN_SQL).mappings())
    except ProgrammingError as error:
        if getattr(getattr(error, "orig", None), "pgcode", None) == "42P01":
            return []
        raise


def is_return_asn(po_reference: str | None, client: str | None) -> bool:
    """Misma clasificación que la página de Inbound: RETURN o NORMAL."""
    po = (po_reference or "").strip()
    if _RETURN_PO.search(po):
        return True
    if (client or "").strip().upper() == "LANDERS" and po and not po[0].isdigit():
        return True
    return False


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


def apply_returns(items: list[dict[str, Any]], ranges: list[tuple[date, date]], records: Any) -> None:
    """Suma cada ASN de retorno en Receiving y en Inventory Classification.

    ``quantity`` es QUANTITY del ETL, una vez por ASN (no la suma de las líneas).
    ``units_received`` es la suma de ITEM_QUANTITYRECEIEVED.
    """
    pallet_index = _named_index(items, "RECEIVING", lambda name: "pallet in" in name)
    carton_index = _named_index(
        items, "RECEIVING", lambda name: "unit in" in name and "return" in name
    )
    units_index = _named_index(
        items,
        "INBOUND",
        lambda name: "classification" in name and "unit" in name and "return" in name,
    )
    for record in records:
        if not is_return_asn(record["po_reference"], record["client_name"]):
            continue
        booked = record["booked"]
        if booked is None:
            continue
        index = _week_index(booked_day(booked), ranges)
        if index is None:
            continue
        kind = _return_goods(record["goods_in_type"])
        quantity = _whole(record["quantity"])
        if kind == "pallet" and pallet_index is not None and quantity is not None:
            _add_quantity(items[pallet_index], index, quantity)
        if kind == "carton" and carton_index is not None and quantity is not None:
            _add_quantity(items[carton_index], index, quantity)
        units = _whole(record["units_received"])
        if units_index is not None and units is not None:
            _add_quantity(items[units_index], index, units)


def _return_goods(goods_in_type: str | None) -> str | None:
    folded = (goods_in_type or "").casefold()
    if "pallet" in folded or "paleta" in folded:
        return "pallet"
    if "carton" in folded or "cartón" in folded or "caja" in folded:
        return "carton"
    return None


def _whole(value: Any) -> int | None:
    if value is None:
        return None
    number = int(Decimal(str(value)))
    return number if number > 0 else None


def _named_index(items: list[dict[str, Any]], service: str, matches: Any) -> int | None:
    for index, item in enumerate(items):
        if _service_matches(item["service"], service) and matches(item["item"].lower()):
            return index
    return None


def apply_receiving(items: list[dict[str, Any]], ranges: list[tuple[date, date]], records: Any) -> None:
    """Cuenta un contenedor y sus cajas una vez por BL, en la semana del Booked Date.

    El contenedor queda en Receiving. Las cajas van a Inventory Classification / Unit - Receiving.
    """
    box_index = _named_index(
        items,
        "INBOUND",
        lambda name: "classification" in name and "unit" in name and "receiving" in name,
    )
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
