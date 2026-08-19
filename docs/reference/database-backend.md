# Base de datos — Backend

## Alcance

PostgreSQL centraliza:

- **Zoho Bigin** — deals y actividades (ETL batch).
- **Mintsoft WMS** — clientes, ASN, órdenes (listas crudas + tablas analíticas para KPIs).
- **EasyPost** — maestra de lanes y cotizaciones guardadas.
- **Inventory** — snapshots de archivos de inventario y validaciones por pistoleo (modo online de la página).

**Conexión:** `DATABASE_URL` (`postgresql+psycopg2://...`). Motor global: `services/database.py` (`engine` SQLAlchemy). **Falla al importar** si `DATABASE_URL` no está definida.

**Bootstrap DDL:** `services/etl/schema_bootstrap.py` ejecuta scripts de `scripts/` de forma idempotente (`ensure_*_schema`).

---

## Diagrama de dominios

```mermaid
erDiagram
    mintsoft_client ||--o{ mintsoft_asn_list : "client_id"
    mintsoft_client ||--o{ mintsoft_orders_list : "client_id"
    mintsoft_asn_list ||--o{ mintsoft_asn_analytics : "ETL transform"
    mintsoft_orders_list ||--o{ mintsoft_orders_analytics : "ETL transform"
    easypost_rates ||--o{ easypost_rate_quotes : "master_rate_id"
    easypost_rate_quote_run ||--o{ easypost_rate_quotes : "run_id"
    inventory_upload_run ||--o{ inventory_upload_row : "CASCADE"
    inventory_upload_run ||--o{ inventory_scan_validation : "SET NULL"
```

---

## Log ETL unificado

### `public.etl_sync_run`

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | bigserial | PK |
| `pipeline` | text | Nombre del job (p. ej. `mintsoft_asn`, `mintsoft_orders`) |
| `batch_id` | uuid | Opcional, correlación |
| `started_at`, `finished_at` | timestamptz | Ventana de ejecución |
| `status` | text | `running`, `success`, `error`, … |
| `rows_upserted` | integer | Filas afectadas |
| `error_message` | text | Detalle de fallo |
| `triggered_by` | text | `manual`, scheduler, … |

**Script:** `scripts/011_etl_sync_run.sql`  
**Escritura:** `services/etl/sync_run_log.py` (Mintsoft, EasyPost). Bigin usa tablas de log propias (`bigin_sync_*_run`).

---

## Bigin

### `public.bigin_deal`

| Atributo | Tipo | Nulo | Descripción |
|----------|------|------|-------------|
| `zoho_id` | text | NO | PK; ID del deal en Zoho/Bigin |
| `owner_name` … `account_name` | varios | SÍ | Columnas desnormalizadas desde API |
| `amount` | numeric(18,2) | SÍ | Monto |
| `probability` | numeric(7,4) | SÍ | Probabilidad |
| `closing_date` | date | SÍ | Fecha de cierre prevista |
| `created_time`, `modified_time`, … | timestamptz | SÍ | Marcas Zoho |
| `stage` | text | SÍ | Etapa; usada en **congelación** en upsert |
| `payload` | jsonb | NO | Snapshot JSON (`'{}'` por defecto) |
| `db_updated_at` | timestamptz | NO | Última escritura ETL |

**Índices:** `stage`, `closing_date`, `pipeline`, `owner_name`, `created_time` (DESC).  
**Script:** `scripts/001_bigin_deals.sql`

### `public.bigin_sync_deals_run`

Bitácora de `sync_bigin_deals`. **Script:** `scripts/002_bigin_sync_deals_run.sql`

### `public.bigin_activity`

| Atributo | Tipo | Descripción |
|----------|------|-------------|
| `activity_module`, `zoho_id` | text | PK compuesta (`Calls`, `Tasks`, `Events`, …) |
| Columnas núcleo | text / timestamptz | `subject`, `status`, `owner_name`, … |
| `payload` | jsonb | Registro completo saneado |
| `db_updated_at` | timestamptz | Última actualización ETL |
| *promovidas* | text | `ALTER … ADD COLUMN IF NOT EXISTS` según `BIGIN_ACTIVITY_PROMOTED_COLUMNS` |

