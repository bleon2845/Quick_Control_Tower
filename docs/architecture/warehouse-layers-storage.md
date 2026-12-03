# Capas Warehouse — ronda 5: Storage

Inventario (Paso 0) antes de mover.

Fecha: 2026-12-03. Misma receta que rondas 1–4.

## Decisión: sin raw para ProductsInLocationReport

No se agrega `raw` del reporte diario. `warehouse_storage_location` / `analytics.storage_location_snapshot` ya es copia casi literal del API (historial por `etl_date`). Un raw aparte duplicaría filas sin ganar reconstrucción.

## Resumen

| Hoy | Destino | Escritores | Lectores Warehouse | Lectores Finance |
|---|---|---|---|---|
| (nuevo) | `raw.mintsoft_location` | warehouse_location_store (antes de normalizar) | — | — |
| `warehouse_location` | `warehouse.location` | location_store DELETE + execute_values INSERT | occupancy, location_store SELECT, API | — |
| `warehouse_storage_location` | `analytics.storage_location_snapshot` | finance_warehouse_storage DELETE+INSERT | occupancy SELECT | finance_warehouse_storage / billing / tables (vía storage) |

**TRUNCATE / COPY / to_sql / DDL runtime** sobre estas tablas: **ninguno** tras B2 (finance_warehouse_schema solo `require_relations`). Escrituras: DELETE + INSERT / execute_values.

**DDL histórico:** 087 CREATE, 088 ALTER+INDEX, 089 CREATE+INDEX, 119 ALTER PK — no reaplicar tras el movimiento (fallarían sobre vistas).

## `warehouse_location`

| archivo:línea | dueño | operación | tras capas |
|---|---|---|---|
| `services/warehouse_location_store.py` DELETE + execute_values INSERT | Warehouse | DELETE / INSERT | → warehouse.location + raw |
| `services/warehouse_location_store.py` SELECT layout | Warehouse | SELECT | → warehouse.location |
| `services/warehouse_storage_occupancy.py` SELECT name | Warehouse | SELECT | → warehouse.location |
| `services/etl/sync_warehouse_locations.py` | Warehouse | orquesta | — |
| `api/app/routers/warehouse_locations.py` | Warehouse | HTTP | — |
| `scripts/089` | DDL | CREATE | histórico |

## `warehouse_storage_location`

| archivo:línea | dueño | operación | tras capas |
|---|---|---|---|
| `services/finance_warehouse_storage.py` DELETE/INSERT snapshot | Finance (ETL diario) | DELETE / INSERT | → analytics |
| `services/finance_warehouse_storage.py` SELECT billing | Finance | SELECT | → analytics |
| `services/warehouse_storage_occupancy.py` SELECT | Warehouse | SELECT | → analytics |
| `api/.../tables_service.py`, upload_service | Finance | vía storage | → analytics |
| `scripts/087–088`, `119` | DDL | CREATE/ALTER | histórico |

## Flujo

```text
GET /api/Warehouse/{id}/Location/ALL  (botón Storage, no scheduler)
  → raw.mintsoft_location
  → warehouse.location

GET ProductsInLocationReport  (06:25 UTC)
  → analytics.storage_location_snapshot
  → Storage ocupación + Finance billing
```

Vistas compat: `public.warehouse_location`, `public.warehouse_storage_location`.


`raw.mintsoft_location.external_id` = `<warehouse_id>:<mintsoft_id>`, igual que la PK de `warehouse.location`, para que dos bodegas con el mismo ID de ubicación no se pisen en raw.
