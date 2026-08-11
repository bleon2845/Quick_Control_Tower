"""QCT-2026-07: BI Smart schema/table must be safe identifiers + allowlisted."""

from __future__ import annotations

import pytest

from services.secrets_env import (
    ALLOWED_BI_SMART_SOURCE_TABLES,
    require_safe_sql_identifier,
    sanitize_bi_smart_source_relation,
)


def test_allowed_source_tables() -> None:
    assert "services_report_all" in ALLOWED_BI_SMART_SOURCE_TABLES
    assert "quotations_report_all" in ALLOWED_BI_SMART_SOURCE_TABLES


def test_require_safe_sql_identifier_accepts_simple_names() -> None:
    assert require_safe_sql_identifier("Public", label="schema") == "public"
    assert require_safe_sql_identifier("services_report_all", label="table") == "services_report_all"


@pytest.mark.parametrize(
    "value",
    [
        'public"; drop table x;--',
        "public.foo",
        "1bad",
        "",
        "has-dash",
        "space name",
    ],
)
def test_require_safe_sql_identifier_rejects_injection(value: str) -> None:
    with pytest.raises(RuntimeError, match="Invalid SQL"):
        require_safe_sql_identifier(value, label="schema")


def test_sanitize_bi_smart_source_relation_ok() -> None:
    assert sanitize_bi_smart_source_relation("public", "services_report_all") == (
        "public",
        "services_report_all",
    )
    assert sanitize_bi_smart_source_relation("PUBLIC", "Quotations_Report_All") == (
        "public",
        "quotations_report_all",
    )


def test_sanitize_bi_smart_source_relation_rejects_unknown_table() -> None:
    with pytest.raises(RuntimeError, match="not allowed"):
        sanitize_bi_smart_source_relation("public", "budget")


def test_build_source_query_rejects_malicious_identifiers() -> None:
    from services.etl.sync_services_report_all import _build_source_query

    with pytest.raises(RuntimeError):
        _build_source_query('public"; DROP TABLE app_users;--', "services_report_all")
