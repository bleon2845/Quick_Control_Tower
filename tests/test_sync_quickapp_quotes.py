"""Tests for quickapp_quotes BL derivation and ETL filters."""

from __future__ import annotations

from services.etl.sync_quickapp_quotes import _build_source_query
from services.finance_bl_lines import BL_DRAYAGE
from services.finance_quickapp_quotes import (
    BL_DISTRIBUTION,
    BL_LOCAL,
    FLORIDA_LOCAL_INLAND_FREIGHT,
    INTERSTATE_DRAYAGE_SERVICE_TYPE,
    INTERSTATE_INLAND_FREIGHT,
    quickapp_quotes_source_where_sql,
    resolve_quickapp_quote_bl,
)


def test_resolve_quickapp_quote_bl_interstate_drayage() -> None:
    assert (
        resolve_quickapp_quote_bl(
            INTERSTATE_INLAND_FREIGHT,
            INTERSTATE_DRAYAGE_SERVICE_TYPE,
        )
        == BL_DRAYAGE
    )


def test_resolve_quickapp_quote_bl_florida_distribution() -> None:
    assert (
        resolve_quickapp_quote_bl(
            FLORIDA_LOCAL_INLAND_FREIGHT,
            "DISTRIBUTION",
        )
        == BL_DISTRIBUTION
    )


def test_resolve_quickapp_quote_bl_florida_local() -> None:
    assert (
        resolve_quickapp_quote_bl(
            FLORIDA_LOCAL_INLAND_FREIGHT,
            "DEDICATED",
        )
        == BL_LOCAL
    )


def test_resolve_quickapp_quote_bl_florida_ftl() -> None:
    assert resolve_quickapp_quote_bl(FLORIDA_LOCAL_INLAND_FREIGHT, "FTL") == BL_LOCAL


def test_quickapp_quotes_source_where_sql() -> None:
    sql = quickapp_quotes_source_where_sql(year=2026, month=3)
    assert FLORIDA_LOCAL_INLAND_FREIGHT in sql
    assert INTERSTATE_INLAND_FREIGHT in sql
    assert INTERSTATE_DRAYAGE_SERVICE_TYPE in sql
    assert "make_date(2026, 3, 1)" in sql
    assert "quote_date" in sql


def test_build_source_query_includes_filters() -> None:
    query = _build_source_query("public", "quotations_report_all", year=2026, month=6)
    sql = str(query)
    assert "service_line" in sql
    assert "service_type" in sql
    assert ":florida_line" in sql
    assert ":interstate_line" in sql
    assert ":interstate_service_type" in sql
    assert "quote_date" in sql
    assert "make_date" in sql
    assert "to_jsonb(s)" in sql
    assert query.compile().params["florida_line"] == FLORIDA_LOCAL_INLAND_FREIGHT
    assert query.compile().params["interstate_line"] == INTERSTATE_INLAND_FREIGHT
    assert query.compile().params["interstate_service_type"] == INTERSTATE_DRAYAGE_SERVICE_TYPE
