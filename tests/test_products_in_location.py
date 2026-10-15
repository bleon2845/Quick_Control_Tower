"""Pagination for Mintsoft ProductsInLocationReport. No live API call."""

from __future__ import annotations

from services.api.products_in_location import (
    fetch_products_in_location,
    merge_location_report_rows,
)


def test_merge_location_report_rows_keeps_first_id() -> None:
    pages = [
        [{"ProductInLocationId": 1, "Location": "T-01-A1"}, {"ProductInLocationId": 2, "Location": "U-01-A1"}],
        [{"ProductInLocationId": 2, "Location": "U-01-A1"}, {"ProductInLocationId": 3, "Location": "AB-01-A1"}],
    ]
    merged = merge_location_report_rows(pages)
    assert [row["Location"] for row in merged] == ["T-01-A1", "U-01-A1", "AB-01-A1"]


def test_fetch_products_in_location_walks_pages_until_short(monkeypatch) -> None:
    pages = {
        1: [{"ProductInLocationId": index, "Location": f"L-{index:02d}-A1"} for index in range(1000)],
        2: [{"ProductInLocationId": 1000 + index, "Location": f"U-{index:02d}-A1"} for index in range(1000)],
        3: [
            {"ProductInLocationId": 2000, "Location": "Z-01-A1"},
            {"ProductInLocationId": 2001, "Location": "AA-01-A1"},
            {"ProductInLocationId": 2002, "Location": "AB-01-A1"},
        ],
    }
    requested: list[int] = []

    class _Api:
        def __init__(self, *args, **kwargs) -> None:
            del args, kwargs

        def get(self, endpoint: str, params=None):
            del endpoint
            page_no = int(params["PageNo"])
            requested.append(page_no)
            return pages.get(page_no, [])

    monkeypatch.setattr("services.api.products_in_location.require_mintsoft_config", lambda: ("https://example", "key"))
    monkeypatch.setattr("services.api.products_in_location.BaseApiService", _Api)

    rows = fetch_products_in_location(52)
    assert requested == [1, 2, 3]
    assert len(rows) == 2003
    assert rows[-1]["Location"] == "AB-01-A1"
