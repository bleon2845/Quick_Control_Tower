# Inventario de DDL en tiempo de ejecución

Paso B1 (Fase 0): listar el DDL que aún ejecuta la aplicación. **Este documento no cambia comportamiento.** El retiro del código es el paso B2, solo cuando `migrate.py --check` no muestre faltantes.

Alcance: `api/`, `services/`, `qct/`. Fecha: 2026-12-01.

## Resumen

| Área | Puntos de DDL (ensure / inline / arranque) | Sin script numerado (antes de 117+) |
|---|---:|---:|
| `qct/` | 0 | 0 |
| `api/` (arranque y snapshot) | 4 | 0 (delegan a services) |
| `services/etl` + sync | ~20 | 2 (staging BI Smart efímero; columnas Bigin dinámicas extra) |
| `services` finance / KPI / warehouse / auth / quotes | ~35 | Cubiertos por scripts 001–116 o por **117–122** nuevos |
| **Total sitios inventariados** | **~59** | Ver sección «Solo código» |

Números de script repetidos en el legado (001–111): **031, 043, 044, 050, 051, 059, 070, 071, 072, 074**. Por eso `ops.schema_migration` pasa a clave `filename` (script **117**).

## Solo código (sin script numerado al inventariar)

| Objeto / acción | Dónde | Script nuevo B1 |
|---|---|---|
| PK `ops.schema_migration` por `filename` | (necesario para baseline con números repetidos) | **117** |
| PK/índices `quickbooks` si PK era `num` | `finance_db._migrate_quickbooks_entity_date_sync` | **118** |
| PK `warehouse_storage_location` por `etl_date` | `finance_warehouse_schema._ensure_storage_etl_date_pk` | **119** |
| Rename `source_created_at` → `fecha_solicitud` | `schema_bootstrap._migrate_bi_smart_fecha_solicitud` | **120** |
| Columnas promovidas **default** de `bigin_activity` | `sync_bigin_activities.ensure_promoted_activity_columns` | **121** |
| `DROP` `quotes_quickapp` / `quotes_consolidated` | `finance_quickapp_quotes._drop_legacy_quote_tables` | **122** |
| `bi_smart_services_report_all_staging` | `sync_services_report_all` (CREATE/DROP por corrida) | **ninguno** (efímero) |
| Columnas Bigin fuera del default (`BIGIN_ACTIVITY_PROMOTED_COLUMNS`) | mismo ensure | **ninguno** (dinámico por entorno) |
| `quickbooks.num` DROP NOT NULL | `finance_db._migrate_quickbooks_num_nullable` | Ya existe **081** (el código no lee el archivo; lo inlinea) |

## Tabla de sitios

Columnas: archivo:línea, función, quién llama, módulo dueño, objetos, script, diferencias.

