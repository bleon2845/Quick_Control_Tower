"""Reglas de KPI movidas al módulo. Datos inventados, sin base de datos."""

from __future__ import annotations

import pandas as pd

from qct.modules.warehouse.api import (
    classify_issue_family,
    compliance_status,
    family_order_count,
    late_status,
    share_of_orders,
    with_compliance_statuses,
)
from qct.modules.warehouse.domain.in_full_monthly import PENDING_OPERATIONS
from services.kpi_in_full import classify_issue_family as legacy_family
from services.kpi_in_full_analysis import build_in_full_dashboard, filter_in_full_records


def test_kpi_01_default_bands_and_a_client_band() -> None:
    assert compliance_status(94.9) == "negative"
    assert compliance_status(95) == "warning"
    assert compliance_status(99) == "positive"
    assert compliance_status(None) is None
    assert compliance_status(89.9, yellow_from=90, green_from=97) == "negative"
    assert compliance_status(90, yellow_from=90, green_from=97) == "warning"
    assert compliance_status(97, yellow_from=90, green_from=97) == "positive"


def test_kpi_02_late_matches_the_complementary_on_time() -> None:
    assert late_status(6) == compliance_status(94)
    assert late_status(None) is None


def _despatched_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ORDERNUMBER": ["100-SO-1", "100-SO-1", "200-SO-1"],
            "ORDER_STATUS_NAME": ["DESPATCHED", "DESPATCHED", "DESPATCHED"],
            "CLIENTSHORTNAME": ["ACME", "BETA", "ACME"],
            "ORDERDATE": ["2026-01-01", "2026-01-01", "2026-01-01"],
            "DESPATCHDATE": ["2026-01-02", "2026-01-02", "2026-01-02"],
        }
    )


def _family_records() -> list[dict[str, str]]:
    return [
        {
            "order_number": "100",
            "customer": "ACME",
            "issue_type": "OVER PICK",
            "responsible": "Ana",
            "status": "Approved",
        },
        {
            "order_number": "100",
            "customer": "BETA",
            "issue_type": "OVER PICK",
            "responsible": "Ana",
            "status": "Approved",
        },
        {
            "order_number": "200",
            "customer": "ACME",
            "issue_type": "OVER PICK",
            "responsible": "Luis",
            "status": "Approved",
        },
        {
            "order_number": "200",
            "customer": "ACME",
            "issue_type": "MISSING",
            "responsible": "Ana",
            "status": "Approved",
        },
    ]


def test_kpi_04_over_pick_is_overage_and_the_filter_uses_that_family() -> None:
    for text in ("OVER PICK", "OVERAGE", "EXCESS", "SOBRANTE"):
        assert classify_issue_family(text) == "overage"
        assert legacy_family(text) == "overage"
    for text in ("MISSING", "SHORT", "FALTANTE"):
        assert classify_issue_family(text) == "shortage"
    records = _family_records()
    assert family_order_count(records, family="overage", responsible="Ana") == 2
    frame = _despatched_frame()
    payload = build_in_full_dashboard(
        df_complete=frame,
        df_monthly=frame,
        df_raw=frame,
        records=records,
        year="2026",
        month="All",
        period="All",
        client="All",
        responsible="Ana",
    )
    assert payload["overage"]["orders"] == 2
    assert payload["shortage"]["orders"] == 1


def test_kpi_05_share_of_two_responsibles() -> None:
    rows = share_of_orders([("Ana", "1"), ("Luis", "2"), ("Luis", "3"), ("Luis", "4")])
    assert rows == [
        {"name": "Luis", "orders": 3, "pct": 75.0},
        {"name": "Ana", "orders": 1, "pct": 25.0},
    ]


def test_kpi_03_stays_pending_and_current_summary_fields_remain() -> None:
    assert PENDING_OPERATIONS is True
    summary = {"on_time_pct": 95.0, "late_pct": 6.0, "total_orders": 10}
    payload = with_compliance_statuses(summary)
    assert payload["on_time_pct"] == 95.0
    assert payload["late_pct"] == 6.0
    assert payload["total_orders"] == 10
    assert payload["onTimeStatus"] == "warning"
    assert payload["lateStatus"] == "negative"
    untouched = filter_in_full_records(
        [{"issue_type": "SHORT", "responsible": "Ana", "status": "Approved", "order_number": "9"}]
    )
    assert untouched[0]["issue_type"] == "SHORT"
