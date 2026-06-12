"""Tests del filtro de fecha en sync_services_report_all."""

from __future__ import annotations

from services.etl.sync_services_report_all import fecha_solicitud_etl_upper_bound_sql


def test_fecha_solicitud_etl_upper_bound_excludes_today() -> None:
    clause = fecha_solicitud_etl_upper_bound_sql("Fecha de solicitud")
    assert clause == 's."Fecha de solicitud" < current_date'
