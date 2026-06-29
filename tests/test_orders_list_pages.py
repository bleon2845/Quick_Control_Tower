"""Tests for per-client Mintsoft Order/List page limits."""

from __future__ import annotations

import pytest

from services.api.orders_list import (
    CLIENT_MAX_PAGES,
    DEFAULT_MAX_PAGES_PER_CLIENT,
    format_client_pages_plan,
    get_max_pages_for_client,
)


@pytest.mark.parametrize(
    ("client_id", "expected"),
    [
        (7, 1),
        (11, 3),
        (15, 1),
        (42, 3),
        (45, 10),
        (49, 1),
        (52, 3),
        (53, 1),
        (54, 1),
        (56, 1),
        (57, 6),
        (59, 3),
        (99, DEFAULT_MAX_PAGES_PER_CLIENT),
    ],
)
def test_get_max_pages_for_client_mapping(client_id: int, expected: int) -> None:
    assert get_max_pages_for_client(client_id) == expected


def test_get_max_pages_for_client_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ETL_ORDERS_MAX_PAGES", "5")
    assert get_max_pages_for_client(45) == 5
    assert get_max_pages_for_client(7) == 5


def test_format_client_pages_plan() -> None:
    plan = format_client_pages_plan([7, 42, 99])
    assert plan == "7:1, 42:3, 99:3"


def test_client_max_pages_has_expected_keys() -> None:
    assert set(CLIENT_MAX_PAGES) == {7, 11, 15, 42, 45, 49, 52, 53, 54, 56, 57, 59}
