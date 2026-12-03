# Capas Warehouse — ronda 3: Operational Overview

Inventario (Paso 0) antes de mover:
- `public.mintsoft_orders_new` → `analytics.overview_order_line`
- `public.operational_overview_snapshot_run` → `analytics.overview_snapshot_run`
- `public.operational_overview_snapshot_section` → `analytics.overview_snapshot_section`
- `public.operational_overview_snapshot_order` → `analytics.overview_snapshot_order`
- `public.operational_overview_snapshot_status` → `analytics.overview_snapshot_status`

Fecha: 2026-12-02. Misma receta que ASN (126) y Orders (128).

## Decisión: sin raw para orders_new

No se agrega `raw` específico de Overview. `sync_mintsoft_orders_new` usa el mismo `GET /api/Order/List` que el histórico, con otros filtros/clientes; un upsert a `raw.mintsoft_order` pisaría el payload completo de la ronda 2. El snapshot operativo vive solo en analytics.

## Resumen

| Objeto hoy | Destino | Escritores | Lectores warehouse | Contract pendiente |
|---|---|---|---|---|
| `mintsoft_orders_new` | `analytics.overview_order_line` | sync_mintsoft_orders_new (TRUNCATE/DELETE + INSERT) | dashboard, hourly, snapshot SELECT, CLI | — |
| `operational_overview_snapshot_run` | `analytics.overview_snapshot_run` | snapshot INSERT | hourly, snapshot deltas | — |
| `…_snapshot_section` | `analytics.overview_snapshot_section` | snapshot INSERT | snapshot deltas | — |
| `…_snapshot_order` | `analytics.overview_snapshot_order` | snapshot INSERT | snapshot deltas | — |
| `…_snapshot_status` | `analytics.overview_snapshot_status` | snapshot INSERT | hourly | — |

**TRUNCATE / DELETE / COPY / to_sql** sobre estas tablas:
- `sync_mintsoft_orders_new.py`: **TRUNCATE** o **DELETE** + **INSERT** sobre `mintsoft_orders_new` (debe apuntar a la tabla analytics; TRUNCATE falla sobre vista).
- Snapshots: solo **INSERT** (sin TRUNCATE de las cuatro).
- **COPY / pandas.to_sql**: ninguno.

**FKs** (061, 102): `section` / `order` / `status` → `snapshot_run(id) ON DELETE CASCADE`. Viajan con `SET SCHEMA` (mismas OIDs de constraint).

**Índices que viajan:** `idx_mintsoft_orders_new_*`, `idx_operational_overview_snapshot_run_captured`, `idx_operational_overview_snapshot_order_lookup`, `idx_operational_overview_snapshot_status_run`.

## `mintsoft_orders_new`

| archivo:línea | módulo | operación | tras capas |
|---|---|---|---|
| `services/etl/sync_mintsoft_orders_new.py` (~120–128, clear/insert) | warehouse/ETL | TRUNCATE / DELETE / INSERT | → analytics |
| `services/operational_overview_snapshot.py:28` | warehouse | SELECT | → analytics |
| `services/operational_overview_dashboard.py:85,102` | warehouse | SELECT | → analytics |
| `services/operational_overview_hourly.py:76` | warehouse | SELECT | → analytics |
| `scripts/sync_mintsoft_orders_new.py:38` | warehouse/CLI | SELECT | → analytics |
| `scripts/055–060` | DDL | CREATE/ALTER/INDEX | histórico |

## Snapshots (`run` / `section` / `order` / `status`)

| archivo:línea | módulo | operación | tras capas |
|---|---|---|---|
| `services/operational_overview_snapshot.py` INSERT run/section/order/status | warehouse | INSERT | → analytics |
| `services/operational_overview_snapshot.py` SELECT previous* | warehouse | SELECT | → analytics |
| `services/operational_overview_hourly.py:90–104` | warehouse | SELECT JOIN | → analytics |
| `scripts/061`, `102` | DDL | CREATE + FK + INDEX | histórico |

`send_warehouse_hourly_email.py` / `scheduler.py`: orquestación (pipeline name); SQL vía hourly/dashboard.

`orders_list.py`: solo comentario de clientes ETL; sin SQL a estas tablas.

`api/app/routers/operational_overview.py`: `require_warehouse_relations` + 503; sin SQL directo.

## Flujo objetivo

```text
Mintsoft Order/List (clientes Overview)
  → (sin raw propio; ver decisión arriba)
  → analytics.overview_order_line     (TRUNCATE/DELETE + INSERT)
  → analytics.overview_snapshot_*     (post-ETL)
  → dashboard / hourly / correo
```

Vistas temporales en `public` con los cinco nombres viejos.
