"""Puerta pública del módulo de cotizaciones."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from qct.modules.quotes.application.commands.submit_client_quote_request import SubmitClientQuoteRequest
from qct.modules.quotes.domain.funnel import quote_funnel
from qct.modules.quotes.domain.share import share_pct
from qct.modules.quotes.wiring import client_quote_request_handler

TRANSPORT_PAYLOAD_VERSION = "trend-funnel-1"

__all__ = [
    "TRANSPORT_PAYLOAD_VERSION",
    "annotate_month_summary",
    "quote_funnel",
    "share_pct",
    "submit_client_quote_request",
]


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


def submit_client_quote_request(
    command: SubmitClientQuoteRequest,
    *,
    source_ip: str | None,
    now: datetime | None = None,
) -> str:
    """Guarda una solicitud de cliente y devuelve solo su número."""
    handler = client_quote_request_handler()
    return handler(command, source_ip=source_ip, now=now or datetime.now(timezone.utc))
