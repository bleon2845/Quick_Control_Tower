"""Cliente Reports API de QuickBooks Online."""

from __future__ import annotations

from datetime import date
from typing import Any
from urllib.parse import urlencode

import requests

from services.api.quickbooks_auth import (
    get_quickbooks_access_token,
    invalidate_quickbooks_access_token,
)
from services.quickbooks_config import (
    REPORT_PROFIT_AND_LOSS,
    QuickbooksCompany,
    QuickbooksSettings,
)

_REPORT_TIMEOUT_S = 120


class QuickbooksReportError(RuntimeError):
    """Fallo al leer un reporte de QuickBooks Online."""


def _report_url(
    settings: QuickbooksSettings,
    company: QuickbooksCompany,
    report_name: str,
) -> str:
    return (
        f"{settings.api_base_url}/v3/company/{company.realm_id}/reports/{report_name}"
    )


def fetch_quickbooks_report(
    settings: QuickbooksSettings,
    company: QuickbooksCompany,
    *,
    report_name: str,
    start_date: date,
    end_date: date,
) -> dict[str, Any]:
    """GET /v3/company/{realmId}/reports/{report_name}."""
    params: dict[str, str] = {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "accounting_method": settings.accounting_method,
        "minorversion": settings.minor_version,
    }
    if report_name == REPORT_PROFIT_AND_LOSS:
        params["summarize_column_by"] = "Month"

    url = _report_url(settings, company, report_name)
    last_error: Exception | None = None
    for attempt in range(2):
        token = get_quickbooks_access_token(settings, company)
        response = requests.get(
            url,
            params=params,
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {token}",
            },
            timeout=_REPORT_TIMEOUT_S,
        )
        if response.status_code == 401 and attempt == 0:
            invalidate_quickbooks_access_token(company.realm_id)
            last_error = QuickbooksReportError(
                f"QuickBooks 401 en {report_name} ({company.entity}); reintentando token."
            )
            continue
        try:
            payload = response.json()
        except Exception as exc:
            query = urlencode(params)
            raise QuickbooksReportError(
                f"QuickBooks reporte JSON inválido (HTTP {response.status_code}) "
                f"{url}?{query}: {response.text[:400]}"
            ) from exc
        if response.status_code >= 400:
            raise QuickbooksReportError(
                f"QuickBooks reporte falló (HTTP {response.status_code}) "
                f"para {company.entity} / {report_name}: {payload}"
            )
        if not isinstance(payload, dict):
            raise QuickbooksReportError(
                f"QuickBooks reporte inesperado para {company.entity}: {type(payload)}"
            )
        return payload

    raise last_error or QuickbooksReportError(
        f"QuickBooks reporte falló para {company.entity} / {report_name}."
    )
