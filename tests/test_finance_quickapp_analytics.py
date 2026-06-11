"""Tests de agregación y sincronización quickapp_analytics."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_quickapp_analytics import (
    build_quickapp_analytics_summary,
    refresh_quickapp_analytics,
)


def _sample_snapshot() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "services_lines_name": "FLORIDA LOCAL INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FACTURADO",
                "Invoicing status": "Invoiced",
                "Precio Total": 100.0,
            },
            {
                "services_lines_name": "FLORIDA LOCAL INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FACTURADO",
                "Invoicing status": "Invoiced",
                "Precio Total": 50.0,
            },
            {
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "LTL",
                "Estado": "ASIGNADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 200.0,
            },
        ]
    )


def test_build_quickapp_analytics_summary_groups_dimensions() -> None:
    summary = build_quickapp_analytics_summary(_sample_snapshot())
    assert len(summary) == 2

    florida = summary.loc[
        summary["services_lines_name"] == "FLORIDA LOCAL INLAND FREIGHT"
    ].iloc[0]
    assert florida["tipo_servicio"] == "FTL"
    assert florida["estado"] == "FACTURADO"
    assert florida["invoicing_status"] == "Invoiced"
    assert florida["precio_total"] == 150.0
    assert florida["row_count"] == 2


def test_refresh_quickapp_analytics_replaces_table(monkeypatch: pytest.MonkeyPatch) -> None:
    executed: list[tuple[object, object | None]] = []

    class FakeConn:
        def execute(self, sql, params=None):
            executed.append((sql, params))
            return None

    class FakeBegin:
        def __enter__(self):
            return FakeConn()

        def __exit__(self, *args):
            return False

    class FakeEngine:
        def begin(self):
            return FakeBegin()

        def connect(self):
            class _Ctx:
                def __enter__(self):
                    return FakeConn()

                def __exit__(self, *args):
                    return False

            return _Ctx()

    monkeypatch.setattr(
        "services.finance_quickapp_analytics.ensure_quickapp_analytics_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "services.finance_quickapp_analytics.load_all_services_snapshot",
        lambda **_k: _sample_snapshot(),
    )
    monkeypatch.setattr("services.finance_quickapp_analytics.engine", FakeEngine())

    count = refresh_quickapp_analytics(eng=FakeEngine())
    assert count == 2
    sql_texts = " ".join(str(sql) for sql, _ in executed).lower()
    assert "truncate table quickapp_analytics" in sql_texts
    assert "insert into quickapp_analytics" in sql_texts
