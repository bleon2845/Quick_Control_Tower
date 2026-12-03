"""raw.mintsoft_order: RawStoreError aborta; errores de API por cliente no."""

from __future__ import annotations

import pytest

from qct.modules.warehouse.infrastructure.raw_store import RawStoreError
from services.etl import sync_mintsoft_orders as sync_orders


class _BrokenEngine:
    def begin(self):
        raise RuntimeError("conexión rota")


class _CountingConn:
    def __enter__(self):
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def execute(self, q: object, *args: object, **kwargs: object) -> object:
        return type("R", (), {"scalar": lambda self: 0})()


class _OkEngine:
    def connect(self):
        return _CountingConn()


def test_raw_store_failure_raises_raw_store_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sync_orders, "engine", _BrokenEngine())
    with pytest.raises(RawStoreError):
        sync_orders.upsert_raw_mintsoft_order(
            [{"ID": 1, "_requested_client_id": 9}]
        )


def test_raw_store_skips_orders_without_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sync_orders, "engine", _BrokenEngine())
    assert sync_orders.upsert_raw_mintsoft_order([{"Reference": "x"}]) == 0


def _patch_run_sync_base(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    calls: list[object] = []

    monkeypatch.setattr(sync_orders, "require_warehouse_relations", lambda *a, **k: None)
    monkeypatch.setattr(sync_orders, "get_etl_order_client_ids", lambda: [1, 2])
    monkeypatch.setattr(
        sync_orders,
        "resolve_etl_orders_date_range",
        lambda **kwargs: ({}, False, 0, "none"),
    )
    monkeypatch.setattr(sync_orders, "describe_etl_orders_date_range", lambda *a, **k: "")
    monkeypatch.setattr(sync_orders, "format_client_pages_plan", lambda ids: "")
    monkeypatch.setattr(sync_orders, "upsert_order_detail_rows", lambda *a, **k: 0)
    monkeypatch.setattr(sync_orders, "upsert_order_namevalue_rows", lambda *a, **k: 0)
    monkeypatch.setattr(sync_orders, "backfill_orders_list_client_short_names", lambda *a, **k: 0)
    monkeypatch.setattr(sync_orders, "load_mintsoft_client_shortname_lookup", lambda *a, **k: {})
    monkeypatch.setattr(sync_orders, "refresh_mintsoft_orders_analytics", lambda *a, **k: 0)
    monkeypatch.setattr(
        sync_orders,
        "register_etl_sync",
        lambda *a, **k: calls.append(("register", k.get("status"))),
    )
    monkeypatch.setattr(sync_orders, "engine", _OkEngine())
    return calls


def test_run_sync_aborts_when_raw_store_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _patch_run_sync_base(monkeypatch)
    monkeypatch.setattr(
        sync_orders,
        "fetch_orders_for_client_ids",
        lambda *a, **k: [{"ID": 10, "_requested_client_id": 1}],
    )

    def boom(orders: list[dict[str, object]]) -> int:
        raise RawStoreError("raw caído")

    monkeypatch.setattr(sync_orders, "upsert_raw_mintsoft_order", boom)

    with pytest.raises(RawStoreError):
        sync_orders.run_sync(triggered_by="test")
    assert ("register", "error") in calls


def test_run_sync_continues_when_api_client_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """fetch omite un cliente fallido y la corrida sigue (sin RawStoreError)."""
    calls = _patch_run_sync_base(monkeypatch)

    def fake_fetch(client_ids: list[int], **kwargs: object) -> list[dict[str, object]]:
        # Cliente 2 falló en API; solo llegan filas del cliente 1.
        return [{"ID": 10, "_requested_client_id": 1, "OrderItems": []}]

    def fake_raw(orders: list[dict[str, object]]) -> int:
        calls.append(("raw", len(orders)))
        return len(orders)

    def fake_frames(orders: list[dict[str, object]]) -> dict[str, object]:
        import pandas as pd

        return {
            "orders_detail": pd.DataFrame(),
            "order_namevalues": pd.DataFrame(),
        }

    monkeypatch.setattr(sync_orders, "fetch_orders_for_client_ids", fake_fetch)
    monkeypatch.setattr(sync_orders, "upsert_raw_mintsoft_order", fake_raw)
    monkeypatch.setattr(sync_orders, "build_orders_dataframes_from_order_list", fake_frames)

    assert sync_orders.run_sync(triggered_by="test") == 0
    assert ("raw", 1) in calls
    assert ("register", "success") in calls