**Script:** `scripts/003_bigin_activity.sql`  
**Reglas:** congelación por `status` — ver [critical-rules-backend.md](../operations/critical-rules-backend.md)

### `public.bigin_sync_activities_run`

Bitácora de `sync_bigin_activities`. **Script:** `scripts/004_bigin_sync_activities_run.sql`

### Analytics Bigin (opcional)

Scripts `006`, `007`, `008`: tablas derivadas de deals para reporting (`bigin_deal_analytics`, etc.).

---

## Mintsoft — catálogo

### `public.mintsoft_client`

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `mintsoft_id` | integer | **PK** — ID cliente Mintsoft |
| `short_name`, `name`, `code`, … | text | Atributos del cliente |
| `active` | text | `'Y'` = activo (filtro ETL y API) |
| `payload` | jsonb | Snapshot API |
| `db_updated_at` | timestamptz | Última sync |

**Origen API:** `GET /api/Client`  
**ETL:** `python -m services.etl.sync_mintsoft_clients`  
**Script:** `scripts/009_mintsoft_client.sql`

---

## Mintsoft — ASN (inbound)

### `public.mintsoft_asn_list`

Histórico de líneas ASN; **no se borran** filas que salgan del top ~100 de la API.

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `client_id`, `asn_id`, `asn_item_id` | integer | **PK compuesta** |
| Columnas denormalizadas | varios | p. ej. `po_reference`, `item_sku`, `booked_in_date`, `item_productimageurl`, … |
| `row_payload` | jsonb | Payload completo normalizado |
| `first_seen_at`, `api_last_seen_at`, `db_updated_at` | timestamptz | Trazabilidad |

**Origen API:** `GET /api/ASN/List` por cliente (`active='Y'`)  
**ETL:** `python -m services.etl.sync_mintsoft_asn` → `services/etl/sync_mintsoft_asn.py`  
**Scripts:** `012`, `013`, `014`

### `public.mintsoft_asn_analytics`

Dataset **listo para KPIs** Inbound (post-transformación en Python).

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `client_id`, `asn_id`, `asn_item_id` | integer | **PK compuesta** |
| `client_shortname`, `po_reference`, `asn_status` | text | Filtros y agrupaciones |
| `booked_in_date`, `estimated_delivery`, `estimated_time_to_dock` | timestamptz | Fechas KPI |
| `type`, `on_time`, `days_process` | text / numeric | Reglas inbound |
| `sku`, `quantity_expected`, `quantity_booked`, `quantity_received`, `received_pct` | numeric / text | Cantidades |
| `analytics_row` | jsonb | Fila completa post-transform (incluye `ITEM_NAME`, `ITEM_PRODUCTIMAGEURL`, …) |
| `refreshed_at` | timestamptz | Último refresh ETL |

**Llenado por:** `services/etl/mintsoft_asn_analytics_transform.refresh_mintsoft_asn_analytics`  
**Lectura UI:** `load_analytics_dataframe()` ← página Inbound (modo PostgreSQL por defecto)  
**Script:** `scripts/015_mintsoft_asn_analytics.sql`

---

## Mintsoft — órdenes (outbound)

### `public.mintsoft_orders_list`

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `client_id`, `order_id`, `order_item_id` | integer | **PK compuesta** |
| `order_number`, `order_status_name`, fechas, `item_sku`, … | varios | Denormalizado |
| `row_payload` | jsonb | Payload completo |
| `first_seen_at`, `api_last_seen_at`, `db_updated_at` | timestamptz | Trazabilidad |

**Origen API:** `GET /api/Order/List`  
**ETL:** `python -m services.etl.sync_mintsoft_orders`  
**Scripts:** `016`, `017`, `018` (namevalues)

### `public.mintsoft_orders_analytics`

Dataset listo para KPIs Outbound.

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `client_id`, `order_id`, `order_item_id` | integer | **PK compuesta** |
| `client_shortname`, `order_number`, `order_status_name` | text | Dimensiones |
| `order_date`, `despatch_date`, `required_despatch_date`, `picking_finish_time` | timestamptz | Fechas |
| `ontime`, `cutoff_time_compliance` | text | KPI puntualidad |
| `processcomplete_days`, `timestartpicking_days`, … | numeric | Métricas VSM |
| `analytics_row` | jsonb | Fila completa post-transform (incluye `NUMBEROFPARCELS`) |
| `refreshed_at` | timestamptz | Último refresh |

