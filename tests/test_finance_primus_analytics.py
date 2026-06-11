"""Tests de sincronización primus_analytics."""

from __future__ import annotations

import pandas as pd
import pytest

from services.finance_primus_analytics import refresh_primus_analytics


def test_refresh_primus_analytics_replaces_table(monkeypatch: pytest.MonkeyPatch) -> None:
    df = pd.DataFrame(
        {
            "BOL#": ["B-1", "B-2", "B-3"],
            "Mode": ["LTL", "LTL", "FTL"],
            "BillTo Amount": ["100", "200", "300"],
            "Current Status": [
                "READY TO INVOICE",
                "DISPATCHED",
                "READY TO INVOICE",
            ],
        }
    )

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
        "services.finance_primus_analytics.ensure_primus_analytics_schema",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr("services.finance_primus_analytics.engine", FakeEngine())

    count = refresh_primus_analytics(df, eng=FakeEngine())
    assert count == 3
    sql_texts = " ".join(str(sql) for sql, _ in executed).lower()
    assert "truncate table primus_analytics" in sql_texts
    assert "insert into primus_analytics" in sql_texts
