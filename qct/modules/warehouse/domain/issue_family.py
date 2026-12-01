"""Familia de la novedad y participación de pedidos. Una sola clasificación."""

from __future__ import annotations

import re
from typing import Sequence

SHORTAGE_TYPE_KEYS = frozenset(
    {"MISSING PART", "MISSING", "SHORTAGE", "SHORT", "FALTANTE", "FALTANTES"}
)
OVERAGE_TYPE_KEYS = frozenset({"OVERAGE", "EXCESS", "OVER", "SOBRANTE", "SOBRANTES"})
_ORDER_SUFFIX = re.compile(r"-(?:SO|ST)-\d+$", re.IGNORECASE)


def normalize_order_number(value: object) -> str:
    """Quita el sufijo Mintsoft ``-SO-`` / ``-ST-`` para que el pedido coincida."""
    if value is None:
        return ""
    if isinstance(value, float) and value != value:
        return ""
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "<na>", "nat"}:
        return ""
    if re.fullmatch(r"-?\d+\.0", text):
        text = text[:-2]
    return _ORDER_SUFFIX.sub("", text).strip()


def order_key(customer: object, order_number: object) -> tuple[str, str]:
    return (
        str(customer or "").strip().upper(),
        normalize_order_number(order_number),
    )


def classify_issue_family(value: object) -> str:
    """«OVER » al inicio es sobrante, igual que OVERAGE, EXCESS y SOBRANTE."""
    text = " ".join(str(value or "").strip().upper().split())
    if not text:
        return "other"
    if text in SHORTAGE_TYPE_KEYS or "MISSING" in text or "SHORT" in text or "FALTANTE" in text:
        return "shortage"
    if text in OVERAGE_TYPE_KEYS or "EXCESS" in text or "SOBRANTE" in text:
        return "overage"
    if text == "OVER" or text.startswith("OVER "):
        return "overage"
    return "other"


def family_order_count(
    records: Sequence[dict[str, object]],
    *,
    family: str,
    responsible: str = "All",
    allowed_keys: set[tuple[str, str]] | None = None,
) -> int:
    """Pedidos distintos de una familia. La clave es cliente + pedido normalizado."""
    wanted = responsible.strip()
    keys: set[tuple[str, str]] = set()
    for record in records:
        if wanted and wanted.upper() != "ALL":
            actual = str(record.get("responsible") or "").strip()
            if actual.upper() != wanted.upper():
                continue
        if classify_issue_family(record.get("issue_type")) != family:
            continue
        key = order_key(record.get("customer"), record.get("order_number"))
        if not key[1]:
            continue
        if allowed_keys is not None and key not in allowed_keys:
            continue
        keys.add(key)
    return len(keys)


def share_of_orders(groups: Sequence[tuple[str, str]]) -> list[dict[str, object]]:
    """Participación por nombre. El segundo valor identifica el pedido."""
    buckets: dict[str, set[str]] = {}
    total: set[str] = set()
    for name, order_id in groups:
        if not order_id:
            continue
        total.add(order_id)
        buckets.setdefault(name, set()).add(order_id)
    total_orders = len(total)
    rows: list[dict[str, object]] = []
    for name, keys in buckets.items():
        orders = len(keys)
        pct = round((orders / total_orders) * 100, 1) if total_orders else 0.0
        rows.append({"name": name, "orders": orders, "pct": pct})
    rows.sort(key=lambda item: (-int(item["orders"]), str(item["name"])))
    return rows
