"""Tests for BDM-dependent analytics refresh after customer catalog updates."""

from __future__ import annotations


def test_bdm_refresh_skips_newcustomers_when_manual_source(monkeypatch) -> None:
    calls: list[str] = []

    monkeypatch.setattr(
        "services.finance_assigned_bdm_catalog.apply_assigned_bdm_catalog",
        lambda **kwargs: {"updated": 0, "inserted": 0, "backfilled": 0},
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.refresh_customer_inactive_bl_snapshot_for_periods",
        lambda *args, **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.inactive_snapshot_periods_for_sync",
        lambda *args, **kwargs: frozenset({(2026, 10)}),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.build_customer_analytics_long_from_quickbooks",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.save_customer_analytics_long",
        lambda *args, **kwargs: 10,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.build_customer_bl_analytics_long_from_quickbooks",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.save_customer_bl_analytics_long",
        lambda *args, **kwargs: 11,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.build_commercial_ytd_long_from_quickbooks",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.save_commercial_ytd_long",
        lambda *args, **kwargs: 12,
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_source.is_newcustomer_manual_source",
        lambda **kwargs: True,
    )

    def _fail_sync(**kwargs):
        calls.append("sync")
        raise AssertionError("must not sync new customers when source is manual")

    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.sync_missing_newcustomers_from_analytics",
        _fail_sync,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.refresh_newcustomer_by_bdm_from_scratch",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("must not rebuild new customers from scratch")
        ),
    )

    from services.finance_analytics_refresh import (
        refresh_bdm_dependent_analytics_from_scratch,
    )

    counts = refresh_bdm_dependent_analytics_from_scratch()
    assert counts["quickbooks_commercial_ytd"] == 12
    assert counts["quickbooks_newcustomer_by_bdm"] == 0
    assert counts["quickbooks_newcustomer_summary_by_bdm"] == 0
    assert "sync" not in calls


def test_bdm_refresh_adds_missing_newcustomers_without_scratch(monkeypatch) -> None:
    summary_periods: list[frozenset[tuple[int, int]]] = []
    bl_periods: list[frozenset[tuple[int, int]]] = []

    monkeypatch.setattr(
        "services.finance_assigned_bdm_catalog.apply_assigned_bdm_catalog",
        lambda **kwargs: {"updated": 0, "inserted": 0, "backfilled": 0},
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.refresh_customer_inactive_bl_snapshot_for_periods",
        lambda *args, **kwargs: 0,
    )
    monkeypatch.setattr(
        "services.finance_customer_inactive_bl.inactive_snapshot_periods_for_sync",
        lambda *args, **kwargs: frozenset({(2026, 10)}),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.build_customer_analytics_long_from_quickbooks",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_analytics.save_customer_analytics_long",
        lambda *args, **kwargs: 1,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.build_customer_bl_analytics_long_from_quickbooks",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_customer_bl_analytics.save_customer_bl_analytics_long",
        lambda *args, **kwargs: 2,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.build_commercial_ytd_long_from_quickbooks",
        lambda **kwargs: object(),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_commercial_ytd.save_commercial_ytd_long",
        lambda *args, **kwargs: 3,
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_source.is_newcustomer_manual_source",
        lambda **kwargs: False,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.sync_missing_newcustomers_from_analytics",
        lambda **kwargs: (2, frozenset({(2026, 3)})),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.refresh_newcustomer_by_bdm_from_scratch",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("must not rebuild new customers from scratch")
        ),
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_summary.refresh_newcustomer_summary_for_periods",
        lambda periods, **kwargs: summary_periods.append(frozenset(periods)) or 4,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_summary.refresh_newcustomer_summary_from_scratch",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("must not rebuild summary from scratch")
        ),
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_bl_distribution.refresh_newcustomer_bl_distribution_for_periods",
        lambda periods, **kwargs: bl_periods.append(frozenset(periods)) or 5,
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_bl_distribution.refresh_newcustomer_bl_distribution_from_scratch",
        lambda **kwargs: (_ for _ in ()).throw(
            AssertionError("must not rebuild BL distribution from scratch")
        ),
    )

    from services.finance_analytics_refresh import (
        refresh_bdm_dependent_analytics_from_scratch,
    )

    counts = refresh_bdm_dependent_analytics_from_scratch()
    assert counts["quickbooks_newcustomer_by_bdm"] == 2
    assert counts["quickbooks_newcustomer_summary_by_bdm"] == 4
    assert counts["quickbooks_newcustomer_bl_distribution"] == 5
    assert summary_periods == [frozenset({(2026, 3)})]
    assert bl_periods == [frozenset({(2026, 3)})]
