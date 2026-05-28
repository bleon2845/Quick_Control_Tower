# Base de datos

## Alcance

PostgreSQL persiste datos sincronizados desde **Zoho Bigin** (deals y actividades) y desde la **API Mintsoft** (clientes, ASN, órdenes). Las páginas KPI leen principalmente API o tablas analíticas según la pantalla.

**Conexión:** URL en `DATABASE_URL` (`postgresql+psycopg2://...`). El módulo `services/database.py` crea el `engine` SQLAlchemy global.

## Diccionario de tablas

### `public.bigin_deal`

| Atributo | Tipo | Nulo | Descripción |
|----------|------|------|---------------|
| `zoho_id` | text | NO | PK; ID del deal en Zoho/Bigin. |
| `owner_name` … `account_name` | varios | SÍ | Columnas de negocio desnormalizadas desde la API. |
| `amount` | numeric(18,2) | SÍ | Monto. |
| `probability` | numeric(7,4) | SÍ | Probabilidad. |
| `closing_date` | date | SÍ | Fecha de cierre prevista. |
| `created_time`, `modified_time`, … | timestamptz | SÍ | Marcas de tiempo Zoho. |
| `stage` | text | SÍ | Etapa del pipeline; usada en regla de **congelación** en upsert. |
| `payload` | jsonb | NO | Snapshot JSON del registro (default `'{}'`). |
| `db_updated_at` | timestamptz | NO | Última escritura por el ETL. |

**Índices:** `stage`, `closing_date`, `pipeline`, `owner_name`, `created_time` (DESC).

**FKs:** ninguna declarada en DDL; integridad referencial respecto a Zoho es lógica (no hay otras tablas locales de dimensión en el repo).

---

### `public.bigin_sync_deals_run`

| Atributo | Tipo | Descripción |
|----------|------|-------------|
| `id` | bigserial | PK. |
| `started_at` | timestamptz | Inicio (default `now()` al insertar desde app si se ampliara). |
| `finished_at` | timestamptz | Fin de corrida (el ETL actual inserta con `finished_at = now()`). |
| `status` | text | p.ej. `success`, `error`. |
| `rows_upserted` | int | Conteo de sentencias upsert ejecutadas. |
| `error_message` | text | Mensaje si falló. |
| `triggered_by` | text | p.ej. `manual`. |

**Uso:** bitácora de ejecuciones de `sync_bigin_deals`.

---

### `public.bigin_activity`

| Atributo | Tipo | Descripción |
|----------|------|-------------|
| `activity_module` | text | NO (PK compuesta); p.ej. `Calls`, `Tasks`, `Events`. |
| `zoho_id` | text | NO (PK compuesta); ID del registro en Zoho. |
| `subject`, `status`, `owner_name`, … | text / timestamptz | Columnas núcleo comunes a todos los módulos. |
| `payload` | jsonb | Registro completo saneado para JSON. |
| `db_updated_at` | timestamptz | Última actualización ETL. |
| *Columnas promovidas* | text | Añadidas en runtime con `ALTER TABLE … ADD COLUMN IF NOT EXISTS` según `BIGIN_ACTIVITY_PROMOTED_COLUMNS` (nombres en snake_case derivados de API names). |

**Índices:** `status`, `activity_module`, `created_time`, `modified_time`.

**Regla de congelación:** ver [09-reglas-criticas-y-tablas-comportamiento.md](09-reglas-criticas-y-tablas-comportamiento.md).

---

### `public.bigin_sync_activities_run`

Análoga a `bigin_sync_deals_run` para el job `sync_bigin_activities`.

## Relaciones (lógicas)

```mermaid
erDiagram
    bigin_deal ||--o{ bigin_sync_deals_run : "logged_by_ETL"
    bigin_activity ||--o{ bigin_sync_activities_run : "logged_by_ETL"
```

No hay FK física entre `bigin_*` y tablas de sync; la relación es de **trazabilidad operativa** (cada fila de log describe una corrida, no un subconjunto de filas).

## Scripts DDL

| Archivo | Tablas |
|---------|--------|
| `scripts/001_bigin_deals.sql` | `bigin_deal` |
| `scripts/002_bigin_sync_deals_run.sql` | `bigin_sync_deals_run` |
| `scripts/003_bigin_activity.sql` | `bigin_activity` + índices |
| `scripts/004_bigin_sync_activities_run.sql` | `bigin_sync_activities_run` |
| `scripts/009_mintsoft_client.sql` | `mintsoft_client` |
| `scripts/011_etl_sync_run.sql` | `etl_sync_run` (log unificado ETL) |
| `scripts/012–015_*.sql` | `mintsoft_asn_list`, `mintsoft_asn_analytics` |
| `scripts/016–017_*.sql` | `mintsoft_orders_list` |

Aplicación: `services/etl/schema_bootstrap.py` (`ensure_bigin_schema`, `ensure_mintsoft_schema`, `ensure_mintsoft_asn_schema`, `ensure_mintsoft_orders_schema`).

## Quién lee / escribe

| Proceso | Lee | Escribe |
|---------|-----|---------|
| `sync_bigin_deals` | Bigin API | `bigin_deal`, `bigin_sync_deals_run` |
| `sync_bigin_activities` | Bigin API | `bigin_activity` (+ ALTER columnas promovidas), `bigin_sync_activities_run` |
| `sync_mintsoft_clients` | Mintsoft `/api/Client` | `mintsoft_client`, `etl_sync_run` |
| `sync_mintsoft_asn` | Mintsoft `/api/ASN/List` | `mintsoft_asn_list`, `mintsoft_asn_analytics`, `etl_sync_run` |
| `sync_mintsoft_orders` | Mintsoft `/api/Order/List` | `mintsoft_orders_list`, `etl_sync_run` |
| `check_database.py` | — | — (solo `SELECT 1`) |
| Streamlit KPIs | API y/o PostgreSQL | — |

## Reglas de negocio en BD (Bigin)

1. **Deals:** un registro por `zoho_id`; upsert con congelación por `stage` (lista configurable).
2. **Activities:** un registro por `(activity_module, zoho_id)`; upsert con congelación por `status` (lista configurable).
3. **Payload:** JSON válido (sin `NaN` / `NaT` literales); ver sanitización en `services/api/bigin_activities.py`.
