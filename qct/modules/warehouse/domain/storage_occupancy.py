"""Ocupación de racks, multi-SKU, ranking y cliente dominante. Sin IO."""

from __future__ import annotations

import re
from typing import Mapping, Sequence

# El mismo patrón que ya usa el conteo de ocupados: pasillo, columna de dos
# dígitos, letra de viga y nivel. Piso, muelle y el resto del catálogo no entran.
_RACK_LOCATION = re.compile(r"^([A-Z]+)-(\d{2})-([A-Z])(\d+)$")


def rack_match(code: str) -> tuple[str, int, str, str] | None:
    """Pasillo, columna, letra y dígito. Vacío si el código no es un rack."""
    match = _RACK_LOCATION.match(str(code).strip().upper())
    if match is None:
        return None
    aisle, column, letter, digit = match.groups()
    return aisle, int(column), letter, digit


def catalog_rack_count(names: Sequence[str]) -> int:
    return sum(1 for name in names if rack_match(name) is not None)


def occupancy_pct(occupied: int, racks: int) -> float:
    """Ocupados / racks × 100, a un decimal. Sin racks, 0."""
    if racks <= 0:
        return 0.0
    return round(100.0 * occupied / racks, 1)


def free_count(racks: int, occupied: int) -> int:
    """Racks menos ocupados. Nunca negativo."""
    return max(int(racks) - int(occupied), 0)


def warehouse_occupancy(rack_count: int, occupied_count: int) -> dict[str, float | int]:
    """Ocupación, libres y el denominador de racks del catálogo."""
    racks = max(int(rack_count), 0)
    occupied = max(int(occupied_count), 0)
    return {
        "occupancyPct": occupancy_pct(occupied, racks),
        "freeCount": free_count(racks, occupied),
        "rackCount": racks,
    }


def is_multi_sku(lines: Sequence[Mapping[str, object]]) -> bool:
    """Más de un SKU distinto. El cliente no importa."""
    skus = {str(line.get("sku") or "") for line in lines}
    return len(skus) > 1


def multi_sku_count(slots: Sequence[Mapping[str, object]]) -> int:
    return sum(1 for slot in slots if is_multi_sku(slot.get("lines") or []))


def rank_clients(slots: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    """Clientes de toda la bodega, por ubicaciones distintas.

    Un cliente en dos pasillos cuenta una sola vez. El orden es de más
    ubicaciones a menos y, si empatan, por nombre.
    """
    codes: dict[str, set[str]] = {}
    for slot in slots:
        code = str(slot.get("code") or "")
        for line in slot.get("lines") or []:
            name = str(line.get("client") or "").strip()
            if not name:
                continue
            codes.setdefault(name, set()).add(code)
    ranked = [{"client": name, "locations": len(found)} for name, found in codes.items()]
    ranked.sort(key=lambda item: (-int(item["locations"]), str(item["client"])))
    return ranked


def dominant_client(lines: Sequence[Mapping[str, object]]) -> str:
    """Cliente con más unidades en la ubicación.

    El desempate sigue el orden en que llegan las líneas: se conserva el
    primero que alcanza el máximo. Solo se reemplaza cuando la cantidad es
    estrictamente mayor. Sin líneas, el resultado es vacío.
    """
    best = ""
    best_qty = -1.0
    totals: dict[str, float] = {}
    for line in lines:
        client = str(line.get("client") or "")
        quantity = float(line.get("quantity") or 0)
        totals[client] = totals.get(client, 0.0) + quantity
        if totals[client] > best_qty:
            best = client
            best_qty = totals[client]
    return best
