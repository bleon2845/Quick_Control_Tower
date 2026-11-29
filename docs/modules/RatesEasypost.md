# Rates EasyPost

Rates EasyPost: UI en **Next.js** (`/platform/rates`) y API en **FastAPI** (`/api/rates/*`). La lógica de negocio sigue en [`services/easypost_rates_service.py`](../../services/easypost_rates_service.py).

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/rates/meta` | Filas en base maestra + últimas corridas |
| `GET` | `/api/rates/template` | Plantilla Excel |
| `POST` | `/api/rates/master/preview` | Validar archivo (multipart) |
| `POST` | `/api/rates/master` | Reemplazar `easypost_rates` (SSE: `progress`, `complete`, `error`) |
| `POST` | `/api/rates/quote/immediate` | Cotización inmediata + persistencia (SSE) |
| `POST` | `/api/rates/quote/weekly` | Cotización semanal manual sobre maestra (SSE) |
| `POST` | `/api/rates/validate/fedex` | Validar carrier FedEx en EasyPost |
| `GET` | `/api/rates/runs/{runId}/export` | Excel de corrida guardada |

Autenticación: rol **company** (`require_company_user`), igual que Finances/Commercial.

## Tablas PostgreSQL

- `easypost_rates` — base maestra
- `easypost_rate_quote_run` — metadatos de corrida
- `easypost_rate_quotes` — filas de cotización

DDL: scripts `020`–`022`, bootstrap `ensure_easypost_schema`.

## Scheduler

Job semanal: `services/etl/sync_easypost_weekly_rates.py` → cotiza toda la maestra y persiste como corrida `weekly`. **El cron del scheduler está pausado**; ejecución manual o desde UI Rates. Calendario: [ETLScheduler.md](ETLScheduler.md).

## Variables

| Variable | Uso |
|----------|-----|
| `EASYPOST_API_KEY` | API EasyPost (cotizaciones y validación FedEx) |
| `DATABASE_URL` | PostgreSQL del proyecto |

## Frontend

- Ruta: `web/src/app/platform/rates/page.tsx`
- Componente: `web/src/features/rates/`
- Cliente API: `web/src/lib/api.ts`, SSE: `web/src/lib/ratesStream.ts`

## Diseño

La página vive en `web/src/features/rates/` dentro de `AppShell` (`data-theme="cabina"`).

## Avance de la corrida

El evento SSE `progress` trae `done`, `total` y `pct`. El porcentaje es `min(100, redondeo(hechos / total × 100))`. Si el total es 0, `pct` es 0. La regla está en `qct/modules/rates/`.

El stream responde `Cache-Control: no-cache`. `RATES_PAYLOAD_VERSION` es `progress-1` (`qct/modules/rates/api.py`). Una caché de respuesta futura debe incluir esa versión.
