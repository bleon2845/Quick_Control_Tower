"""Primus Cost Quotes — ``GET /api/v1/database/costquote``."""

from __future__ import annotations

from datetime import date
from typing import Any

from services.api.primus_dates import (
    iter_month_chunks,
    last_n_days_range,
    ytd_date_range,
)
from services.api.primus_http import FALLBACK_PAGE_LIMIT, fetch_all_pages
from services.primus_config import PRIMUS_SYNC_LOOKBACK_DAYS

# Re-export date helpers for callers that historically imported from here.
__all__ = [
    "QUOTES_PAGE_LIMIT",
    "fetch_cost_quotes",
    "fetch_cost_quotes_recent",
    "iter_month_chunks",
    "last_n_days_range",
    "ytd_date_range",
]

# costquote falla en Primus con paginas grandes (registros corruptos -> HTTP 500).
QUOTES_PAGE_LIMIT = FALLBACK_PAGE_LIMIT


def fetch_cost_quotes(
    *,
    date_from: str,
    date_to: str,
    limit: int = QUOTES_PAGE_LIMIT,
) -> list[dict[str, Any]]:
    """Trae cotizaciones en el rango ``dateFrom`` / ``dateTo``."""
    return fetch_all_pages(
        "/api/v1/database/costquote",
        base_params={"dateFrom": date_from, "dateTo": date_to},
        limit=limit,
        label=f"Primus quotes [{date_from} -> {date_to}]",
    )


def fetch_cost_quotes_recent(*, today: date | None = None) -> list[dict[str, Any]]:
    date_from, date_to = last_n_days_range(
        days=PRIMUS_SYNC_LOOKBACK_DAYS,
        today=today,
    )
    return fetch_cost_quotes(date_from=date_from, date_to=date_to)
