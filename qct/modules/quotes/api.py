"""Puerta pública de los cálculos del resumen de cotizaciones."""

from __future__ import annotations

from typing import Any

from qct.modules.quotes.domain.funnel import quote_funnel
from qct.modules.quotes.domain.share import share_pct

TRANSPORT_PAYLOAD_VERSION = "trend-funnel-1"

__all__ = ["TRANSPORT_PAYLOAD_VERSION", "annotate_month_summary", "quote_funnel", "share_pct"]


def annotate_month_summary(summary: dict[str, Any]) -> dict[str, Any]:
    """Agrega participación y embudo. No quita campos existentes."""
    total = summary.get("total") or 0
    total_sale = summary.get("total_sale") or 0
    payload = dict(summary)
    payload["by_service"] = [
        {
            **item,
            "pct": share_pct(item.get("count"), total),
            "salePct": share_pct(item.get("sale") or 0, total_sale),
        }
        for item in summary.get("by_service") or []
    ]
    payload["by_preparer"] = [
        {**item, "pct": share_pct(item.get("count"), total)}
        for item in summary.get("by_preparer") or []
    ]
    payload["by_status"] = [
        {**item, "pct": share_pct(item.get("count"), total)}
        for item in summary.get("by_status") or []
    ]
    counts = {str(item.get("key")): int(item.get("count") or 0) for item in payload["by_status"]}
    payload["funnel"] = quote_funnel(
        created=int(total),
        won=counts.get("Won", 0),
        lost=counts.get("Lost", 0),
        cancelled=counts.get("Cancelled", 0),
    )
    return payload
