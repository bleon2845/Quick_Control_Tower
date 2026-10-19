"""Tests for Commercial 90% deals mapped into Budget Compliance BLs."""

from __future__ import annotations

import pandas as pd

from services.finance_bl_lines import BL_DRAYAGE, BL_FTL, BL_TRANSFER, BL_WH_QUICK
from services.finance_prospecting_90 import (
    map_commercial_bl_to_finance,
    prospecting_90_amounts_from_deals,
)


def test_map_commercial_local_to_transfer() -> None:
    assert map_commercial_bl_to_finance("LOCAL") == BL_TRANSFER
    assert map_commercial_bl_to_finance("WAREHOUSE") == BL_WH_QUICK
    assert map_commercial_bl_to_finance("FULFILLMENT") == BL_WH_QUICK
    assert map_commercial_bl_to_finance("MULTILINEA") is None


def test_prospecting_90_sums_all_open_deals_regardless_of_created_month() -> None:
    deals = pd.DataFrame(
        [
            {
                "business_line_normalized": "LOCAL",
                "amount": 100.0,
                "probability": 90,
                "stage": "SHIPPERS QUOTES",
                "created_time": "2026-09-10T12:00:00Z",
            },
            {
                "business_line_normalized": "FTL",
                "amount": 40.0,
                "probability": 90,
                "stage": "PROSPECTING",
                "created_time": "2026-09-02T00:00:00Z",
            },
            {
                "business_line_normalized": "DRAYAGE",
                "amount": 999.0,
                "probability": 75,
                "stage": "CONTACT",
                "created_time": "2026-09-05T00:00:00Z",
            },
            {
                "business_line_normalized": "LOCAL",
                "amount": 50.0,
                "probability": 90,
                "stage": "CLOSED WON",
                "created_time": "2026-09-08T00:00:00Z",
            },
            {
                "business_line_normalized": "FTL",
                "amount": 80.0,
                "probability": 90,
                "stage": "CONTACT",
                "created_time": "2026-08-20T00:00:00Z",
            },
            {
                "business_line_normalized": "MULTILINEA",
                "amount": 35000.0,
                "probability": 90,
                "stage": "SHIPPERS QUOTES",
                "created_time": "2026-09-25T00:00:00Z",
            },
        ]
    )
    amounts = prospecting_90_amounts_from_deals(deals, year=2026, month=9)
    assert amounts[BL_TRANSFER] == 100.0
    assert amounts[BL_FTL] == 120.0
    assert amounts[BL_DRAYAGE] == 0.0
    assert amounts[BL_WH_QUICK] == 0.0
