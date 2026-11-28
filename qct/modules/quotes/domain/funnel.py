"""Embudo de cuatro estados. Cancelada no entra en abiertas ni en respondidas."""

from __future__ import annotations

from qct.modules.quotes.domain.share import share_pct


def quote_funnel(*, created: int, won: int, lost: int, cancelled: int) -> dict[str, int | float | None]:
    responded = won + lost
    open_count = max(0, created - (won + lost + cancelled))
    return {
        "created": created,
        "responded": responded,
        "open": open_count,
        "cancelled": cancelled,
        "createdPct": share_pct(created, created),
        "respondedPct": share_pct(responded, created),
        "openPct": share_pct(open_count, created),
        "cancelledPct": share_pct(cancelled, created),
    }
