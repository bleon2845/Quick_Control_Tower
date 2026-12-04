"""Festivos federales USA y día observado."""

from __future__ import annotations

from datetime import date

from qct.modules.yms.domain.us_holidays import us_federal_holidays


def _by_name(year: int) -> dict[str, date]:
    return {item.name: item.observed_on for item in us_federal_holidays(year)}


def test_us_holidays_2026() -> None:
    days = _by_name(2026)
    assert days["New Year's Day"] == date(2026, 1, 1)
    assert days["Martin Luther King Jr. Day"] == date(2026, 1, 19)
    assert days["Presidents' Day"] == date(2026, 2, 16)
    assert days["Memorial Day"] == date(2026, 5, 25)
    assert days["Juneteenth"] == date(2026, 6, 19)
    assert days["Independence Day"] == date(2026, 7, 3)  # Sat 4 → Fri 3
    assert days["Labor Day"] == date(2026, 9, 7)
    assert days["Columbus Day"] == date(2026, 10, 12)
    assert days["Veterans Day"] == date(2026, 11, 11)
    assert days["Thanksgiving Day"] == date(2026, 11, 26)
    assert days["Christmas Day"] == date(2026, 12, 25)


def test_us_holidays_2027_observed() -> None:
    days = _by_name(2027)
    assert days["New Year's Day"] == date(2027, 1, 1)
    assert days["Independence Day"] == date(2027, 7, 5)  # Sun 4 → Mon 5
    assert days["Christmas Day"] == date(2027, 12, 24)  # Sat 25 → Fri 24
    assert days["Juneteenth"] == date(2027, 6, 18)  # Sat 19 → Fri 18
    assert days["Veterans Day"] == date(2027, 11, 11)


def test_us_holidays_2028_observed() -> None:
    days = _by_name(2028)
    assert days["New Year's Day"] == date(2027, 12, 31)  # Sat 1 Jan 2028 → Fri 31 Dec 2027
    assert days["Independence Day"] == date(2028, 7, 4)
    assert days["Christmas Day"] == date(2028, 12, 25)
    assert days["Memorial Day"] == date(2028, 5, 29)
    assert days["Thanksgiving Day"] == date(2028, 11, 23)
