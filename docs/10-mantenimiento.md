# Mantenimiento y guías de cambio

## Qué modificar si cambia la API de Zoho Bigin

| Cambio | Archivos / acciones |
|--------|---------------------|
| Nuevo campo en deals | `transform_deals` + columnas en `001_bigin_deals.sql` + `upsert_deals` si debe persistir fuera de `payload`. |
| Nuevo módulo de actividades | `BIGIN_ACTIVITY_MODULES` y comprobar límites de 50 campos y paginación en `bigin_activities.py`. |
| Renombre de `api_name` en Zoho | Actualizar `rename_map` / columnas promovidas / `BIGIN_ACTIVITY_PROMOTED_COLUMNS`. |
| Nuevo data center / dominio API | `BIGIN_BASE_URL` y posiblemente `ZOHO_ACCOUNTS_BASE` en utilidades OAuth. |
| OAuth / scopes | Consola Zoho + regenerar refresh token (`generate_refresh_token.py`). |

## Qué modificar si cambia PostgreSQL

| Cambio | Acción |
|--------|--------|
| Nuevas tablas Bigin | Añadir `scripts/00X_*.sql` y registrar en `schema_bootstrap.py`. |
| Tipos de columnas promovidas (hoy `text`) | `ALTER COLUMN TYPE` manual o nueva migración; ajustar ETL si se parsean fechas en app. |
| Renombrar tabla | Actualizar SQL en ETL y cualquier consulta futura en Streamlit. |

## Cómo agregar nuevas páginas Streamlit

1. Crear `pages/Nombre_Descriptivo.py`.
2. `st.set_page_config` al inicio.
3. Importar `utils.ui` para consistencia visual si aplica.
4. Preferir `services.database.get_engine()` o import perezoso; `engine` es un proxy que no conecta hasta el primer uso.
5. Mintsoft: usar `require_mintsoft_config()` antes de llamadas API; no depender de `config` al importar el módulo.
6. Llamar `require_login()` tras `st.set_page_config` en cada página nueva.
7. Documentar en [05-streamlit.md](05-streamlit.md) y [11-relaciones-internas.md](11-relaciones-internas.md).

## Inventory (modo online)

| Cambio | Archivos |
|--------|----------|
| Nuevas columnas en snapshot | `023_inventory_validation.sql`, `inventory_db.save_inventory_snapshot`, `inventory_lookup.INVENTORY_FILE_COLUMNS` |
| Nuevo dato en validación | `inventory_scan_validation` + `insert_scan_validation` |
| DDL en entornos existentes | Ejecutar `ensure_inventory_schema(engine)` o script `023` manual |

## EasyPost

| Cambio | Archivos |
|--------|----------|
| Nueva columna maestra | `020_easypost_rates.sql`, `easypost_constants`, `easypost_rates_service` |
| Cotización | `easypost_rate_quotes`, página `Rates_EasyPost.py` |

## Mintsoft KPIs (PostgreSQL)

1. Tras cambiar transform inbound/outbound: re-ejecutar ETL analytics o sync completo.
2. En UI: **Refresh PostgreSQL data** para limpiar caché Streamlit.
3. Variables: `ETL_ORDERS_ANALYTICS_REFRESH_ALL` para backfill outbound analytics.

## Cómo agregar nuevos campos persistidos (Bigin)

**Deals:** extender DDL `001`, `transform_deals`, lista de columnas en `upsert_deals` / `_upsert_statement`.

**Activities:** preferir `BIGIN_ACTIVITY_PROMOTED_COLUMNS` para probar; luego fijar lista por defecto en `bigin_activities.py` o consolidar columnas en `003_bigin_activity.sql` para entornos nuevos.

## Cómo desplegar

1. **Entorno Python:** 3.x con dependencias del proyecto (`requirements` si existe; si no, derivar de imports: streamlit, pandas, sqlalchemy, psycopg2-binary, requests, plotly, openpyxl, python-dotenv, …).
2. **Secretos:** copiar `secrets.toml.example` → `secrets.toml` en servidor o inyectar env vars equivalentes.
3. **Streamlit:** `streamlit run Home.py` detrás de reverse proxy si es producción; considerar autenticación a nivel de red.
4. **ETL:** programar `python -m services.etl.sync_bigin_deals` y `sync_bigin_activities` con misma `DATABASE_URL` y credenciales Bigin.
5. **`.env`:** obligatorio para páginas que importan `services.config` (Outbound/Inbound con API WMS).

## Scheduler ETL en proceso (APScheduler)

Archivo: [`services/etl/scheduler/scheduler.py`](../services/etl/scheduler/scheduler.py).

1. `pip install -r requirements-etl.txt` (añade `APScheduler`).
2. Definir `DATABASE_URL` y credenciales Bigin en el entorno o en `.env` en la raíz del repo (el scheduler carga `.env` **antes** de importar los módulos que leen la BD).
3. Desde la raíz: `python -m services.etl.scheduler.scheduler`
4. Horario por defecto: **deals** cada 15 min en `:00`, `:15`, `:30`, `:45`; **activities** en `:05`, `:20`, `:35`, `:50` (hora local del proceso). Cada `run_sync` aplica `ensure_bigin_schema` (incluye tablas nuevas de deals/analytics si faltan).
5. Logs rotativos en `logs/scheduler.log` (la carpeta se crea sola; `logs/` está en `.gitignore`).

En Windows se puede registrar la misma línea en el **Programador de tareas** para arranque al inicio de sesión o como servicio con NSSM, etc.

## Tests

- Smoke API: probar con `python scripts/check_database.py` y carga manual en Streamlit.

## Limpieza de columnas de prueba (activities)

Las columnas añadidas con `ADD COLUMN IF NOT EXISTS` **no** se eliminan solas al acortar `BIGIN_ACTIVITY_PROMOTED_COLUMNS`. Usar `ALTER TABLE bigin_activity DROP COLUMN …` manualmente cuando se estabilice el esquema.
