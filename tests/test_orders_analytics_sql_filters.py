"""SQL filter clauses for mintsoft_orders_analytics KPI loads."""

from __future__ import annotations

from unittest.mock import patch

from services.etl.mintsoft_orders_analytics_transform import orders_analytics_sql_filters


def test_year_and_client_go_to_sql() -> None:
    where_sql, params = orders_analytics_sql_filters(year="2026", client="LANDERS")
    assert "despatch_date >= make_date(:filter_year, 1, 1)" in where_sql
    assert "despatch_date < make_date(:filter_year_next, 1, 1)" in where_sql
    assert "UPPER(TRIM(client_shortname)) = :filter_client" in where_sql
    assert params["filter_year"] == 2026
    assert params["filter_year_next"] == 2027
    assert params["filter_client"] == "LANDERS"
    assert "filter_month" not in params


def test_month_stays_out_unless_requested() -> None:
    where_sql, params = orders_analytics_sql_filters(year="2026", month="July")
    assert "filter_month" not in params
    assert "EXTRACT(MONTH" not in where_sql

    where_sql, params = orders_analytics_sql_filters(
        year="2026", month="July", apply_month_period=True
    )
    assert params["filter_month"] == 7
    assert "EXTRACT(MONTH FROM despatch_date) = :filter_month" in where_sql


def test_year_all_lookback_bounds_despatch_date() -> None:
    with patch(
        "services.etl.mintsoft_orders_analytics_transform._year_all_lookback_years",
        return_value=2,
    ):
        where_sql, params = orders_analytics_sql_filters(year="All")
    assert "make_date(:despatch_from_year, 1, 1)" in where_sql
    assert "despatch_from_year" in params
    assert "filter_year" not in params


def test_year_all_lookback_disabled() -> None:
    with patch(
        "services.etl.mintsoft_orders_analytics_transform._year_all_lookback_years",
        return_value=0,
    ):
        where_sql, params = orders_analytics_sql_filters(year="All")
    assert "despatch_from_year" not in params
    assert "filter_year" not in params
    assert "despatch_date IS NOT NULL" in where_sql
