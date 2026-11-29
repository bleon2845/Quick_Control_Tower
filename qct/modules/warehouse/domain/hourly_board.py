"""Hora pico, totales del tablero y el flag de salida pendiente. Sin IO."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

_PEAK_FIELDS = (
    ("arrived", "arrived"),
    ("inPicked", "inPicked"),
    ("despatched", "despatched"),
    ("pickingFinished", "pickingFinished"),
    ("packed", "packed"),
    ("open", "openOrders"),
)


def peak_hour(points: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """Máximo entre horas que no son futuras. Los ceros no cuentan.

    Cada punto trae ``label``, ``value`` e ``isFuture``. Si dos horas empatan,
    se queda la primera: solo se reemplaza cuando el valor es mayor. El rótulo
    son los dos primeros caracteres del eje (``09:00`` queda ``09``).
    """
    best_label: str | None = None
    best_value = 0.0
    found = False
    for point in points:
        if point.get("isFuture"):
            continue
        raw = point.get("value")
        if raw is None:
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if value <= 0:
            continue
        if not found or value > best_value:
            found = True
            best_value = value
            best_label = str(point.get("label") or "")[:2]
    if not found or best_label is None:
        return None
    shown = int(best_value) if best_value == int(best_value) else best_value
    return {"label": best_label, "value": shown}


def series_peaks(hours: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any] | None]:
    """Un pico por serie del gráfico. La semana anterior no tiene pico."""
    peaks: dict[str, dict[str, Any] | None] = {}
    for name, field in _PEAK_FIELDS:
        points = [
            {"label": row.get("label"), "value": row.get(field), "isFuture": bool(row.get("isFuture"))}
            for row in hours
        ]
        peaks[name] = peak_hour(points)
    return peaks


def combined_delta(deltas: Sequence[int | None]) -> int | None:
    """Suma los deltas. Si la lista está vacía o falta alguno, el total queda vacío."""
    if not deltas or any(item is None for item in deltas):
        return None
    return int(sum(int(item) for item in deltas))


def merge_status_deltas(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Junta el mismo estado y aplica la suma de deltas."""
    order: list[str] = []
    buckets: dict[str, dict[str, Any]] = {}
    for row in rows:
        status = str(row.get("status") or "")
        if status not in buckets:
            order.append(status)
            buckets[status] = {"count": 0, "deltas": []}
        buckets[status]["count"] += int(row.get("count") or 0)
        buckets[status]["deltas"].append(row.get("syncDelta"))
    return [
        {
            "status": status,
            "count": buckets[status]["count"],
            "syncDelta": combined_delta(buckets[status]["deltas"]),
        }
        for status in order
    ]


def board_totals(clients: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Pedidos y delta de la fila de todos los clientes.

    El conteo suma todas las celdas. El delta solo entra cuando la celda tiene
    pedidos; si a una de esas le falta el delta, el total del delta queda vacío.
    Una celda en cero no anula el delta.
    """
    tier_order: list[str] = []
    tier_counts: dict[str, int] = {}
    stage_order: dict[str, list[str]] = {}
    cells: dict[tuple[str, str], dict[str, Any]] = {}
    for client in clients:
        for tier in client.get("tiers") or []:
            tier_key = str(tier.get("key") or "")
            if tier_key not in tier_counts:
                tier_order.append(tier_key)
                tier_counts[tier_key] = 0
                stage_order[tier_key] = []
            tier_counts[tier_key] += int(tier.get("count") or 0)
            for stage in tier.get("stages") or []:
                stage_key = str(stage.get("stage") or "")
                if stage_key not in stage_order[tier_key]:
                    stage_order[tier_key].append(stage_key)
                bucket = cells.setdefault(
                    (tier_key, stage_key),
                    {"count": 0, "deltas": [], "statuses": {}},
                )
                cell_count = int(stage.get("count") or 0)
                bucket["count"] += cell_count
                if cell_count > 0:
                    bucket["deltas"].append(stage.get("syncDelta"))
                status_buckets: dict[str, dict[str, Any]] = bucket["statuses"]
                for row in stage.get("statuses") or []:
                    status = str(row.get("status") or "")
                    current = status_buckets.setdefault(status, {"count": 0, "deltas": []})
                    current["count"] += int(row.get("count") or 0)
                    current["deltas"].append(row.get("syncDelta"))
    result_cells = []
    for tier_key in tier_order:
        for stage_key in stage_order[tier_key]:
            bucket = cells[(tier_key, stage_key)]
            result_cells.append(
                {
                    "tier": tier_key,
                    "stage": stage_key,
                    "count": bucket["count"],
                    "syncDelta": combined_delta(bucket["deltas"]),
                    "statuses": [
                        {
                            "status": status,
                            "count": value["count"],
                            "syncDelta": combined_delta(value["deltas"]),
                        }
                        for status, value in bucket["statuses"].items()
                    ],
                }
            )
    return {
        "tiers": [{"key": tier_key, "count": tier_counts[tier_key]} for tier_key in tier_order],
        "cells": result_cells,
    }


def must_ship_not_started_flag(count: int) -> bool:
    """Hay atraso cuando debe salir hoy y todavía no empieza."""
    return int(count) > 0