**Llenado por:** `services/etl/mintsoft_orders_analytics_transform`  
**Lectura UI:** Outbound (modo PostgreSQL por defecto)  
**Scripts:** `scripts/019_mintsoft_orders_analytics.sql`, `scripts/070_mintsoft_orders_analytics_numberofparcels.sql` (backfill histórico)

**Variable ETL:** `ETL_ORDERS_ANALYTICS_REFRESH_ALL=true` recalcula todo; por defecto solo pedidos no terminales.

---

## EasyPost

### `public.easypost_rates`

Maestra de lanes/paquetes (plantilla Excel/CSV desde `Rates_EasyPost`).

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | bigserial | PK |
| `row_order` | integer | Orden de fila en plantilla |
| `from_*`, `to_*` | text / double | Origen y destino (zip, lat/lng, ciudad, estado, condado) |
| `lenght`, `width`, `height`, `weight` | double | Dimensiones (typo `lenght` en DDL) |
| `db_loaded_at` | timestamptz | Carga |

**Script:** `scripts/020_easypost_rates.sql`  
**Escritura UI:** `services/easypost_rates_service` (reemplazo masivo vía DELETE + INSERT)

### `public.easypost_rate_quote_run`

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | bigserial | PK |
| `run_type` | text | `immediate`, `weekly`, … |
| `carrier_filter`, `status` | text | Filtro y estado |
| `input_row_count`, `quote_row_count` | integer | Métricas |
| `started_at`, `completed_at` | timestamptz | Ventana |

### `public.easypost_rate_quotes`

Una fila por tarifa devuelta por EasyPost en una corrida.

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | bigserial | PK |
| `run_id` | bigint | FK → `easypost_rate_quote_run` (CASCADE) |
| `master_rate_id` | bigint | FK opcional → `easypost_rates` |
| Campos lane + `carrier`, `service`, `rate`, `currency`, `delivery_days`, … | varios | Resultado cotización |
| `quoted_at` | timestamptz | Timestamp |

**Scripts:** `021`, `022` (índice FK master)  
**ETL semanal:** `python -m services.etl.sync_easypost_weekly_rates` (scheduler domingo 00:00 si está configurado)

---

## Inventory (retirado)

> **Nota:** El módulo Inventory fue eliminado (sin migración a Next.js). Las tablas `inventory_upload_*` e `inventory_scan_validation` pueden borrarse con [`scripts/051_drop_inventory_container_tables.sql`](../scripts/051_drop_inventory_container_tables.sql).

### `public.inventory_upload_run` (histórico)

Metadatos de cada carga de archivo de inventario (modo **Online**).

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | bigserial | PK |
| `source_filename` | text | Nombre del archivo |
| `file_hash` | text | MD5 del contenido (deduplicación en sesión) |
| `row_count` | integer | Filas del snapshot |
| `uploaded_at` | timestamptz | Momento de carga |

### `public.inventory_upload_row`

Snapshot fila a fila del archivo (`LOCATION`, `SKU`, `CASES`, `UNITS`, `PALLET_QTY`).

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | bigserial | PK |
| `inventory_upload_id` | bigint | FK → `inventory_upload_run` (**ON DELETE CASCADE**) |
| `row_num` | integer | Orden en archivo |
| `location`, `sku` | text | Claves de pistoleo |
| `cases`, `units`, `pallet_qty` | numeric | Cantidades maestro |
| `loaded_at` | timestamptz | Inserción |

### `public.inventory_scan_validation`

Cada captura exitosa (ubicación + SKU validados).

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | bigserial | PK |
| `inventory_upload_id` | bigint | FK opcional → run activo (**ON DELETE SET NULL**) |
| `scanned_at` | timestamptz | Momento del escaneo |
| `location`, `sku` | text | Valores pistoleados |
| `cases`, `units`, `pallet_qty` | numeric | Copiados del maestro al registrar |

**Scripts:** `scripts/023_inventory_validation.sql`  
**Bootstrap:** `ensure_inventory_schema` en `schema_bootstrap.py`  
**Servicio:** `services/inventory_db.py`  
**UI:** `pages/Inventory.py` (solo persiste si modo Online está seleccionado)

