"""Tests for quotes consolidated metrics and filters."""

from __future__ import annotations

import pandas as pd

from services.finance_bl_lines import BL_DRAYAGE, BL_FTL
from services.finance_quotes import (
    compute_quotes_summary_metrics,
    filter_quotes_consolidated,
)


def _sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "business_line": BL_DRAYAGE,
                "year": 2026,
                "month": 3,
                "customer": "Acme",
                "bdm": "Alice",
                "rate": 1000.0,
                "cost": 700.0,
                "profit": 300.0,
                "status": "Won",
            },
            {
                "business_line": BL_FTL,
                "year": 2026,
                "month": 3,
                "customer": "Beta",
                "bdm": "Bob",
                "rate": 500.0,
                "cost": 400.0,
                "profit": 100.0,
                "status": "Lost",
            },
            {
                "business_line": BL_FTL,
                "year": 2026,
                "month": 4,
                "customer": "Beta",
                "bdm": "Bob",
                "rate": 200.0,
                "cost": 150.0,
                "profit": 50.0,
                "status": "Pending",
            },
        ]
    )


def test_filter_quotes_consolidated_by_month_and_bl() -> None:
    filtered = filter_quotes_consolidated(
        _sample_df(),
        business_line=BL_FTL,
        year=2026,
        month=3,
    )
    assert len(filtered) == 1
    assert filtered.iloc[0]["customer"] == "Beta"


def test_compute_quotes_summary_metrics() -> None:
    filtered = filter_quotes_consolidated(
        _sample_df(),
        year=2026,
        month=3,
    )
    metrics = compute_quotes_summary_metrics(filtered)
    assert metrics.quote_count == 2
    assert metrics.total_rate == 1500.0
    assert metrics.total_cost == 1100.0
    assert metrics.total_profit == 400.0
    assert metrics.won_count == 1
    assert metrics.lost_count == 1
    assert metrics.pending_count == 0
    assert metrics.success_rate_pct == 100.0


def test_records_from_parse_result_includes_lost_without_date() -> None:
    from services.finance_quotes import _records_from_parse_result
    from services.finance_quotes_parser import QuotesParseResult, _enrich_parsed_quotes

    raw = pd.DataFrame(
        [
            {
                "Month": "",
                "Date": "",
                "Email Subject": "Lost quote",
                "Customer": "Acme",
                "BDM": "Alice",
                "Origin": "LA",
                "Destination": "NY",
                "Rate": 500,
                "Cost": 400,
                "Profit": 100,
                "% Profit": "20%",
                "Status": "Declined",
                "Reason": "",
                "Comments": "",
            }
        ]
    )
    enriched = _enrich_parsed_quotes(raw)
    records = _records_from_parse_result(
        QuotesParseResult(business_line=BL_DRAYAGE, dataframe=enriched),
        default_year=2026,
        default_month=6,
    )
    assert len(records) == 1
    assert records[0]["status"] == "Lost"
    assert records[0]["year"] == 2026
    assert records[0]["month"] == 6
