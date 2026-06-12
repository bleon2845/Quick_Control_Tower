"""Tests de clasificación Business Line."""

import pandas as pd

from services.finance_business_line import (
    BUSINESS_LINE_DEDICATED,
    BUSINESS_LINE_DRAYAGE,
    BUSINESS_LINE_FTL,
    BUSINESS_LINE_LTL,
    BUSINESS_LINE_PENDING,
    BUSINESS_LINE_TRANSFER,
    BUSINESS_LINE_WAREHOUSE_LEASING,
    BUSINESS_LINE_WAREHOUSE_QUICK,
    assign_business_line,
    classify_business_line,
)


def test_transfer_501010():
    assert classify_business_line("CC 501010 Operations", "") == BUSINESS_LINE_TRANSFER


def test_warehouse_quick_502010_feet():
    assert (
        classify_business_line("502010 I LOGISTICS site", "Monthly feet charge")
        == BUSINESS_LINE_WAREHOUSE_QUICK
    )


def test_warehouse_leasing_502010_bolt():
    assert (
        classify_business_line("502010 BOLT warehouse", "Rent")
        == BUSINESS_LINE_WAREHOUSE_LEASING
    )


def test_warehouse_quick_502010_no_ib():
    assert classify_business_line("502010 Other client", "") == BUSINESS_LINE_WAREHOUSE_QUICK


def test_dedicated_drayage():
    assert classify_business_line("505010 route", "") == BUSINESS_LINE_DEDICATED
    assert classify_business_line("506010 port", "") == BUSINESS_LINE_DRAYAGE


def test_ltl_ftl_507010():
    assert classify_business_line("507010 freight", "LTL shipment") == BUSINESS_LINE_LTL
    assert classify_business_line("507010 freight", "FTL load") == BUSINESS_LINE_FTL


def test_pending_review():
    assert classify_business_line("General expense", "Office supplies") == BUSINESS_LINE_PENDING


def test_memo_ltl_ftl_before_pending():
    assert classify_business_line("General expense", "LTL shipment") == BUSINESS_LINE_LTL
    assert classify_business_line("Vendor", "FTL load") == BUSINESS_LINE_FTL


def test_series_usa_warehouse_memo():
    assert (
        classify_business_line("SERIES USA LLC: invoice", "Monthly WAREHOUSE fee")
        == BUSINESS_LINE_WAREHOUSE_QUICK
    )
    assert (
        classify_business_line("Client SERIES USA LLC", "WAREHAUSE storage")
        == BUSINESS_LINE_WAREHOUSE_QUICK
    )


def test_series_usa_ftl_cm_drayage_memo():
    assert (
        classify_business_line("SERIES USA LLC", "FTL delivery")
        == BUSINESS_LINE_FTL
    )
    assert (
        classify_business_line("SERIES USA LLC", "Load CM reference")
        == BUSINESS_LINE_FTL
    )
    assert (
        classify_business_line("SERIES USA LLC", "Port DRAYAGE move")
        == BUSINESS_LINE_DRAYAGE
    )


def test_all_ways_forwarding_same_rules():
    assert (
        classify_business_line(
            "All-Ways Forwarding Int'l: job",
            "WAREHOUSE handling",
        )
        == BUSINESS_LINE_WAREHOUSE_QUICK
    )
    assert (
        classify_business_line("All-Ways Forwarding Intl", "FTL lane")
        == BUSINESS_LINE_FTL
    )


def test_duplicate_num_inherits_business_line_before_pending_review() -> None:
    df = pd.DataFrame(
        {
            "Name": ["507010 freight", "507010 freight", "General expense"],
            "Memo/Description": ["LTL shipment", "misc", "misc"],
            "Num": ["INV-100", "INV-100", "INV-200"],
        }
    )
    classified = assign_business_line(df)
    assert classified.loc[0, "Business Line"] == BUSINESS_LINE_LTL
    assert classified.loc[1, "Business Line"] == BUSINESS_LINE_LTL
    assert classified.loc[2, "Business Line"] == BUSINESS_LINE_PENDING


def test_cm_five_digits_classifies_ftl_before_pending():
    assert (
        classify_business_line("Unknown vendor", "Invoice CM12345")
        == BUSINESS_LINE_FTL
    )
    assert (
        classify_business_line("Unknown vendor", "Ref CM 54321")
        == BUSINESS_LINE_FTL
    )
    assert (
        classify_business_line("Unknown vendor", "Ref CM1234")
        == BUSINESS_LINE_PENDING
    )
