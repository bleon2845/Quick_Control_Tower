"""Reglas de finanzas movidas al módulo. Datos inventados, sin base de datos."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from api.app.services.finance.charts_service import _customer_bl_heatmap_chart
from api.app.services.finance.serialize import df_page_payload
from qct.modules.finance.api import (
    alert_count,
    closed_month_trend,
    column_totals,
    budget_compliance_status,
    compliance_ranks,
    compliance_status_matrix,
    compliance_status_rows,
    growth_status,
    growth_status_rows,
    month_growth_pct,
    month_tariff_card,
    quotes_won_history_payload,
    total_growth,
    variation_status,
    warehouse_series_fields,
)
from qct.modules.finance.domain.billing_series import sparkline
from qct.modules.finance.domain.growth import parse_display_pct
from services.finance_bl_lines import BL_FTL, BL_TRANSFER
from services.finance_customer_summary import build_customer_bl_count_heatmap


def test_fin_01_total_matches_column_sum_and_zero_previous_month() -> None:
    counts = [[1, 0], [2, 4]]
    totals = column_totals(counts)
    growth = total_growth(totals)
    assert totals == [3, 4]
    assert growth[0] is None
    assert growth[1] == pytest.approx((4 - 3) / 3 * 100)
    assert month_growth_pct(0, 0) == 0.0
    assert month_growth_pct(5, 0) is None

    frame = pd.DataFrame(
        [
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 1, "amount": 10.0},
            {"name_customer": "Beta", "bdm": "Bob", "business_line": BL_TRANSFER, "year": 2026, "month": 1, "amount": 20.0},
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 2, "amount": 10.0},
        ]
    )
    labels, _months, matrix, _growth = build_customer_bl_count_heatmap(frame, year=2026, through_month=2)
    assert labels[-1] == "Total"
    width = len(matrix[0])
    assert matrix[-1] == [sum(row[index] for row in matrix[:-1]) for index in range(width)]


def test_fin_02_current_calendar_month_does_not_change_the_slope() -> None:
    today = date(2026, 11, 27)
    closed = closed_month_trend([10, 20, 30], [(2026, 1), (2026, 2), (2026, 3)], today=today)
    with_open = closed_month_trend(
        [10, 20, 30, 100],
        [(2026, 1), (2026, 2), (2026, 3), (2026, 11)],
        today=today,
    )
    other_open = closed_month_trend(
        [10, 20, 30, 5],
        [(2026, 1), (2026, 2), (2026, 3), (2026, 11)],
        today=today,
    )
    assert closed == pytest.approx(with_open[:3])
    assert with_open == pytest.approx(other_open)
    assert with_open[3] == pytest.approx(40)

    past = date(2026, 12, 1)
    included = closed_month_trend([10, 20, 30, 100], [(2026, 8), (2026, 9), (2026, 10), (2026, 11)], today=past)
    assert included[3] != pytest.approx(40)
    assert closed_month_trend([8], [(2026, 11)], today=today) == [None]


def test_fin_05_and_fin_06_growth_sign_including_zero() -> None:
    assert growth_status(0) == "neutral"
    assert growth_status(3) == "positive"
    assert growth_status(-1) == "negative"
    assert growth_status(None) is None
    rows = growth_status_rows(
        ["BL", "Jan 2026 Δ%", "Avg Growth %"],
        [
            {"BL": "A", "Jan 2026 Δ%": "+0.0%", "Avg Growth %": "+3.0%"},
            {"BL": "B", "Jan 2026 Δ%": "+3.0%", "Avg Growth %": "—"},
        ],
    )
    assert rows[0]["Jan 2026 Δ%"] == "neutral"
    assert rows[0]["Avg Growth %"] == "positive"
    assert rows[1]["Jan 2026 Δ%"] == "positive"
    assert rows[1]["Avg Growth %"] is None


def test_parse_display_pct_distinguishes_grouped_and_decimal_comma() -> None:
    assert parse_display_pct("1,234.5%") == pytest.approx(1234.5)
    assert parse_display_pct("-1,234.5%") == pytest.approx(-1234.5)
    assert parse_display_pct("1.234,5%") == pytest.approx(1234.5)
    assert parse_display_pct("-1.234,5%") == pytest.approx(-1234.5)
    assert parse_display_pct("—") is None
    from_text = growth_status_rows(
        ["Jan 2026 Δ%"],
        [
            {"Jan 2026 Δ%": "1,234.5%"},
            {"Jan 2026 Δ%": "-1.234,5%"},
            {"Jan 2026 Δ%": "—"},
        ],
    )
    assert from_text == [
        {"Jan 2026 Δ%": "positive"},
        {"Jan 2026 Δ%": "negative"},
        {"Jan 2026 Δ%": None},
    ]
    from_number = growth_status_rows(
        ["Jan 2026 Δ%"],
        [{"Jan 2026 Δ%": "1,234.5%"}],
        numeric_rows=[{"Jan 2026 Δ%": -8.0}],
    )
    assert from_number == [{"Jan 2026 Δ%": "negative"}]


def test_fin_07_heatmap_status_replaces_the_ten_percent_band() -> None:
    assert growth_status(4) == "positive"
    assert growth_status(0) == "neutral"
    assert growth_status(-2) == "negative"
    frame = pd.DataFrame(
        [
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_TRANSFER, "year": 2026, "month": 1, "amount": 10.0},
            {"name_customer": "Acme", "bdm": "Alice", "business_line": BL_FTL, "year": 2026, "month": 2, "amount": 12.0},
        ]
    )
    chart = _customer_bl_heatmap_chart(2026, 2, source=frame)
    for key in ("blLabels", "months", "values", "growthPctValues", "growthStatusValues"):
        assert key in chart
    assert chart["blLabels"][-1] == "Total"
    assert len(chart["growthStatusValues"]) == len(chart["values"])
    statuses = {cell for row in chart["growthStatusValues"] for cell in row}
    assert statuses <= {"positive", "negative", "neutral", None}
    empty = _customer_bl_heatmap_chart(2026, 1, source=pd.DataFrame())
    assert empty["growthPctValues"] == []
    assert empty["growthStatusValues"] == []


def test_fin_08_alert_count_sums_the_three_tables() -> None:
    assert alert_count(2, 0, 1) == 3


def test_fin_09_month_cost_sums_weeks_and_stays_empty_without_amounts() -> None:
    card = month_tariff_card(
        [
            [{"item": "Receiving", "cost": 10}, {"item": "Total", "cost": 10}],
            [{"item": "Receiving", "cost": 15}, {"item": "Total", "cost": 15}],
        ],
        label="November 2026",
    )
    assert card["label"] == "November 2026"
    assert card["lines"][0] == {"item": "Receiving", "cost": 25}
    assert card["lines"][1] == {"item": "Total", "cost": 25}
    empty = month_tariff_card(
        [[{"item": "Receiving", "cost": None}], [{"item": "Receiving", "cost": None}]],
        label="November 2026",
    )
    assert empty["lines"][0]["cost"] is None


def test_fin_10_variation_keeps_zero_positive() -> None:
    assert variation_status(-1) == "negative"
    assert variation_status(1) == "positive"
    assert variation_status(0) == "positive"
    assert variation_status(None) is None


def test_fin_11_sparkline_does_not_pad_with_zeros() -> None:
    assert sparkline([4, 9]) == [4, 9]
    assert sparkline([1, 2, 3, 4, 5, 6, 7]) == [2, 3, 4, 5, 6, 7]
    assert 0 not in sparkline([4, 9])


def test_finance_chart_and_table_contracts_keep_existing_fields() -> None:
    history = quotes_won_history_payload(
        ["Oct 2026", "Nov 2026"],
        [2, 4],
        [100.0, 180.0],
        [(2026, 10), (2026, 11)],
        today=date(2026, 11, 27),
    )
    assert history["periods"] == ["Oct 2026", "Nov 2026"]
    assert history["quoteCount"] == [2, 4]
    assert history["invoiceValue"] == [100.0, 180.0]
    assert isinstance(history["trend"], list)
    assert all(item is None or isinstance(item, float) for item in history["trend"])

    page = df_page_payload(
        pd.DataFrame([{"BL": "A", "Jan 2026 Δ%": "+3.0%", "Amount": "10"}]),
        page=1,
        page_size=25,
    )
    assert page["columns"] == ["BL", "Jan 2026 Δ%", "Amount"]
    assert "growthStatus" not in page["rows"][0]
    assert page["growthStatus"] == [{"Jan 2026 Δ%": "positive"}]
    assert page["complianceStatus"] == [{}]
    assert "complianceStatus" not in page["rows"][0]
    assert page["totalRows"] == 1

    series = warehouse_series_fields(
        receiving_change_pct=-1,
        storage_change_pct=0,
        outbound_change_pct=1,
        receiving_trend=[4, 9],
        storage_trend=[],
        outbound_trend=[1, 2, 3, 4, 5, 6, 7],
    )
    assert series["receivingChangeStatus"] == "negative"
    assert series["storageChangeStatus"] == "positive"
    assert series["outboundChangeStatus"] == "positive"
    assert series["receivingSparkline"] == [4.0, 9.0]
    assert series["storageSparkline"] == []
    assert series["outboundSparkline"] == [2.0, 3.0, 4.0, 5.0, 6.0, 7.0]


def test_fin_03_and_fin_04_share_one_status_and_rank_does_not_paint() -> None:
    assert budget_compliance_status(89.9) == "negative"
    assert budget_compliance_status(90) == "warning"
    assert budget_compliance_status(100) == "positive"
    assert budget_compliance_status(None) is None

    for value, expected in ((89.9, "negative"), (90, "warning"), (100, "positive")):
        card = budget_compliance_status(value)
        table = compliance_status_rows(
            ["% COMPLIANCE FORECAST"],
            [{"% COMPLIANCE FORECAST": f"{value}%"}],
            numeric_rows=[{"% COMPLIANCE FORECAST": value}],
        )
        heatmap = compliance_status_matrix([[value]])
        assert card == table[0]["% COMPLIANCE FORECAST"] == heatmap[0][0] == expected

    ranks = compliance_ranks(["A", "B"], [89.9, 100])
    assert ranks == {"A": "worst", "B": "best"}
    assert budget_compliance_status(100) == "positive"

    display = compliance_status_rows(
        ["% COMPL. FORECAST", "% COMPL. + (DEALS 90%)"],
        [{"% COMPL. FORECAST": "162.00%", "% COMPL. + (DEALS 90%)": "85.00%"}],
    )
    assert display[0]["% COMPL. FORECAST"] == "positive"
    assert display[0]["% COMPL. + (DEALS 90%)"] == "negative"
    assert budget_compliance_status(89.9) == "negative"
    assert compliance_ranks(["A"], [100]) == {"A": None}
    assert compliance_ranks(["A", "B"], [90, 90]) == {"A": None, "B": None}
