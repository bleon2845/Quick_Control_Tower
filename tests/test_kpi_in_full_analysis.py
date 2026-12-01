"""DETAIL IN FULL cards, shares, and monthly series."""

from __future__ import annotations

import pandas as pd

from services.kpi_in_full_analysis import build_in_full_dashboard, paginate_in_full_detail


def _analytics_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ORDERNUMBER": [
                "26001743-SO-00011",
                "26001743-SO-00011",
                "26001583-SO-00011",
                "26009999-SO-00011",
            ],
            "ORDER_STATUS_NAME": ["DESPATCHED"] * 4,
            "ONTIME": ["ON TIME"] * 4,
            "CLIENTSHORTNAME": ["LANDERS"] * 4,
            "ORDERDATE": ["2026-08-10", "2026-08-10", "2026-07-01", "2026-07-28"],
            "DESPATCHDATE": ["2026-08-21", "2026-08-21", "2026-07-10", "2026-08-01"],
            "ITEM_QUANTITY": [1, 1, 1, 1],
        }
    )


def _records() -> list[dict]:
    return [
        {
            "order_number": "26001743",
            "sku": "A",
            "customer": "LANDERS",
            "issue_type": "Missing Part",
            "responsible": "Quick",
            "status": "APROVED",
            "qty": 1,
            "cost": 10,
            "report_date": None,
            "order_date": None,
            "resolution_date": None,
            "comments": "",
        },
        {
            "order_number": "26001583",
            "sku": "B",
            "customer": "LANDERS",
            "issue_type": "Excess",
            "responsible": "Landers",
            "status": "DENIED",
            "qty": 2,
            "cost": 5,
            "report_date": None,
            "order_date": None,
            "resolution_date": None,
            "comments": "",
        },
    ]


def test_dashboard_counts_shortage_and_overage_against_despatched() -> None:
    df = _analytics_frame()
    payload = build_in_full_dashboard(
        df_complete=df,
        df_monthly=df,
        df_raw=df,
        records=_records(),
        year="2026",
        month="All",
        period="All",
        client="LANDERS",
    )
    assert payload["shortage"]["orders"] == 1
    assert payload["overage"]["orders"] == 1
    assert payload["shortage"]["totalOrders"] == 3
    assert {row["name"] for row in payload["shareByType"]} == {"Missing Part", "Excess"}
    assert {row["name"] for row in payload["shareByStatus"]} == {"Approved", "Denied"}
    assert payload["totalRows"] == 2
    assert payload["rows"][0]["despatchDate"]
    assert payload["yearRows"]
    assert any(row.get("despatchDate") for row in payload["yearRows"])
    labels = {row["label"] for row in payload["monthly"]}
    assert "Aug 2026" in labels
    august = next(row for row in payload["monthly"] if row["label"] == "Aug 2026")
    assert august["issueOrders"] == 1
    assert august["approvedOrders"] == 1
    assert august["deniedOrders"] == 0
    assert august["pendingOrders"] == 0
    assert august["inFullOrders"] == 1
    assert august["totalOrders"] == 2
    assert august["inFullPct"] == round(1 / 2 * 100, 1)
    july = next(row for row in payload["monthly"] if row["label"] == "Jul 2026")
    assert july["issueOrders"] == 1
    assert july["deniedOrders"] == 1
    assert july["approvedOrders"] == 0
    assert july["inFullOrders"] == 0
    assert july["totalOrders"] == 1
    assert july["inFullPct"] == 0.0


def test_dashboard_status_filter_hides_denied() -> None:
    df = _analytics_frame()
    payload = build_in_full_dashboard(
        df_complete=df,
        df_monthly=df,
        df_raw=df,
        records=_records(),
        year="2026",
        month="All",
        period="All",
        client="LANDERS",
        status="Approved",
    )
    assert payload["shortage"]["orders"] == 1
    assert payload["overage"]["orders"] == 0
    assert payload["totalRows"] == 1
    august = next(row for row in payload["monthly"] if row["label"] == "Aug 2026")
    assert august["issueOrders"] == 1
    assert august["deniedOrders"] == 0
    assert august["totalOrders"] == 2
    assert august["inFullOrders"] == 1
    assert august["inFullPct"] == 50.0
    assert august["filteredIssueOrders"] == 1


def _in_full_snapshot(payload: dict) -> list[tuple]:
    return [
        (row["label"], row["inFullOrders"], row["totalOrders"], row["inFullPct"])
        for row in payload["monthly"]
    ]


