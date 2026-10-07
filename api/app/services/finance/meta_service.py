"""Finance meta: analysis periods, BL options, data status."""

from __future__ import annotations

import calendar

from api.app.services.finance.cache_keys import filters_hash
from api.app.services.finance.response_cache import with_finance_cache
from services.finance_closed_month import list_closed_finance_months
from services.finance_customer_summary import business_line_filter_options, load_customer_summary_source
from services.finance_services_summary import available_month_options
from services.finance_view_context import (
    build_finance_data_status,
    build_warehouse_data_status,
    get_finance_refresh_token,
    resolve_default_analysis_period,
)


def _period_options() -> list[dict[str, int | str]]:
    options = available_month_options()
    return [
        {"year": year, "month": month, "label": label}
        for year, month, label in options
    ]


def build_finance_meta() -> dict:
    refresh_token = get_finance_refresh_token()
    params_hash = filters_hash(refresh=refresh_token)

    def builder() -> dict:
        periods = _period_options()
        default_label = resolve_default_analysis_period(
            [(p["year"], p["month"], p["label"]) for p in periods],
        )
        default = next((p for p in periods if p["label"] == default_label), periods[0] if periods else None)

        bl_options = ["All"]
        try:
            source = load_customer_summary_source()
            bl_options = business_line_filter_options(source)
        except Exception:
            pass

        return {
            "periods": periods,
            "defaultPeriod": default,
            "businessLines": bl_options,
            "dataStatus": build_finance_data_status(),
            "warehouseDataStatus": build_warehouse_data_status(),
            "closedMonths": list_closed_finance_months(),
            "refreshToken": refresh_token,
        }

    return with_finance_cache(
        section="meta",
        params_hash=params_hash,
        refresh_token=refresh_token,
        builder=builder,
        ttl=120,
    )
