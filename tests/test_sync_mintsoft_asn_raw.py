"""raw.mintsoft_asn: un fallo al guardar el payload aborta la corrida con RawStoreError."""

from __future__ import annotations

import pytest

from qct.modules.warehouse.infrastructure.raw_store import RawStoreError
from services.etl import sync_mintsoft_asn as sync_asn


class _BrokenEngine:
    def begin(self):
        raise RuntimeError("conexión rota")


def test_raw_store_failure_raises_raw_store_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sync_asn, "engine", _BrokenEngine())
    with pytest.raises(RawStoreError):
        sync_asn.upsert_raw_mintsoft_asn([{"ID": 1}], client_id=9)


def test_raw_store_skips_payloads_without_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sync_asn, "engine", _BrokenEngine())
    assert sync_asn.upsert_raw_mintsoft_asn([{"Reference": "x"}], client_id=9) == 0
