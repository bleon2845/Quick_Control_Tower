"""Source tokens for snapshot staleness detection."""

from __future__ import annotations

from typing import Literal

from services.etl.mintsoft_asn_analytics_transform import get_analytics_refresh_token as inbound_token
from services.etl.mintsoft_orders_analytics_transform import (
    get_analytics_refresh_token as outbound_token,
)
from services.finance_view_context import get_finance_refresh_token

ModuleName = Literal["finance", "inbound", "outbound"]


def module_source_token(module: ModuleName) -> str:
    if module == "finance":
        return get_finance_refresh_token()
    if module == "inbound":
        return inbound_token()
    return outbound_token()
