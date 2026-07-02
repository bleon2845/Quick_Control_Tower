"""Stable snapshot keys from filter params."""

from __future__ import annotations

import hashlib
from typing import Any

from api.app.services.finance.common import FinanceFilterParams
from api.app.services.kpi.common import KpiFilterParams

ModuleKey = str


def _hash_parts(**parts: str) -> str:
    raw = "|".join(f"{k}={v}" for k, v in sorted(parts.items()))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def finance_snapshot_key(params: FinanceFilterParams) -> str:
    return _hash_parts(
        module="finance",
        year=str(params.year),
        month=str(params.month),
        business_line=params.business_line,
        bdm=params.bdm,
        customer=params.customer,
    )


def finance_filter_json(params: FinanceFilterParams) -> dict[str, Any]:
    return {
        "year": params.year,
        "month": params.month,
        "businessLine": params.business_line,
        "bdm": params.bdm,
        "customer": params.customer,
    }


def kpi_snapshot_key_for_dataset(
    dataset: str,
    params: KpiFilterParams,
    *,
    tab: str = "total",
) -> str:
    return _hash_parts(
        module=dataset,
        year=params.year,
        month=params.month,
        period=params.period,
        client=params.client,
        tab=tab,
    )


def kpi_filter_json(params: KpiFilterParams, *, tab: str = "total") -> dict[str, Any]:
    return {
        "year": params.year,
        "month": params.month,
        "period": params.period,
        "client": params.client,
        "tab": tab,
    }
