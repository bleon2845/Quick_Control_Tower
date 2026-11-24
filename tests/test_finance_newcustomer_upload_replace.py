"""Tests for manual new-customer upload replace semantics."""

from __future__ import annotations

from unittest.mock import MagicMock

import pandas as pd

from services.finance_quickbooks_newcustomer_by_bdm import (
    upsert_newcustomer_by_bdm_upload_rows,
)


def test_upload_replaces_table_and_rebuilds_derived_tables(monkeypatch) -> None:
    upload_df = pd.DataFrame(
        [
            {
                "NAME CUSTOMER": "Alpha Corp",
                "BDM": "CORPORATIVO",
                "YEAR": 2026,
                "MONTH": 6,
                "AMOUNT": 1500.0,
            }
        ]
    )
    conn = MagicMock()
    begin_ctx = MagicMock()
    begin_ctx.__enter__ = MagicMock(return_value=conn)
    begin_ctx.__exit__ = MagicMock(return_value=False)
    db = MagicMock()
    db.begin.return_value = begin_ctx

    summary_refresh = MagicMock(return_value=1)
    bl_refresh = MagicMock(return_value=1)
    set_manual = MagicMock()
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.engine",
        db,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.ensure_quickbooks_newcustomer_by_bdm_schema",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_by_bdm.bulk_upsert_records",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        "services.finance_quickbooks_newcustomer_summary.refresh_newcustomer_summary_from_scratch",
        summary_refresh,
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_bl_distribution.refresh_newcustomer_bl_distribution_from_scratch",
        bl_refresh,
    )
    monkeypatch.setattr(
        "services.finance_newcustomer_source.set_newcustomer_source_manual",
        set_manual,
    )

    count = upsert_newcustomer_by_bdm_upload_rows(upload_df, eng=db)
    assert count == 1
    statements = [str(call.args[0]) for call in conn.execute.call_args_list if call.args]
    delete_at = next(
        index
        for index, sql in enumerate(statements)
        if "DELETE FROM quickbooks_newcustomer_by_bdm" in sql
    )
    assert delete_at > 0
    summary_refresh.assert_called_once_with(eng=db)
    bl_refresh.assert_called_once_with(eng=db)
    set_manual.assert_called_once_with(eng=db)
