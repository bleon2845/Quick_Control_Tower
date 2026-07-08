"""Tests de agregación y sincronización quickapp_analytics."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_quickapp_analytics import (
    build_quickapp_analytics_summary,
    refresh_quickapp_analytics_for_period,
)
from services.finance_quickapp_service_classification import (
    build_service_classification_records,
    refresh_quickapp_service_classification_for_period,
)
from services.finance_services_summary import (
    _snapshot_service_id,
    filter_quickapp_for_analysis_period,
    filter_services_through_yesterday,
)


def _sample_used() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "services_lines_name": "FLORIDA LOCAL INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 100.0,
            },
            {
                "services_lines_name": "FLORIDA LOCAL INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 50.0,
            },
            {
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "LTL",
                "Estado": "ASIGNADO",
                "Invoicing status": "Pending approval",
                "Precio Total": 200.0,
            },
        ]
    )


def test_build_quickapp_analytics_summary_groups_dimensions() -> None:
    summary = build_quickapp_analytics_summary(_sample_used())
    assert len(summary) == 2

    florida = summary.loc[
        summary["services_lines_name"] == "FLORIDA LOCAL INLAND FREIGHT"
    ].iloc[0]
    assert florida["tipo_servicio"] == "FTL"
    assert florida["estado"] == "FINALIZADO"
    assert florida["invoicing_status"] == "To be invoiced"
    assert florida["precio_total"] == 150.0
    assert florida["row_count"] == 2


def test_build_service_classification_records() -> None:
    annotated = pd.DataFrame(
        [
            {
                "service_id": "S-1",
                "fecha_solicitud": "2026-03-01",
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 500.0,
                "Fila resumen (BL)": "FTL",
                "Columna resumen": "APROBADO NO FACTURADO",
            },
            {
                "service_id": "S-2",
                "fecha_solicitud": "2026-03-02",
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "UNKNOWN",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 100.0,
                "Fila resumen (BL)": None,
                "Columna resumen": None,
            },
        ]
    )
    records = build_service_classification_records(annotated, year=2026, month=3)
    assert len(records) == 2
    assert records[0]["included_in_budget_compliance"] is True
    assert records[1]["included_in_budget_compliance"] is False


def test_filter_quickapp_for_analysis_period_month_and_yesterday() -> None:
    df = pd.DataFrame(
        {
            "service_id": ["A", "B", "C", "D"],
            "fecha_solicitud": [
                "2026-06-09",
                "2026-06-10",
                "2026-06-11",
                "2026-05-31",
            ],
        }
    )
    filtered = filter_quickapp_for_analysis_period(
        df,
        year=2026,
        month=6,
        as_of="2026-06-11",
    )
    assert filtered["service_id"].tolist() == ["A", "B"]


def test_filter_quickapp_for_analysis_period_utc_aware_fecha() -> None:
    df = pd.DataFrame(
        {
            "service_id": ["A", "B", "C"],
            "fecha_solicitud": pd.to_datetime(
                [
                    "2026-06-10 15:00:00",
                    "2026-06-11 08:00:00",
                    "2026-06-09 12:00:00",
                ],
                utc=True,
            ),
        }
    )
    filtered = filter_quickapp_for_analysis_period(
        df,
        year=2026,
        month=6,
        as_of="2026-06-11",
    )
    assert filtered["service_id"].tolist() == ["A", "C"]


def test_filter_services_through_yesterday_utc_aware_fecha() -> None:
    df = pd.DataFrame(
        {
            "service_id": ["A", "B"],
            "fecha_solicitud": pd.to_datetime(
                ["2026-06-10 23:59:00", "2026-06-11 00:00:00"],
                utc=True,
            ),
        }
    )
    filtered = filter_services_through_yesterday(df, as_of="2026-06-11")
    assert filtered["service_id"].tolist() == ["A"]


def test_refresh_quickapp_analytics_for_period(monkeypatch: pytest.MonkeyPatch) -> None:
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
    monkeypatch.setattr("services.finance_quickapp_analytics.engine", FakeEngine())

    used = _sample_used()
    used["fecha_solicitud"] = "2026-03-15"
    count = refresh_quickapp_analytics_for_period(
        used,
        year=2026,
        month=3,
        as_of="2026-03-20",
        eng=FakeEngine(),
    )
    assert count == 2
    sql_texts = " ".join(str(sql) for sql, _ in executed).lower()
    assert "delete from quickapp_analytics" in sql_texts
    assert "insert into quickapp_analytics" in sql_texts


def test_refresh_quickapp_service_classification_for_period(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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

    monkeypatch.setattr(
        "services.finance_quickapp_service_classification.ensure_quickapp_service_classification_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "services.finance_quickapp_service_classification.engine",
        FakeEngine(),
    )

    annotated = pd.DataFrame(
        [
            {
                "service_id": "S-1",
                "fecha_solicitud": "2026-03-01",
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 500.0,
                "Fila resumen (BL)": "FTL",
                "Columna resumen": "APROBADO NO FACTURADO",
            }
        ]
    )
    count = refresh_quickapp_service_classification_for_period(
        annotated,
        year=2026,
        month=3,
        as_of="2026-03-20",
        eng=FakeEngine(),
    )
    assert count == 1
    sql_texts = " ".join(str(sql) for sql, _ in executed).lower()
    assert "delete from quickapp_service_classification" in sql_texts
    assert "insert into quickapp_service_classification" in sql_texts


def test_snapshot_service_id_from_bi_smart_payload() -> None:
    assert _snapshot_service_id({"ID Servicio": 987654}) == "987654"
    assert _snapshot_service_id({"services_id": "legacy"}) == "legacy"


def test_filter_services_through_yesterday() -> None:
    df = pd.DataFrame(
        {
            "service_id": ["A", "B", "C"],
            "fecha_solicitud": [
                "2026-06-09",
                "2026-06-10",
                "2026-06-11",
            ],
        }
    )
    filtered = filter_services_through_yesterday(df, as_of="2026-06-11")
    assert filtered["service_id"].tolist() == ["A", "B"]


def test_refresh_quickapp_service_classification_excludes_today(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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

    monkeypatch.setattr(
        "services.finance_quickapp_service_classification.ensure_quickapp_service_classification_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "services.finance_quickapp_service_classification.engine",
        FakeEngine(),
    )

    annotated = pd.DataFrame(
        [
            {
                "service_id": "S-old",
                "fecha_solicitud": "2026-06-10",
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 100.0,
                "Fila resumen (BL)": "FTL",
                "Columna resumen": "APROBADO NO FACTURADO",
            },
            {
                "service_id": "S-today",
                "fecha_solicitud": "2026-06-11",
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 200.0,
                "Fila resumen (BL)": "FTL",
                "Columna resumen": "APROBADO NO FACTURADO",
            },
        ]
    )
    count = refresh_quickapp_service_classification_for_period(
        annotated,
        year=2026,
        month=6,
        as_of="2026-06-11",
        eng=FakeEngine(),
    )
    assert count == 1
    insert_batches = [
        params
        for sql, params in executed
        if isinstance(params, list) and params and "service_id" in params[0]
    ]
    assert insert_batches[0][0]["service_id"] == "S-old"


def test_refresh_quickapp_analytics_excludes_today(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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

    monkeypatch.setattr(
        "services.finance_quickapp_analytics.ensure_quickapp_analytics_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr("services.finance_quickapp_analytics.engine", FakeEngine())

    used = pd.DataFrame(
        [
            {
                "fecha_solicitud": "2026-06-10",
                "services_lines_name": "FLORIDA LOCAL INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 100.0,
            },
            {
                "fecha_solicitud": "2026-06-11",
                "services_lines_name": "FLORIDA LOCAL INLAND FREIGHT",
                "Tipo de Servicio": "FTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 200.0,
            },
        ]
    )
    count = refresh_quickapp_analytics_for_period(
        used,
        year=2026,
        month=6,
        as_of="2026-06-11",
        eng=FakeEngine(),
    )
    assert count == 1


def test_build_income_matrix_summary_skips_empty_precio_total() -> None:
    from services.finance_services_summary import (
        annotate_bi_smart_classification,
        build_income_matrix_summary,
    )

    df = pd.DataFrame(
        [
            {
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "LTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": "",
            },
            {
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "LTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": 150.0,
            },
        ]
    )
    annotated = annotate_bi_smart_classification(df)
    used = annotated[
        annotated["Fila resumen (BL)"].notna() & annotated["Columna resumen"].notna()
    ]
    matrix = build_income_matrix_summary(used)
    assert matrix.loc["LTL", "APROBADO NO FACTURADO"] == 150.0


def test_build_service_classification_records_skips_empty_precio_total() -> None:
    annotated = pd.DataFrame(
        [
            {
                "service_id": "svc-empty",
                "fecha_solicitud": "2026-06-01",
                "services_lines_name": "INTERSTATE INLAND FREIGHT",
                "Tipo de Servicio": "LTL",
                "Estado": "FINALIZADO",
                "Invoicing status": "To be invoiced",
                "Precio Total": "",
                "Fila resumen (BL)": "LTL",
                "Columna resumen": "APROBADO NO FACTURADO",
            }
        ]
    )
    records = build_service_classification_records(annotated, year=2026, month=6)
    assert records == []
