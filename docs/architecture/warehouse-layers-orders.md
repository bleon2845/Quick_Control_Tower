# Capas Warehouse — ronda 2: Outbound histórico (orders)

Inventario (Paso 0) antes de mover:
- `public.mintsoft_orders_list` → `staging.mintsoft_order_line`
- `public.mintsoft_orders_namevalues_list` → `staging.mintsoft_order_namevalue`
- `public.mintsoft_orders_analytics` → `analytics.order_line`
- nuevo: `raw.mintsoft_order`

Fecha: 2026-12-02. Misma receta que el piloto ASN (`warehouse-layers-asn.md`).

## Resumen

| Objeto hoy | Destino | Escritores | Lectores warehouse | Contract pendiente (vista) |
|---|---|---|---|---|
| (nuevo) | `raw.mintsoft_order` | `sync_mintsoft_orders` | — | — |
| `mintsoft_orders_list` | `staging.mintsoft_order_line` | sync (UPSERT), shortname backfill (UPDATE) | orders_new SELECT, OO hourly, transform | finance_fulfillment |
| `mintsoft_orders_namevalues_list` | `staging.mintsoft_order_namevalue` | sync (UPSERT) | transform SELECT | — |
| `mintsoft_orders_analytics` | `analytics.order_line` | transform INSERT/UPDATE | outbound layers, kpi_in_full, orders_new SELECT, KPI API vía transform | finance_warehouse_* |

**TRUNCATE / COPY / pandas.to_sql** sobre estas tres tablas: **ninguno**.
(`mintsoft_orders_new` sí hace TRUNCATE/DELETE — fuera de alcance.)

**Índices que viajan con SET SCHEMA** (no se recrean en 128): list → `idx_mintsoft_orders_list_*` (017); namevalues → `idx_mintsoft_orders_namevalues_client` (018); analytics → `idx_mintsoft_orders_analytics_*` (019) + columnas de 070. PK/UNIQUE se mueven con la tabla.

**pg_depend:** en base de pruebas, tras 016–019, no hay vistas de usuario aparte de las MV 045 (retiradas del `--check`). Tras 128, las vistas `public.*` dependen de staging/analytics (se valida en integración).

## `mintsoft_orders_list`

| archivo:línea | módulo | operación | tras capas |
|---|---|---|---|
| `services/etl/sync_mintsoft_orders.py:186` | warehouse/ETL | UPSERT | → staging |
| `services/etl/mintsoft_client_shortname_lookup.py:53` | warehouse/ETL | UPDATE | → staging |
| `services/etl/mintsoft_orders_analytics_transform.py` (FROM/JOIN list) | warehouse/ETL | SELECT (+ UPDATE parcels) | → staging |
| `services/etl/sync_mintsoft_orders_new.py:693` | warehouse/ETL | SELECT (exclusión) | → staging |
| `services/operational_overview_hourly.py:118` | warehouse | SELECT | → staging |
| `services/finance_fulfillment.py:31` | finance | SELECT | **vista public** |
| `scripts/016–017`, `070` | DDL | CREATE/INDEX/UPDATE histórico | no re-ejecutar movimiento |

## `mintsoft_orders_namevalues_list`

| archivo:línea | módulo | operación | tras capas |
|---|---|---|---|
| `services/etl/sync_mintsoft_orders.py:208` | warehouse/ETL | UPSERT | → staging |
| `services/etl/mintsoft_orders_analytics_transform.py:293` | warehouse/ETL | SELECT | → staging |
| `scripts/018_*.sql` | DDL | CREATE | histórico |

## `mintsoft_orders_analytics`

| archivo:línea | módulo | operación | tras capas |
|---|---|---|---|
| `services/etl/mintsoft_orders_analytics_transform.py:428,471` | warehouse/ETL | INSERT / UPDATE | → analytics |
| `services/etl/mintsoft_orders_analytics_transform.py` (lecturas KPI) | warehouse | SELECT | → analytics |
| `services/etl/sync_mintsoft_orders_new.py:149` | warehouse/ETL | SELECT | → analytics |
| `services/outbound_monthly_kpi_layers.py` | warehouse | SELECT | → analytics |
| `services/kpi_in_full.py:449` | warehouse | SELECT | → analytics |
| `api/app/services/kpi/outbound_service.py` | warehouse | vía transform | sin SQL directo |
| `api/app/services/snapshot/builder.py` | warehouse | llama refresh | escritura vía transform |
| `services/finance_warehouse_outbound.py:194` | finance | SELECT | **vista public** |
| `services/finance_warehouse_storage.py:509` | finance | SELECT | **vista public** |
| `scripts/019`, `045`, `070` | DDL | CREATE/INDEX/UPDATE | histórico |

`kpi_mv.py` / `kpi_chart_data.py`: sin SQL directo a estas tres tablas (capas mensuales / charts).

## Flujo objetivo

```text
Mintsoft Order/List
  → raw.mintsoft_order                 (payload por orden)
  → staging.mintsoft_order_line        (+ staging.mintsoft_order_namevalue)
  → analytics.order_line
  → KPI outbound / orders_new (lecturas) / OO hourly
```

Vistas temporales: `public.mintsoft_orders_list`, `public.mintsoft_orders_namevalues_list`, `public.mintsoft_orders_analytics`.
