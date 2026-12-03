"""Warehouse B2: scripts numerados + require_relations (sin DDL runtime)."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy.engine import Engine

from qct.core.db.schema_guard import SchemaMissingError, reset_schema_guard_cache
from services.warehouse_schema_requirements import (
    ALL_WAREHOUSE_REQUIREMENT_GROUPS,
    MINTSOFT_CLIENT,
    require_warehouse_relations,
)
from tests.integration.db import execute_sql_file

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "scripts"

# Orden del inventario Warehouse (B2 ronda 1). Incluye ALTER/índices y 056 rebuild.
_WAREHOUSE_SCRIPTS: tuple[str, ...] = (
    "009_mintsoft_client.sql",
    "012_mintsoft_asn_list.sql",
    "013_mintsoft_asn_list_columns.sql",
    "014_mintsoft_asn_list_indexes.sql",
    "015_mintsoft_asn_analytics.sql",
    "124_ops_create_layer_schemas.sql",
    "125_warehouse_raw_mintsoft_asn.sql",
    "126_warehouse_move_asn_to_layers.sql",
    "016_mintsoft_orders_list.sql",
    "017_mintsoft_orders_list_indexes.sql",
    "018_mintsoft_orders_namevalues_list.sql",
    "019_mintsoft_orders_analytics.sql",
    "127_warehouse_raw_mintsoft_order.sql",
    "128_warehouse_move_orders_to_layers.sql",
    "050_mintsoft_orders_download_validation.sql",
    "051_outbound_monthly_kpi_layers.sql",
    "052_mintsoft_asn_download_validation.sql",
    "053_inbound_monthly_kpi_layers.sql",
    "055_mintsoft_orders_new.sql",
    "056_mintsoft_orders_new_rebuild.sql",
    "057_mintsoft_orders_new_add_lastupdated.sql",
    "058_mintsoft_orders_new_item_sku_numeric.sql",
    "059_outbound_monthly_ontime_overrides.sql",
    "060_mintsoft_orders_new_operational_metrics.sql",
    "061_operational_overview_snapshots.sql",
    "077_kpi_in_full.sql",
    "078_kpi_in_full_order.sql",
    "079_kpi_in_full_despatch_date.sql",
    "087_warehouse_storage.sql",
    "088_warehouse_storage_etl_date.sql",
    "089_warehouse_location.sql",
    "102_operational_overview_snapshot_status.sql",
    "109_kpi_on_time.sql",
    "119_finance_warehouse_storage_etl_pk.sql",
    "129_warehouse_move_overview_to_analytics.sql",
    "130_warehouse_move_kpi_layers.sql",
    "131_warehouse_raw_mintsoft_location.sql",
    "132_warehouse_move_storage.sql",
)

pytestmark = pytest.mark.integration


def _apply_warehouse_scripts(engine: Engine) -> None:
    for name in _WAREHOUSE_SCRIPTS:
        path = _SCRIPTS / name
        assert path.is_file(), f"Falta script {name}"
        execute_sql_file(engine, path)


def test_warehouse_scripts_satisfy_require_relations(fresh_db: Engine) -> None:
    reset_schema_guard_cache()
    with pytest.raises(SchemaMissingError) as missing:
        require_warehouse_relations(fresh_db, MINTSOFT_CLIENT)
    assert "Falta public.mintsoft_client" in str(missing.value)
    assert "scripts/migrate.py --apply" in str(missing.value)

    _apply_warehouse_scripts(fresh_db)
    reset_schema_guard_cache()
    for group in ALL_WAREHOUSE_REQUIREMENT_GROUPS:
        require_warehouse_relations(fresh_db, group)