def test_monthly_series_ignores_status_filter() -> None:
    df = _analytics_frame()
    kwargs = {
        "df_complete": df,
        "df_monthly": df,
        "df_raw": df,
        "records": _records(),
        "year": "2026",
        "month": "All",
        "period": "All",
        "client": "LANDERS",
    }
    all_payload = build_in_full_dashboard(**kwargs)
    denied = build_in_full_dashboard(**kwargs, status="Denied")
    by_type = build_in_full_dashboard(**kwargs, issue_type="Missing Part")
    by_responsible = build_in_full_dashboard(**kwargs, responsible="Quick")

    assert _in_full_snapshot(denied) == _in_full_snapshot(all_payload)
    assert _in_full_snapshot(by_type) == _in_full_snapshot(all_payload)
    assert _in_full_snapshot(by_responsible) == _in_full_snapshot(all_payload)

    august = next(row for row in all_payload["monthly"] if row["label"] == "Aug 2026")
    july = next(row for row in all_payload["monthly"] if row["label"] == "Jul 2026")
    assert august["inFullPct"] == 50.0
    assert august["totalOrders"] == 2
    assert august["inFullOrders"] == 1
    assert july["inFullPct"] == 0.0
    assert july["totalOrders"] == 1
    assert july["inFullOrders"] == 0

    august_denied = next(row for row in denied["monthly"] if row["label"] == "Aug 2026")
    july_approved = next(row for row in by_type["monthly"] if row["label"] == "Jul 2026")
    assert august["filteredIssueOrders"] == 1
    assert august_denied["filteredIssueOrders"] == 0
    assert july["filteredIssueOrders"] == 1
    assert july_approved["filteredIssueOrders"] == 0
    assert denied["totalRows"] == 1
    assert denied["overage"]["orders"] == 1
    assert denied["shortage"]["orders"] == 0


def test_detail_pagination_returns_matched_rows_only() -> None:
    page = paginate_in_full_detail(df_complete=_analytics_frame(), records=_records(), page=1, page_size=10)
    assert page["totalRows"] == 2
    assert {row["orderNumber"] for row in page["rows"]} == {"26001743", "26001583"}
    assert page["rows"][0]["sku"]


def test_dashboard_includes_all_claim_statuses_in_period() -> None:
    df = pd.concat(
        [
            _analytics_frame(),
            pd.DataFrame(
                {
                    "ORDERNUMBER": ["26008888-SO-00011"],
                    "ORDER_STATUS_NAME": ["NEW"],
                    "ONTIME": ["ON TIME"],
                    "CLIENTSHORTNAME": ["LANDERS"],
                    "ORDERDATE": ["2026-08-05"],
                    "DESPATCHDATE": [None],
                    "ITEM_QUANTITY": [1],
                }
            ),
        ],
        ignore_index=True,
    )
    records = [
        *_records(),
        {
            "order_number": "26008888",
            "sku": "C",
            "customer": "LANDERS",
            "issue_type": "Missing Part",
            "responsible": "Quick",
            "status": "PENDING",
            "qty": 1,
            "cost": 3,
            "report_date": None,
            "order_date": None,
            "resolution_date": None,
            "comments": "",
        },
    ]
    payload = build_in_full_dashboard(
        df_complete=df,
        df_monthly=df,
        df_raw=df,
        records=records,
        year="2026",
        month="All",
        period="All",
        client="LANDERS",
    )
    statuses = {str(row["status"]).upper() for row in payload["rows"]}
    assert "APROVED" in statuses or "APPROVED" in statuses
    assert "DENIED" in statuses
    assert "PENDING" in statuses
    assert {row["name"] for row in payload["shareByStatus"]} == {"Approved", "Denied", "Pending"}
    assert payload["totalRows"] == 3


def test_filter_options_keep_historical_statuses_when_month_has_none() -> None:
    full = _analytics_frame()
    july = full[full["DESPATCHDATE"] == "2026-07-10"].copy()
    payload = build_in_full_dashboard(
        df_complete=july,
        df_monthly=full,
        df_raw=full,
        records=_records(),
        year="2026",
        month="July",
        period="All",
        client="LANDERS",
    )
    assert payload["totalRows"] == 1
    assert payload["rows"][0]["status"] == "DENIED"
    statuses = payload["filterOptions"]["statuses"]
    assert statuses[:3] == ["Approved", "Denied", "Pending"]
    year_orders = {row["orderNumber"] for row in payload["yearRows"]}
    assert "26001743" in year_orders
    assert "26001583" in year_orders
