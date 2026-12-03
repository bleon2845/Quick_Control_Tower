"""ensure_warehouse_billing_schema solo verifica relaciones: no ejecuta DDL."""

from __future__ import annotations

import pytest

from services import finance_warehouse_schema as schema


def test_billing_schema_only_requires_relations(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[object, tuple[str, ...]]] = []
    monkeypatch.setattr(
        schema, "require_relations", lambda eng, rels: calls.append((eng, tuple(rels)))
    )
    sentinel = object()
    schema.ensure_warehouse_billing_schema(sentinel)  # type: ignore[arg-type]
    assert calls == [(sentinel, schema.WAREHOUSE_BILLING_RELATIONS)]
    assert "analytics.asn_line" in schema.WAREHOUSE_BILLING_RELATIONS
    assert "analytics.storage_location_snapshot" in schema.WAREHOUSE_BILLING_RELATIONS
    assert "public.warehouse_storage_location" not in schema.WAREHOUSE_BILLING_RELATIONS
    assert not hasattr(schema, "_SCRIPTS")
