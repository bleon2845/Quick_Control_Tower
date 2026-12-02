# Capas Warehouse — piloto ASN / inbound

Inventario (Paso 0) antes de mover `mintsoft_asn_list` → `staging.mintsoft_asn_line` y
`mintsoft_asn_analytics` → `analytics.asn_line`, más `raw.mintsoft_asn`.

Fecha: 2026-12-02. Alcance: solo esas dos tablas (+ raw nuevo).

## Resumen

| Objeto hoy | Destino | Escritores a migrar | Lectores warehouse a migrar | Lectores en vista (contract pendiente) |
|---|---|---|---|---|
| `public.mintsoft_asn_list` | `staging.mintsoft_asn_line` | `sync_mintsoft_asn` (UPSERT) | inbound pipeline, asn_list API | finance_*, automations/* |
| `public.mintsoft_asn_analytics` | `analytics.asn_line` | transform (INSERT/DELETE), `mintsoft_asn_pallets` (UPDATE) | inbound layers, kpi_on_time, KPI inbound (vía transform) | finance_* |
| (nuevo) | `raw.mintsoft_asn` | `sync_mintsoft_asn` (UPSERT payload) | — | — |

**TRUNCATE / COPY / pandas.to_sql** sobre `mintsoft_asn_list` o `mintsoft_asn_analytics`: **ninguno**.
(Hay TRUNCATE en `mintsoft_asn_download_validation`, fuera de alcance.)

**pg_depend (base de pruebas):** tras aplicar 012–015 no hay vistas/funciones de usuario que dependan de estas tablas salvo lo que cree el propio repo; la MV 045 (`mv_inbound_*`) lee analytics pero está retirada del `--check`. Se revalida en la prueba de integración del movimiento.

## `mintsoft_asn_list`

| archivo:línea | módulo | operación | tras capas |
|---|---|---|---|
| `services/etl/sync_mintsoft_asn.py:246` | warehouse / ETL | UPSERT `ON CONFLICT` | → `staging.mintsoft_asn_line` |
| `services/etl/sync_mintsoft_asn.py:316` | warehouse / ETL | SELECT | → staging |
| `services/etl/sync_mintsoft_asn.py:549` | warehouse / ETL | SELECT count | → staging |
| `services/etl/mintsoft_asn_analytics_transform.py:40,55,217,246` | warehouse / ETL | SELECT (+ anti-join DELETE) | → staging |
| `services/api/asn_list.py:616` | warehouse | SELECT | → staging |
| `services/inbound_asn_pipeline.py:158` | warehouse | SELECT | → staging |
| `services/etl/mintsoft_asn_pallets.py:169` | warehouse / ETL | SELECT JOIN | → staging |
| `services/finance_warehouse_billing.py:169` | finance | SELECT JOIN | **vista public (contract pendiente)** |
| `services/finance_general_tariff.py:35,51,67` | finance | SELECT JOIN | **vista public** |
| `services/automations/import_documents/mintsoft.py:32` | automations | SELECT | **vista public** |
| `services/automations/import_documents/queries.py:93` | automations | SELECT | **vista public** |
| `scripts/012–014_*.sql` | DDL | CREATE/ALTER/INDEX | histórico; no reaplicar movimiento |

## `mintsoft_asn_analytics`

| archivo:línea | módulo | operación | tras capas |
|---|---|---|---|
| `services/etl/mintsoft_asn_analytics_transform.py:192` | warehouse / ETL | INSERT `ON CONFLICT DO NOTHING` | → `analytics.asn_line` |
| `services/etl/mintsoft_asn_analytics_transform.py:214` | warehouse / ETL | DELETE orphans | → analytics |
| `services/etl/mintsoft_asn_analytics_transform.py:43,58,247,341,375,392` | warehouse / ETL | SELECT | → analytics |
| `services/etl/mintsoft_asn_pallets.py:119,168,197` | warehouse / ETL | SELECT + **UPDATE** | → analytics |
| `services/inbound_monthly_kpi_layers.py:54…144` | warehouse | SELECT | → analytics |
| `services/kpi_on_time.py:171` | warehouse | SELECT | → analytics |
| `api/app/services/kpi/inbound_service.py` | warehouse | lee vía transform | sin SQL directo |
| `api/app/services/snapshot/builder.py:103` | warehouse/snapshot | llama refresh (escritura) | transform ya en analytics |
| `services/finance_warehouse_billing.py:168` | finance | SELECT | **vista public** |
| `services/finance_warehouse_storage.py:115,491` | finance | SELECT | **vista public** |
| `scripts/015_*.sql`, `086_*.sql`, `045_*.sql` | DDL | CREATE/ALTER/INDEX/MV | histórico |

## Flujo objetivo

```text
Mintsoft ASN API
  → raw.mintsoft_asn          (payload JSONB, upsert por source+external_id)
  → staging.mintsoft_asn_line (líneas normalizadas; antes mintsoft_asn_list)
  → analytics.asn_line        (KPIs; antes mintsoft_asn_analytics)
  → API / read models warehouse
```

Vistas temporales: `public.mintsoft_asn_list`, `public.mintsoft_asn_analytics`.
