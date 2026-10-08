# Mantenimiento y guías de cambio — API y Backend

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
| Renombrar tabla | Actualizar SQL en ETL y consultas en `api/app/services/*`. |

## Cómo agregar nuevos módulos en la plataforma web

1. Crear ruta en `web/src/app/platform/<modulo>/`.
2. Añadir componentes en `web/src/components/<modulo>/`.
3. Exponer endpoints en `api/app/routers/` y servicios en `api/app/services/`.
4. Reutilizar lógica en `services/` cuando aplique.
5. Documentar en [platform-web-ui.md](../reference/platform-web-ui.md) y [internal-relationships-ui-api-backend.md](../reference/internal-relationships-ui-api-backend.md).

## EasyPost

| Cambio | Archivos |
|--------|----------|
| Nueva columna maestra | `020_easypost_rates.sql`, `easypost_constants`, `easypost_rates_service` |
| Cotización | `easypost_rate_quotes`, `api/app/services/rates/*`, UI `/platform/rates` |

## Mintsoft KPIs (PostgreSQL)

1. Tras cambiar transform inbound/outbound: re-ejecutar ETL analytics o sync completo.
2. En UI: invalidar caché KPI vía API o esperar TTL Redis.
3. Variables: `ETL_ORDERS_ANALYTICS_REFRESH_ALL` para backfill outbound analytics.

## Cómo agregar nuevos campos persistidos (Bigin)

**Deals:** extender DDL `001`, `transform_deals`, lista de columnas en `upsert_deals` / `_upsert_statement`.

**Activities:** preferir `BIGIN_ACTIVITY_PROMOTED_COLUMNS` para probar; luego fijar lista por defecto en `bigin_activities.py` o consolidar columnas en `003_bigin_activity.sql` para entornos nuevos.

## Cómo desplegar

1. **Entorno Python:** 3.11+ con `requirements.txt` y `api/requirements.txt`.
2. **Secretos:** `.env` en raíz (ver `.env.example`).
3. **Plataforma web:** `.\scripts\dev-enterprise.ps1` o `docker compose up -d api web`.
4. **ETL:** contenedor `scheduler` o `python -m services.etl.scheduler.scheduler`.
5. **`.env`:** obligatorio para KPIs Mintsoft en modo API (`BASE_URL`, `API_KEY`).

## Scheduler ETL en proceso (APScheduler)

Archivo: [`services/etl/scheduler/scheduler.py`](../services/etl/scheduler/scheduler.py).

1. `pip install -r requirements-etl.txt` (añade `APScheduler`).
2. Definir `DATABASE_URL` y credenciales Bigin en el entorno o en `.env` en la raíz del repo (el scheduler carga `.env` **antes** de importar los módulos que leen la BD).
3. Desde la raíz: `python -m services.etl.scheduler.scheduler`
4. Horario por defecto (cron en **UTC** del servidor; negocio Colombia UTC−5): **clients** lunes 03:00 UTC = domingo 22:00 Colombia; **QBO P&L** 06:00 UTC = 01:00 Colombia; **Primus** 06:15 UTC = 01:15 Colombia; **QuickApp quotes** 06:20 UTC = 01:20 Colombia; **Primus quotes** 06:22 UTC = 01:22 Colombia; **warehouse storage** 06:25 UTC = 01:25 Colombia; **ASN** 12:30/17:30/22:30 UTC = 07:30/12:30/17:30 Colombia; **orders** (+ orders_new) cada hora `:00` 11:00–23:00 UTC = 06:00–18:00 Colombia; **services_report_all** 01:00 UTC = 20:00 Colombia día anterior; **Bigin deals** 06:30/10:00/18:30/23:30 UTC = 01:30/05:00/13:30/18:30 Colombia (activities +5 min; no coincide con orders en punto); **easypost** pausado. Catálogo: [ETLScheduler.md](../modules/ETLScheduler.md).
5. Logs rotativos en `logs/scheduler.log` (la carpeta se crea sola; `logs/` está en `.gitignore`).

En Windows se puede registrar la misma línea en el **Programador de tareas** para arranque al inicio de sesión o como servicio con NSSM, etc.

## Tests

- Smoke: `python scripts/check_database.py`, `curl http://localhost:8000/health`, y navegación en http://localhost:3000/platform.

## Limpieza de columnas de prueba (activities)

Las columnas añadidas con `ADD COLUMN IF NOT EXISTS` **no** se eliminan solas al acortar `BIGIN_ACTIVITY_PROMOTED_COLUMNS`. Usar `ALTER TABLE bigin_activity DROP COLUMN …` manualmente cuando se estabilice el esquema.