---

## Scripts DDL (índice completo)

| Archivo | Tablas / efecto |
|---------|-----------------|
| `001` | `bigin_deal` |
| `002` | `bigin_sync_deals_run` |
| `003` | `bigin_activity` |
| `004` | `bigin_sync_activities_run` |
| `005`–`008` | Historial etapas / analytics Bigin |
| `009` | `mintsoft_client` |
| `011` | `etl_sync_run` |
| `012`–`014` | `mintsoft_asn_list` + columnas + índices |
| `015` | `mintsoft_asn_analytics` |
| `016`–`018` | `mintsoft_orders_list` + índices + namevalues |
| `019` | `mintsoft_orders_analytics` |
| `020` | `easypost_rates` |
| `021`–`022` | `easypost_rate_quote_run`, `easypost_rate_quotes` |
| `023` | `inventory_upload_run`, `inventory_upload_row`, `inventory_scan_validation` |

### Funciones `ensure_*` en `schema_bootstrap.py`

| Función | Scripts aplicados |
|---------|-------------------|
| `ensure_bigin_schema` | 001–008 (lista en código) |
| `ensure_mintsoft_schema` | 009 |
| `ensure_mintsoft_asn_schema` | 012–015 |
| `ensure_mintsoft_orders_schema` | 016–019 |
| `ensure_easypost_schema` | 020–022 |
| `ensure_inventory_schema` | 023 |
| `ensure_mintsoft_asn_analytics_only` | Solo 015 si falta tabla |
| `ensure_mintsoft_orders_analytics_only` | Solo 019 si falta tabla |

---

## Quién lee / escribe

| Proceso / componente | Lee | Escribe |
|----------------------|-----|---------|
| `sync_bigin_deals` | Bigin API | `bigin_deal`, `bigin_sync_deals_run` |
| `sync_bigin_activities` | Bigin API | `bigin_activity`, `bigin_sync_activities_run` |
| `sync_mintsoft_clients` | Mintsoft Client API | `mintsoft_client`, `etl_sync_run` |
| `sync_mintsoft_asn` | ASN List API | `mintsoft_asn_list`, refresh `mintsoft_asn_analytics`, `etl_sync_run` |
| `sync_mintsoft_orders` | Order List API | `mintsoft_orders_list`, refresh `mintsoft_orders_analytics`, `etl_sync_run` |
| `sync_easypost_weekly_rates` | `easypost_rates` + API | `easypost_rate_quote_run`, `easypost_rate_quotes`, `etl_sync_run` |
| Inbound KPI (Next.js / API) | `mintsoft_asn_analytics` | — |
| Inbound KPI (API live) | Mintsoft API | — |
| Outbound KPI (Next.js / API) | `mintsoft_orders_analytics` | — |
| Outbound KPI (API live) | Mintsoft API | — |
| `Rates_EasyPost` | `easypost_rates`, `easypost_rate_quotes` | `easypost_rates`, cotizaciones |
| `Inventory` (online) | `inventory_upload_*` | `inventory_upload_run/row`, `inventory_scan_validation` |
| `Inventory` (offline) | — (solo sesión) | — |
| `Commercial_KPIs` | Bigin API (live) | — |
| `check_database.py` | — | — (`SELECT 1`) |

---

## Reglas de negocio en BD

### Bigin

1. **Deals:** un registro por `zoho_id`; upsert con congelación por `stage`.
2. **Activities:** un registro por `(activity_module, zoho_id)`; congelación por `status`.
3. **Payload:** JSON válido (sin `NaN` / `NaT` literales).

### Mintsoft listas

- Upsert por PK compuesta; **no** se elimina historial cuando un ASN/orden deja de aparecer en el top API.
- Clientes ETL: por defecto `mintsoft_client.active = 'Y'`.

### Mintsoft analytics

- Upsert por PK; `analytics_row` conserva campos extra para UI.
- Refresh incremental en órdenes (excluye estados terminales salvo flag).

### Inventory

- Cada carga de archivo en modo online crea un **nuevo** `inventory_upload_run` (no reemplaza runs anteriores).
- Validaciones referencian el `inventory_upload_id` activo en sesión.
