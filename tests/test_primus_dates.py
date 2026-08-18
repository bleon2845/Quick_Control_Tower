"""Tests de helpers de fechas Primus."""

from datetime import date

from services.api.primus_dates import (
    current_month_range,
    iter_month_chunks,
    last_n_days_range,
    month_range,
    ytd_date_range,
)


def test_last_n_days_range() -> None:
    assert last_n_days_range(days=3, today=date(2026, 8, 11)) == ("2026-08-09", "2026-08-11")


def test_ytd_date_range() -> None:
    assert ytd_date_range(year=2026, today=date(2026, 8, 11)) == (
        date(2026, 1, 1),
        date(2026, 8, 11),
    )


def test_iter_month_chunks() -> None:
    chunks = list(iter_month_chunks(date(2026, 1, 1), date(2026, 3, 15)))
    assert chunks == [
        (date(2026, 1, 1), date(2026, 1, 31)),
        (date(2026, 2, 1), date(2026, 2, 28)),
        (date(2026, 3, 1), date(2026, 3, 15)),
    ]


def test_current_month_range() -> None:
    start, end = current_month_range(today=date(2026, 8, 18))
    assert start == date(2026, 8, 1)
    assert end == date(2026, 8, 18)


def test_month_range_past_and_current() -> None:
    m_start, m_end = month_range(2026, 7, today=date(2026, 8, 18))
    assert m_start == date(2026, 7, 1)
    assert m_end == date(2026, 7, 31)

    c_start, c_end = month_range(2026, 8, today=date(2026, 8, 18))
    assert c_start == date(2026, 8, 1)
    assert c_end == date(2026, 8, 18)
