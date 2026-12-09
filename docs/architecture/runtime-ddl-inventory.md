# Inventario de DDL en tiempo de ejecución

Paso B1: listar el DDL que aún ejecuta la aplicación. **Paso B2 ronda 1 (Warehouse):** varios `ensure_*` ya no ejecutan DDL; usan `qct.core.db.schema_guard.require_relations`.

Alcance: `api/`, `services/`, `qct/`. Actualizado: 2026-12-02.

## Resumen

| Área | Estado |
|---|---|
| `qct/` | Sin DDL. Añadido `schema_guard` (solo lectura). |
| Warehouse (ronda 1) | **Retirado** del runtime (ver tabla). |
| Resto (Finance, Commercial, Quotes, Auth, Transport/Primus, EasyPost, snapshot dashboard, `ensure_etl_log`) | **Pendiente** B2 |

Números de script repetidos en el legado (001–111): **031, 043, 044, 050, 051, 059, 070, 071, 072, 074**. Clave del registro: `filename` (script **117**).

## Solo código (histórico B1; ya hay scripts 117–122)

| Objeto / acción | Script |
|---|---|
| PK `ops.schema_migration` por `filename` | **117** |
| PK/índices `quickbooks` | **118** |
| PK `warehouse_storage_location` por `etl_date` | **119** |
| Rename BI Smart `fecha_solicitud` | **120** |
| Columnas default `bigin_activity` | **121** |
| DROP legado QuickApp quotes | **122** |
| Staging BI Smart efímero | ninguno |
| Columnas Bigin dinámicas por env | ninguno |

## Tabla de sitios

| archivo:función | módulo | estado B2 | scripts / reemplazo |
|---|---|---|---|
| `schema_bootstrap.ensure_mintsoft_schema` | warehouse | **retirado** | 009 → `require_relations(MINTSOFT_CLIENT)` |
| `schema_bootstrap.ensure_mintsoft_asn_schema` | warehouse | **retirado** | 012–015,053 → `MINTSOFT_ASN` |
| `schema_bootstrap.ensure_mintsoft_orders_schema` | warehouse | **retirado** | 016–019,051_outbound → `MINTSOFT_ORDERS` |
| `schema_bootstrap.ensure_mintsoft_orders_new_schema` | warehouse | **retirado** | 055–058,060 → `MINTSOFT_ORDERS_NEW` |
| `schema_bootstrap.ensure_mintsoft_orders_download_validation_schema` | warehouse | **retirado** | 050_mintsoft… → `MINTSOFT_ORDERS_DOWNLOAD_VALIDATION` |
| `schema_bootstrap.ensure_mintsoft_asn_download_validation_schema` | warehouse | **retirado** | 052 → `MINTSOFT_ASN_DOWNLOAD_VALIDATION` |
| `schema_bootstrap.ensure_mintsoft_orders_analytics_only` | warehouse | **retirado** | 019 → `MINTSOFT_ORDERS_ANALYTICS` |
| `operational_overview_snapshot.ensure_operational_overview_snapshot_schema` | warehouse | **retirado** | 061,102 → `OPERATIONAL_OVERVIEW_SNAPSHOT` |
| `warehouse_location_store.ensure_warehouse_location_schema` | warehouse | **retirado** | 089 → `WAREHOUSE_LOCATION` (`raw.mintsoft_location` + `warehouse.location`; move **131–132**) |
| `kpi_in_full.ensure_kpi_in_full_schema` | warehouse | **retirado** | 077–079 → `KPI_IN_FULL` |
| `kpi_on_time.ensure_kpi_on_time_schema` | warehouse | **retirado** | 109 → `KPI_ON_TIME` |
| `sync_run_log.ensure_etl_log_schema` | ops | pendiente | 011 |
| `schema_bootstrap.ensure_bigin_schema` | commercial | pendiente | 001…075 |
| `schema_bootstrap.ensure_easypost_schema` | rates | pendiente | 020–022 |
| `schema_bootstrap.ensure_primus_*` | transport | **sin DDL** (2026-12-09): `require_relations` capas Primus/QuickApp | 062…074, 073, **143** |
| `finance_quickapp_quotes.ensure_quickapp_quotes_schema` | transport/finance | **sin DDL** (2026-12-09): `require_relations(staging.quickapp_quote)` | 047, 122, **143** |
| `primus_shipments_analytics_transform.ensure_primus_shipments_analytics_schema` | transport | **sin DDL** (2026-12-09): `require_relations` | 064–065, 073, **143** |
| `schema_bootstrap.ensure_bi_smart_*` / QBO oauth | finance | pendiente | 024…082 |
| `sync_bigin_activities.ensure_promoted_activity_columns` | commercial | pendiente | 121 + env |
| `sync_services_report_all` staging | finance | pendiente | efímero |
| `app_auth_store` / admin / login / profiles | identity | pendiente | 042…072 |
| `public_freight_quotes._apply_schema` | quotes | pendiente | 083…116 |
| `api/.../snapshot/schema.ensure_dashboard_snapshot_schema` | warehouse/finance | pendiente | 050_dashboard |
| `finance_*` ensures | finance | pendiente | 025…119 |
| `finance_warehouse_schema.ensure_warehouse_billing_schema` | finance/warehouse | **sin DDL** (2026-12-03): solo `require_relations` (`analytics.storage_location_snapshot` tras **132**) | 085–088, 119, 132 |
| `schema_bootstrap.ensure_mintsoft_asn_analytics_only` | warehouse | **eliminado** (capas ASN; tabla en `analytics.asn_line`) | 015, 126 |
| `kpi_mv.refresh_kpi_materialized_views` | warehouse | n/a (REFRESH, no CREATE) | 045 |

Constantes de relaciones: `services/warehouse_schema_requirements.py`. Helper: `qct.core.db.schema_guard.require_relations`.

## Scripts que el runtime no ejecuta

Automations **093/103/104**, tarifario **105/106**, ops/warehouse ASN **112–115**, etc. vía `migrate.py`.

## Siguiente paso

Rondas B2 siguientes: Finance, Commercial, Quotes, Auth, Transport, EasyPost, dashboard snapshot, `ensure_etl_log`.
