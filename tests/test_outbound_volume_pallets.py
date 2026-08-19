"""Tests for outbound pallet volume series (NUMBEROFPARCELS)."""

from __future__ import annotations

import pandas as pd

from services.kpi_chart_data import outbound_volume_pallets_series


def _despatched_row(
    *,
    order: str,
    despatch: str,
    parcels: int,
    qty: int = 1,
    sku: str = "SKU-1",
) -> dict[str, object]:
    return {
        "ORDERNUMBER": order,
        "ORDER_STATUS_NAME": "DESPATCHED",
        "ONTIME": "ON TIME",
        "DESPATCHDATE": despatch,
        "NUMBEROFPARCELS": parcels,
        "ITEM_QUANTITY": qty,
        "ITEM_SKU": sku,
        "CLIENTSHORTNAME": "BENECASA",
    }


def test_pallets_empty_without_numberofparcels() -> None:
    df = pd.DataFrame(
        [
            {
                "ORDERNUMBER": "ORD-1",
                "ORDER_STATUS_NAME": "DESPATCHED",
                "ONTIME": "ON TIME",
                "DESPATCHDATE": "2026-03-02",
                "ITEM_QUANTITY": 10,
            }
        ]
    )
    result = outbound_volume_pallets_series(df)
    assert result == {"monthly": [], "daily": []}


def test_pallets_does_not_double_count_order_lines() -> None:
    df = pd.DataFrame(
        [
            _despatched_row(order="ORD-1", despatch="2026-03-02", parcels=4, sku="A"),
            _despatched_row(order="ORD-1", despatch="2026-03-02", parcels=4, sku="B"),
            _despatched_row(order="ORD-2", despatch="2026-03-02", parcels=6, sku="A"),
        ]
    )
    result = outbound_volume_pallets_series(df)
    assert len(result["daily"]) == 1
    assert result["daily"][0]["value"] == 10
    assert result["daily"][0]["highlight"] is True
    assert result["monthly"][0]["value"] == 10
    assert result["monthly"][0]["label"] == "Mar 2026"


def test_pallets_daily_groups_by_despatch_day() -> None:
    df = pd.DataFrame(
        [
            _despatched_row(order="ORD-1", despatch="2026-03-02", parcels=3),
            _despatched_row(order="ORD-2", despatch="2026-03-03", parcels=8),
            _despatched_row(order="ORD-3", despatch="2026-03-03", parcels=1),
        ]
    )
    result = outbound_volume_pallets_series(df)
    daily = {row["label"]: row for row in result["daily"]}
    assert daily["02 Mar"]["value"] == 3
    assert daily["03 Mar"]["value"] == 9
    assert daily["03 Mar"]["highlight"] is True
    assert daily["02 Mar"]["highlight"] is False


def test_pallets_ignores_non_despatched() -> None:
    df = pd.DataFrame(
        [
            _despatched_row(order="ORD-1", despatch="2026-03-02", parcels=5),
            {
                **_despatched_row(order="ORD-2", despatch="2026-03-02", parcels=50),
                "ORDER_STATUS_NAME": "NEW",
            },
        ]
    )
    result = outbound_volume_pallets_series(df)
    assert result["daily"][0]["value"] == 5
