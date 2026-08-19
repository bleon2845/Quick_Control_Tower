# ETL Bigin — Backend (deals y actividades)

## Resumen

| Job | Módulo | Comando |
|-----|--------|---------|
| Deals | `services.etl.sync_bigin_deals` | `python -m services.etl.sync_bigin_deals` |
| Actividades | `services.etl.sync_bigin_activities` | `python -m services.etl.sync_bigin_activities` |

Ambos llaman a `ensure_bigin_schema(engine)` antes de extraer (crean tablas si faltan).

## Deals (`sync_bigin_deals`)

1. **Extract:** `deals_to_dataframe()` → `get_bigin_deals()` (API `Pipelines`, campos desde metadata; **solo primera página** `per_page=200` en la implementación actual).
2. **Transform:** `transform_deals()` renombra columnas, parsea fechas/números, construye `payload` JSON.
3. **Load:** `upsert_deals()` — `INSERT … ON CONFLICT (zoho_id) DO UPDATE` (siempre actualiza, incluidas etapas terminales). Si `Stage` cambió respecto a la fila actual, antes se inserta en `bigin_deal_stage_history`.
4. **Analytics:** `refresh_bigin_deal_analytics()` repuebla `bigin_deal_analytics` desde `bigin_deal` + historial (timeline JSON y métricas de días).
5. **Log:** `register_sync()` → `bigin_sync_deals_run`.

## Actividades (`sync_bigin_activities`)

1. **Extract:** `activities_to_dataframe()` itera módulos (`Calls`, `Tasks`, `Events` por defecto o `BIGIN_ACTIVITY_MODULES`). Por módulo: metadata de campos → lotes de 50 campos (límite API) → paginación con `page` / `next_page_token` → fusión por `id`.
2. **Transform:** `transform_activities()` columnas núcleo + columnas **promovidas** desde API (`BIGIN_ACTIVITY_PROMOTED_COLUMNS` o lista por defecto en código) + `payload` con `_sanitize_for_json`.
3. **DDL dinámico:** `ensure_promoted_activity_columns()` — `ALTER TABLE bigin_activity ADD COLUMN IF NOT EXISTS <col> text` por cada columna promovida.
4. **Load:** upsert compuesto `(activity_module, zoho_id)` con congelación por `status`.
5. **Log:** `bigin_sync_activities_run`.

**Variables relevantes:**

| Variable | Efecto |
|----------|--------|
| `BIGIN_ACTIVITY_MODULES` | Módulos API separados por coma. |
| `BIGIN_ACTIVITY_PROMOTED_COLUMNS` | API names a materializar como columnas `text` (mapeo a snake_case). |
| `BIGIN_ACTIVITY_FROZEN_STATUSES` | Estados que no se sobrescriben en update. |

## Autenticación Bigin

- `get_bigin_access_token()` en `services/api/bigin_auth.py` cachea el access token en memoria para no saturar el endpoint OAuth.
- `invalidate_bigin_access_token()` limpia caché (p.ej. tras 401).

## Riesgos / límites

- **Deals:** sin paginación en `get_bigin_deals`, más de ~200 deals pueden no sincronizarse.
- **OAuth / API:** límites de tasa de Zoho; reintentos no implementados de forma genérica (fallos → excepción y log de error en sync).
- **`database.py`:** requiere `DATABASE_URL` al importar el módulo.

## Archivos clave

- `services/api/bigin_deals.py`, `bigin_activities.py`, `bigin_auth.py`, `bigin_config.py`
- `services/etl/sync_bigin_deals.py`, `sync_bigin_activities.py`, `schema_bootstrap.py`, `bigin_deal_analytics_transform.py`
