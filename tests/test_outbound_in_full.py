"""IN FULL order-level join against outbound despatched orders."""

from __future__ import annotations

import pandas as pd

from services.out_analysis import calculate_despatched_ontime_summary
from services.kpi_in_full import normalize_in_full_order_number


def test_in_full_counts_unique_orders_not_skus() -> None:
    df = pd.DataFrame(
        {
            "ORDERNUMBER": ["A-1", "A-1", "A-2", "A-3"],
            "ORDER_STATUS_NAME": ["DESPATCHED", "DESPATCHED", "DESPATCHED", "DESPATCHED"],
            "ONTIME": ["ON TIME", "ON TIME", "LATE", "ON TIME"],
            "CLIENTSHORTNAME": ["BENECASA", "BENECASA", "BENECASA", "BENECASA"],
            "ITEM_QUANTITY": [1, 1, 1, 1],
        }
    )
    keys = {("BENECASA", "A-1"), ("BENECASA", "A-1")}
    summary = calculate_despatched_ontime_summary(df, in_full_keys=keys)
    assert summary["total_orders"] == 3
    assert summary["in_full_issue_orders"] == 1
    assert summary["in_full_orders"] == 2
    assert summary["in_full_pct"] == round(2 / 3 * 100, 1)


def test_in_full_three_skus_same_order_count_once() -> None:
    df = pd.DataFrame(
        {
            "ORDERNUMBER": ["ORD-9", "ORD-9", "ORD-9", "ORD-8"],
            "ORDER_STATUS_NAME": ["DESPATCHED"] * 4,
            "ONTIME": ["ON TIME"] * 4,
            "CLIENTSHORTNAME": ["LANDERS"] * 4,
            "ITEM_QUANTITY": [1, 2, 3, 1],
        }
    )
    keys = {("LANDERS", "ORD-9")}
    summary = calculate_despatched_ontime_summary(df, in_full_keys=keys)
    assert summary["in_full_issue_orders"] == 1
    assert summary["in_full_orders"] == 1
    assert summary["total_orders"] == 2
    assert summary["in_full_pct"] == 50.0


def test_in_full_ignores_other_customer_and_cancelled() -> None:
    df = pd.DataFrame(
        {
            "ORDERNUMBER": ["X-1", "X-2", "X-3"],
            "ORDER_STATUS_NAME": ["DESPATCHED", "CANCELLED", "DESPATCHED"],
            "ONTIME": ["ON TIME", "ON TIME", "ON TIME"],
            "CLIENTSHORTNAME": ["BENECASA", "BENECASA", "LANDERS"],
            "ITEM_QUANTITY": [1, 1, 1],
        }
    )
    keys = {("BENECASA", "X-1"), ("BENECASA", "X-2"), ("BENECASA", "X-3")}
    summary = calculate_despatched_ontime_summary(df, in_full_keys=keys)
    assert summary["total_orders"] == 2
    assert summary["in_full_issue_orders"] == 1
    assert summary["in_full_orders"] == 1


def test_in_full_matches_mintsoft_so_suffix() -> None:
    assert normalize_in_full_order_number("26001743-SO-00011") == "26001743"
    df = pd.DataFrame(
        {
            "ORDERNUMBER": ["26001743-SO-00011", "26001743-SO-00011", "26009999-SO-00011"],
            "ORDER_STATUS_NAME": ["DESPATCHED", "DESPATCHED", "DESPATCHED"],
            "ONTIME": ["ON TIME", "ON TIME", "ON TIME"],
            "CLIENTSHORTNAME": ["LANDERS", "LANDERS", "LANDERS"],
            "ITEM_QUANTITY": [1, 1, 1],
        }
    )
    keys = {("LANDERS", "26001743")}
    summary = calculate_despatched_ontime_summary(df, in_full_keys=keys)
    assert summary["total_orders"] == 2
    assert summary["in_full_issue_orders"] == 1
    assert summary["in_full_orders"] == 1
    assert summary["in_full_pct"] == 50.0


def test_in_full_matches_st_suffix() -> None:
    df = pd.DataFrame(
        {
            "ORDERNUMBER": ["26000023-ST-00011"],
            "ORDER_STATUS_NAME": ["DESPATCHED"],
            "ONTIME": ["ON TIME"],
            "CLIENTSHORTNAME": ["LANDERS"],
            "ITEM_QUANTITY": [1],
        }
    )
    summary = calculate_despatched_ontime_summary(df, in_full_keys={("LANDERS", "26000023")})
    assert summary["in_full_issue_orders"] == 1
    assert summary["in_full_orders"] == 0
    assert summary["in_full_pct"] == 0
