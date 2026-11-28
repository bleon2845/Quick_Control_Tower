"""Costo del mes por concepto: suma de las semanas. Sin monto en ninguna semana, queda vacío."""

from __future__ import annotations

from typing import Mapping, Sequence


def _cost(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        if number != number:
            return None
        return number
    return None


def month_concept_costs(
    week_cards: Sequence[Sequence[Mapping[str, object]]],
) -> list[dict[str, object]]:
    if not week_cards:
        return []
    names = [str(line["item"]) for line in week_cards[0]]
    lines: list[dict[str, object]] = []
    for name in names:
        amounts: list[float] = []
        for card in week_cards:
            for line in card:
                if str(line.get("item")) != name:
                    continue
                cost = _cost(line.get("cost"))
                if cost is not None:
                    amounts.append(cost)
        lines.append({"item": name, "cost": sum(amounts) if amounts else None})
    return lines
