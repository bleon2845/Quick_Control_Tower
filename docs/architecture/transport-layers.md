# Capas Transport (Brokerage) — Primus + QuickApp

Inventario Paso 0 antes de mover. Misma receta que Warehouse rondas 1–5.

Fecha: 2026-12-09. Siguiente script: **143**.

## Decisiones de destino (§8.2)

| Hoy | Destino | Por qué |
|---|---|---|
| `primus_api_extract` | `raw.primus_api_extract` | Historial append-only con `payload jsonb` de la API. **No** cumple aún `source` / `external_id` / `UNIQUE(source, external_id)` (PK `id` serial; varias filas por `bol_id`). No se cambian columnas en esta ronda. |
| `primus_shipments` | `staging.primus_shipment` | Copia normalizada upsert por `bol_id` + payload; no es mart de dashboard. |
| `primus_quotes` | `staging.primus_quote` | Idem, upsert por `cost_quote_id`. |
| `quickapp_quotes` | `staging.quickapp_quote` | Snapshot BI Smart quotations (DELETE período + INSERT); fuente para analytics Finance. |
| `primus_shipments_analytics` | `analytics.shipment` | Mart del dashboard Brokerage. |
| `primus_shipments_open` | `analytics.shipment_open` | Partición operativa leída por Finance proyección y ETL. |
| `primus_shipments_closed` | `analytics.shipment_closed` | Terminales; ETL deja de perseguir. |
| `primus_brokerage_sync_meta` | `transport.sync_meta` | Watermark del módulo Transport (no es ops global ni raw). |

Fuera de alcance: `quickapp_quotes_analytics`, `primus` / `primus_analytics` (Finance), `bi_smart_*`, `easypost_*`, Quotes públicas.

## DDL en runtime (retirar en esta ronda)

| Función | Archivo | Qué hace | Quién / cuándo |
|---|---|---|---|
| `ensure_primus_api_schema` | `schema_bootstrap.py` | Re-ejecuta 062–065, 068–069, 074 | sync quotes/shipments/finance_daily/ytd; api_extract `--also-shipments` |
| `ensure_primus_api_extract_schema` | idem | Re-ejecuta 068 | `sync_primus_api_extract` |
| `ensure_primus_open_closed_schema` | idem | Re-ejecuta 069 | sin callers directos |
| `ensure_primus_shipments_analytics_schema` | `primus_shipments_analytics_transform.py` | 064, 065, **073** (ALTER + sync_meta) | cada refresh analytics / watermark |
| `ensure_quickapp_quotes_schema` | `finance_quickapp_quotes.py` | 047 + **ALTER ADD bl** + DROP legado | sync_quickapp_quotes; `ensure_finance_registers_schema` |

Pendiente (Finance / otra ronda): `ensure_quickapp_quotes_analytics_schema` (049 + DROP shape), `ensure_primus_analytics_schema`, `ensure_etl_log_schema`.

## Escritores

| Tabla | archivo | operación |
|---|---|---|
| extract | `sync_primus_api_extract.py` | INSERT append |
| shipments | `sync_primus_shipments.py` | UPSERT |
| quotes | `sync_primus_quotes.py` | UPSERT |
| quickapp | `sync_quickapp_quotes.py` | DELETE período + INSERT |
| analytics | `primus_shipments_analytics_transform.py` | UPSERT |
| open/closed | `primus_open_closed.py` | UPSERT + DELETE open |
| sync_meta | transform `bump_brokerage_sync_watermark` | UPSERT |
| user_name | `scripts/backfill_primus_sales_rep.py` | UPDATE |

Orquestación: `sync_primus_finance_daily`, `sync_primus_ytd_backfill`, api_extract `--also-shipments`.

## Lectores

| Tabla | Lectores | Dueño |
|---|---|---|
| analytics.shipment | `api/.../brokerage/data_service`, `brokerage_*`, export sample | Transport |
| sync_meta | `brokerage_analysis` | Transport |
| quotes / shipments | `brokerage_analysis`, quotes panel sync badge | Transport |
| quickapp_quote | quotes panel badge; `finance_quickapp_quotes_analytics` (FROM) | Transport / Finance |
| shipment_open | `finance_primus_from_api` | Finance |
| primus_shipments (existencia) | `public_freight_quotes` seed | Quotes — vista OK |

Página: `/platform/brokerage` ← `api/app/routers/brokerage.py`.

## Horario ETL (ventana deploy)

| Job | UTC | Colombia |
|---|---|---|
| `primus_finance_daily` | **06:15** | 01:15 |
| `quickapp_quotes` | **06:20** | 01:20 |
| `primus_quotes` | **06:22** | 01:22 |
| BI Smart | 01:00 | — |
| Storage | 06:25 | — |
| orders | :00 | — |

Fuera de 06:15–06:25 UTC y de BI Smart / orders.
