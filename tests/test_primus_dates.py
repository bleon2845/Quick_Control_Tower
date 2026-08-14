"""Tests de helpers de fechas Primus."""

from datetime import date

from services.api.primus_dates import iter_month_chunks, last_n_days_range, ytd_date_range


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
