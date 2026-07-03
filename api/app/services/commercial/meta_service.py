"""Commercial meta: year options, months, data status."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from api.app.services.commercial.cache_keys import filters_hash
from api.app.services.commercial.data_service import (
    build_commercial_data_status,
    get_commercial_refresh_token,
    load_commercial_analytics,
)
from api.app.services.commercial.response_cache import with_commercial_cache
from services.commercial_kpi_matrix import MONTH_OPTIONS_ENGLISH


def _year_options(df: pd.DataFrame) -> list[str]:
    years = ["Todos"]
    if not df.empty and "created_time" in df.columns:
        s = pd.to_datetime(df["created_time"], utc=True, errors="coerce").dropna()
        if not s.empty:
            ylist = sorted(s.dt.year.unique().tolist())
            years = ["Todos"] + [str(y) for y in ylist]
    return years


def _day_options() -> list[str]:
    return ["Todos"] + [str(d) for d in range(1, 32)]


def build_commercial_meta() -> dict:
    refresh_token = get_commercial_refresh_token()
    params_hash = filters_hash(f"refresh={refresh_token}")

    def builder() -> dict:
        try:
            df = load_commercial_analytics()
        except Exception as exc:
            return {
                "years": ["Todos"],
                "months": list(MONTH_OPTIONS_ENGLISH),
                "days": _day_options(),
                "freqOptions": [
                    {"value": "D", "label": "Day"},
                    {"value": "W", "label": "Week"},
                    {"value": "M", "label": "Month"},
                    {"value": "Y", "label": "Year"},
                ],
                "defaultFilters": _default_filters(),
                "dataStatus": {"databaseConfigured": True, "rowCount": 0, "message": str(exc)},
                "refreshToken": refresh_token,
            }

        now = datetime.now(tz=timezone.utc)
        return {
            "years": _year_options(df),
            "months": list(MONTH_OPTIONS_ENGLISH),
            "days": _day_options(),
            "freqOptions": [
                {"value": "D", "label": "Day"},
                {"value": "W", "label": "Week"},
                {"value": "M", "label": "Month"},
                {"value": "Y", "label": "Year"},
            ],
            "defaultFilters": {
                "open": {
                    "year": str(now.year),
                    "month": "Todos",
                    "day": "Todos",
                    "freq": "M",
                },
                "closed": {
                    "year": str(now.year),
                    "month": "Todos",
                    "day": "Todos",
                    "freq": "M",
                },
            },
            "dataStatus": build_commercial_data_status(),
            "refreshToken": refresh_token,
        }

    return with_commercial_cache(
        section="meta",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
        ttl=120,
    )


def _default_filters() -> dict:
    now = datetime.now(tz=timezone.utc)
    block = {"year": str(now.year), "month": "Todos", "day": "Todos", "freq": "M"}
    return {"open": dict(block), "closed": dict(block)}
