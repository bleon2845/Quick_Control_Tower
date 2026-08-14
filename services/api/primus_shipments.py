"""Primus Bookings / Shipments — ``GET /api/v1/book``."""

from __future__ import annotations

from datetime import date
from typing import Any

from services.api.primus_http import DEFAULT_PAGE_LIMIT, fetch_all_pages
from services.api.primus_dates import last_n_days_range
from services.primus_config import PRIMUS_SYNC_LOOKBACK_DAYS


def fetch_bookings(
    *,
    book_date_from: str,
    book_date_to: str,
    limit: int = DEFAULT_PAGE_LIMIT,
) -> list[dict[str, Any]]:
    """Trae bookings en el rango ``bookDateFrom`` / ``bookDateTo``."""
    return fetch_all_pages(
        "/api/v1/book",
        base_params={
            "bookDateFrom": book_date_from,
            "bookDateTo": book_date_to,
        },
        limit=limit,
        label=f"Primus shipments [{book_date_from} -> {book_date_to}]",
    )


def fetch_bookings_recent(*, today: date | None = None) -> list[dict[str, Any]]:
    date_from, date_to = last_n_days_range(days=PRIMUS_SYNC_LOOKBACK_DAYS, today=today)
    return fetch_bookings(book_date_from=date_from, book_date_to=date_to)
