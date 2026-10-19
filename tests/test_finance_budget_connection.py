"""Tests de carga de presupuesto tolerante a fallos de conexión."""

from __future__ import annotations

import pytest
from sqlalchemy.exc import OperationalError

from services.finance_budget import load_budget_for_period, load_budget_ytd_by_bl


def test_load_budget_for_period_returns_empty_on_operational_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fail_schema(*_args, **_kwargs) -> None:
        raise OperationalError("SELECT 1", {}, Exception("could not translate host name"))

    monkeypatch.setattr("services.finance_budget.ensure_budget_schema", _fail_schema)

    result = load_budget_for_period(year=2026, month=5)

    assert result == {}


def test_load_budget_ytd_by_bl_returns_empty_on_operational_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fail_schema(*_args, **_kwargs) -> None:
        raise OperationalError("SELECT 1", {}, Exception("could not translate host name"))

    monkeypatch.setattr("services.finance_budget.ensure_budget_schema", _fail_schema)

    result = load_budget_ytd_by_bl(year=2026, through_month=10)

    assert result == {}