| archivo:línea | función | quién llama | módulo | objetos | script | diferencias |
|---|---|---|---|---|---|---|
| `services/etl/sync_run_log.py:150` | `ensure_etl_log_schema` | Todo bootstrap ETL | ops | `etl_sync_run` | 011 | Aplica el archivo |
| `services/etl/schema_bootstrap.py:31` | `ensure_bigin_schema` | Scheduler Bigin deals/activities | commercial | deals/activities/analytics | 001,003,005–008,074,075 | + ensure_etl_log |
| `services/etl/schema_bootstrap.py:54` | `ensure_mintsoft_schema` | Scheduler clients | warehouse | `mintsoft_client` | 009 | |
| `services/etl/schema_bootstrap.py:70` | `ensure_mintsoft_asn_schema` | Scheduler ASN | warehouse | ASN + inbound layers | 012–015,053 | lock_timeout 90s |
| `services/etl/schema_bootstrap.py:91` | `ensure_mintsoft_orders_schema` | Scheduler orders | warehouse | orders + outbound layers | 016–019,051_outbound | |
| `services/etl/schema_bootstrap.py:112` | `ensure_mintsoft_orders_new_schema` | Scheduler orders_new; HTTP operational-overview | warehouse | `mintsoft_orders_new` | 055–058,060 | No corre 059_mintsoft |
| `services/etl/schema_bootstrap.py:235` | `ensure_mintsoft_orders_download_validation_schema` | Job validación orders | warehouse | download_validation | 050_mintsoft… | Número 050 duplicado |
| `services/etl/schema_bootstrap.py:248` | `ensure_mintsoft_asn_download_validation_schema` | Job validación ASN | warehouse | asn download_validation | 052 | |
| `services/etl/schema_bootstrap.py:261` | `ensure_mintsoft_orders_analytics_only` | Transform analytics | warehouse | `mintsoft_orders_analytics` | 019 | Solo si falta |
| `services/etl/schema_bootstrap.py:288` | `ensure_easypost_schema` | ETL EasyPost; HTTP rates | rates | easypost_* | 020–022 | |
| `services/etl/schema_bootstrap.py:306` | `ensure_primus_api_schema` | Syncs Primus | transport | quotes/shipments/analytics | 062–065,068,069,074_primus | |
| `services/etl/schema_bootstrap.py:328` | `ensure_primus_open_closed_schema` | Sin callers propios | transport | open/closed | 069 | Cubierto por ensure_primus_api |
| `services/etl/schema_bootstrap.py:340` | `ensure_primus_api_extract_schema` | sync_primus_api_extract | transport | `primus_api_extract` | 068 | |
| `services/etl/schema_bootstrap.py:352` | `ensure_quickbooks_qbo_extract_test_schema` | sync QBO extract test | finance | extract/compare | 067,080 | |
| `services/etl/schema_bootstrap.py:370` | `_migrate_bi_smart_fecha_solicitud` | Tras scripts BI Smart | finance | rename + index | **120** (antes inline) | 024 ya usa `fecha_solicitud` |
| `services/etl/schema_bootstrap.py:416` | `ensure_bi_smart_services_report_schema` | Scheduler BI Smart | finance | bi_smart, budget, GP | 024,025,108 | + quickapp analytics |
| `services/etl/schema_bootstrap.py:487` | `ensure_quickbooks_oauth_token_schema` | Token store QBO | finance | `quickbooks_oauth_token` | 082 | |
| `services/etl/sync_bigin_activities.py:48` | `ensure_promoted_activity_columns` | sync activities | commercial | ALTER text cols | **121** defaults; env dinámico | |
| `services/etl/sync_services_report_all.py:282` | `run_sync` staging | Scheduler BI Smart | finance | `*_staging` CREATE/DROP | ninguno | Efímero |
| `services/app_auth_store.py:102` | `ensure_app_auth_schema` | Arranque auth/admin | identity | app_users, codes, profiles… | 042,043_login,044_profiles,054,066,070,071,072 | Omite scripts que fallen al partir |
| `services/admin_users.py:86` | `ensure_admin_users_schema` | Arranque admin_users | identity | (delega) | mismos | |
| `services/login_log.py:35` | `ensure_login_log_schema` | Sin callers | identity | `app_login_log` | 043_login | Muerto; lo cubre auth |
| `services/profile_dashboard.py:62` | `ensure_profiles_dashboard_schema` | Sin callers | identity | profiles | 044,070 | Muerto; lo cubre auth |
| `services/public_freight_quotes.py:1220` | `_apply_schema` | Arranque API + endpoints quotes | quotes | quotes/locations/ports… | 083,091,092,094–098,100,107,110,111,116 | |
| `services/public_freight_quotes.py:1185` | `_ensure_us_zip_catalog` | Tras _apply_schema | quotes | seed CSV | 096 (meta) | Datos, no CREATE |
| `api/app/services/snapshot/schema.py:24` | `ensure_dashboard_snapshot_schema` | Snapshot store / jobs | warehouse/finance | dashboard_snapshot* | 050_dashboard | Ejecuta el .sql entero |
| `services/operational_overview_snapshot.py:134` | `ensure_operational_overview_snapshot_schema` | Tras orders_new; hourly | warehouse | snapshot OO | 061,102 | |
| `services/warehouse_location_store.py:39` | `ensure_warehouse_location_schema` | HTTP + ETL storage | warehouse | `warehouse_location` | 089 | |
| `services/kpi_in_full.py:219` | `ensure_kpi_in_full_schema` | HTTP KPI | warehouse | novedad/order | 077–079 | |
| `services/kpi_on_time.py:208` | `ensure_kpi_on_time_schema` | HTTP KPI | warehouse | on_time novedad | 109 | |
| `services/finance_db.py:78` | `ensure_finance_registers_schema` | Finance uploads/API | finance | quickbooks/primus/meta | 026,048 + inline | Llama 118/081 en código |
| `services/finance_db.py:137` | `_migrate_quickbooks_entity_date_sync` | Desde ensure finance | finance | PK id + indexes | **118** | |
| `services/finance_db.py:155` | `_migrate_quickbooks_num_nullable` | Desde ensure finance | finance | num nullable | 081 | Inline vs archivo |
| `services/finance_budget.py:59` | `ensure_budget_schema` | Finance HTTP | finance | `budget` | 025 | |
| `services/finance_quickbooks_analytics.py:39` | `ensure_quickbooks_analytics_schema` | Analytics rebuild | finance | analytics | 027 | |
| `services/finance_customer_quickbooks.py:114` | `ensure_customer_quickbooks_schema` | Catálogo clientes | finance | customer_quickbooks… | 028,071_bdm,072,090,099 | |
| `services/finance_quickbooks_customer_analytics.py:41` | `ensure_*` | Analytics | finance | customer analytics | 029 | |
| `services/finance_quickbooks_customer_bl_analytics.py:41` | `ensure_*` | Analytics | finance | bl analytics | 030 | |
| `services/finance_quickbooks_commercial_ytd.py:35` | `ensure_*` | Commercial YTD | finance | commercial_ytd | 031_quickbooks… | Dup 031 |
| `services/finance_quickbooks_newcustomer_by_bdm.py:56` | `ensure_*` | Newcustomer | finance | by_bdm | 032 | Puede DROP si falta col |
| `services/finance_quickbooks_newcustomer_summary.py:33` | `ensure_*` | Summary | finance | summary_by_bdm | 033 | |
| `services/finance_primus_analytics.py:33` | `ensure_*` | Primus analytics | finance | primus_analytics | 034 | |
| `services/finance_holidays.py:27` | `ensure_finance_holidays_schema` | Holidays | finance | finance_holidays | 035 | DELETE Columbus ~084 |
| `services/finance_quickapp_analytics.py:50` | `ensure_quickapp_analytics_schema` | BI Smart / analytics | transport/finance | quickapp_analytics | 040 (si falta año) | No corre 036 siempre |
| `services/finance_quickapp_service_classification.py:63` | `ensure_*` | Classification | transport | classification | 041 | |
| `services/finance_newcustomer_bl_distribution.py:83` | `ensure_*` | Dist | finance | bl_distribution | 037 | |
| `services/finance_newcustomer_source.py:18` | `ensure_*` | Source | finance | newcustomer_source | 044_source | Dup 044 |
| `services/finance_customer_inactive_bl.py:47` | `ensure_*` | Inactive BL | finance | inactive snapshot | 043_inactive | Dup 043 |
| `services/finance_quickapp_quotes.py:58` | `ensure_quickapp_quotes_schema` | sync QuickApp | transport | quickapp_quotes | 047 + DROP legado | **122** |
| `services/finance_quickapp_quotes_analytics.py:68` | `ensure_*` | Quotes analytics | transport | quotes_analytics | 049 | Puede DROP legacy shape |
| `services/finance_closed_month.py:20` | `ensure_*` | Close month API | finance | finance_closed_month | 076 | |
| `services/finance_warehouse_schema.py:95` | `ensure_warehouse_billing_schema` | Billing/storage HTTP + ETL | finance/warehouse | tariff/storage/ASN | 085–088 + **119** | |
| `services/finance_warehouse_schema.py:30` | `_ensure_storage_etl_date_pk` | Desde ensure billing | warehouse | PK storage | **119** | |
| `services/etl/primus_shipments_analytics_transform.py:326` | `ensure_primus_shipments_analytics_schema` | Tras sync shipments | transport | analytics + 073 | 064,065,073 | |
| `services/kpi_mv.py:22` | `refresh_kpi_materialized_views` | Snapshots KPI | warehouse | REFRESH mv_* | 045 (creación manual) | No CREATE |
| `api/app/main.py:88` | startup | Arranque API | quotes | (ensure quotes) | mismos 083…116 | |
| `api/app/routers/auth.py:122` | `_bootstrap_auth_schema` | Arranque router | identity | (ensure auth) | | |
| `api/app/routers/admin_users.py:43` | `_bootstrap_admin_schema` | Arranque router | identity | (ensure admin→auth) | | |

Wrappers muertos en `schema_bootstrap` (`ensure_app_auth_schema`, `ensure_finance_registers_schema`, `ensure_kpi_*`) delegan a las funciones reales de la tabla y no añaden SQL propio.

## Scripts que el runtime no ejecuta

Automations **093/103/104**, tarifario **105/106**, ops/warehouse ASN **112–115** (salvo que se usen vía `migrate.py`), y varios índices/capas solo manuales. La API responde error pidiendo aplicar el script.

## Siguiente paso (B2)

Cuando IT haya aplicado 112–122, hecho `--baseline` y `--check` sin faltantes: retirar las llamadas `ensure_*` / DDL inline del arranque y de los ETL, sin cambiar el esquema.
