"""In Full mensual. El porcentaje usa los pedidos despachados del análisis.

Los filtros de sección no entran en ese porcentaje. Solo cuentan las novedades
que la pantalla muestra aparte.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Mapping, Sequence

from qct.modules.warehouse.domain.issue_family import order_key

_BLOCKING = frozenset({"Approved", "Pending", "Denied"})
_BLANK_RESPONSIBLE = "__blank__"


def _is_all(value: object) -> bool:
    text = str(value or "").strip()
    return not text or text.upper() == "ALL"


def _status_bucket(value: object) -> str:
    compact = "".join(ch for ch in str(value or "").upper() if ch.isalpha())
    if compact in {"APPROVED", "APROVED"}:
        return "Approved"
    if compact == "DENIED":
        return "Denied"
    if compact == "PENDING":
        return "Pending"
    return ""


def _matches(
    record: Mapping[str, object],
    *,
    issue_type: str,
    responsible: str,
    status: str,
) -> bool:
    if not _is_all(issue_type):
        actual = str(record.get("issue_type") or "").strip().upper()
        if actual != issue_type.strip().upper():
            return False
    if not _is_all(responsible):
        actual = str(record.get("responsible") or "").strip()
        if responsible == _BLANK_RESPONSIBLE:
            if actual:
                return False
        elif actual.upper() != responsible.strip().upper():
            return False
    if not _is_all(status):
        if _status_bucket(record.get("status")) != _status_bucket(status):
            return False
    return True


def _grouped(records: Sequence[Mapping[str, object]]) -> tuple[list[tuple[str, str]], dict[tuple[str, str], list[Mapping[str, object]]]]:
    grouped: dict[tuple[str, str], list[Mapping[str, object]]] = defaultdict(list)
    order: list[tuple[str, str]] = []
    for record in records:
        key = order_key(record.get("customer"), record.get("order_number"))
        if not key[1]:
            continue
        if key not in grouped:
            order.append(key)
        grouped[key].append(record)
    return order, grouped


def _is_issue_line(record: Mapping[str, object]) -> bool:
    if _status_bucket(record.get("status")) in _BLOCKING:
        return True
    return bool(str(record.get("issue_type") or "").strip())


def in_full_counts(records: Sequence[Mapping[str, object]]) -> dict[str, float | int]:
    """Pedidos despachados del análisis.

    El denominador es ese total. In Full son los que no tienen novedad
    Approved, Pending ni Denied. Un decimal. No recibe filtros de sección.
    """
    order, grouped = _grouped(records)
    included = [
        key
        for key in order
        if any(bool(line.get("despatched", True)) for line in grouped[key])
    ]
    in_full = 0
    for key in included:
        blocked = any(_status_bucket(line.get("status")) in _BLOCKING for line in grouped[key])
        if not blocked:
            in_full += 1
    total = len(included)
    pct = round((in_full / total) * 100, 1) if total else 0.0
    return {"inFullOrders": in_full, "totalOrders": total, "inFullPct": pct}


def filtered_issue_orders(
    records: Sequence[Mapping[str, object]],
    *,
    issue_type: str = "All",
    responsible: str = "All",
    status: str = "All",
) -> int:
    """Pedidos con novedad que cumplen el filtro de sección. No cambia el In Full."""
    order, grouped = _grouped(records)
    filters_open = _is_all(issue_type) and _is_all(responsible) and _is_all(status)
    count = 0
    for key in order:
        issues = [line for line in grouped[key] if _is_issue_line(line)]
        if not issues:
            continue
        if filters_open or any(
            _matches(line, issue_type=issue_type, responsible=responsible, status=status)
            for line in issues
        ):
            count += 1
    return count


def monthly_in_full(
    records: Sequence[Mapping[str, object]],
    *,
    issue_type: str = "All",
    responsible: str = "All",
    status: str = "All",
) -> list[dict[str, object]]:
    """Serie por `month`. El In Full ignora tipo, responsable y estado."""
    months: dict[str, list[Mapping[str, object]]] = defaultdict(list)
    labels: list[str] = []
    for record in records:
        label = str(record.get("month") or "").strip()
        if not label:
            continue
        if label not in months:
            labels.append(label)
        months[label].append(record)
    points: list[dict[str, object]] = []
    for label in labels:
        counts = in_full_counts(months[label])
        if counts["totalOrders"] == 0:
            continue
        points.append(
            {
                "label": label,
                **counts,
                "filteredIssueOrders": filtered_issue_orders(
                    months[label],
                    issue_type=issue_type,
                    responsible=responsible,
                    status=status,
                ),
            }
        )
    return points
