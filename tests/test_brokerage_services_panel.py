from datetime import date

from services.brokerage_services_panel import (
    REVIEW_CURRENT,
    REVIEW_OLDER,
    REVIEW_PRIOR,
    _include_in_report,
    _review_bucket,
)


def test_include_open_any_month_closed_selected_month_only():
    month_start = date(2026, 11, 1)
    month_end = date(2026, 11, 30)
    assert _include_in_report("pending", date(2025, 12, 1), month_start, month_end)
    assert _include_in_report("transit", date(2026, 9, 15), month_start, month_end)
    assert _include_in_report("delivered", date(2026, 11, 10), month_start, month_end)
    assert _include_in_report("invoiced", date(2026, 11, 5), month_start, month_end)
    assert not _include_in_report("invoiced", date(2026, 10, 5), month_start, month_end)
    assert not _include_in_report("canceled", date(2026, 10, 5), month_start, month_end)
    assert _include_in_report("canceled", date(2026, 11, 2), month_start, month_end)


def test_review_bucket_priority():
    assert _review_bucket(date(2026, 11, 4), 2026, 11) == REVIEW_CURRENT
    assert _review_bucket(date(2026, 10, 20), 2026, 11) == REVIEW_PRIOR
    assert _review_bucket(date(2026, 9, 1), 2026, 11) == REVIEW_OLDER
    assert _review_bucket(date(2025, 12, 15), 2026, 1) == REVIEW_PRIOR
