# Customer KPI — Settings (IN FULL)

## Índice

1. [Introducción](#1-introducción)
2. [Reglas de negocio](#2-reglas-de-negocio)
3. [Tabla PostgreSQL](#3-tabla-postgresql)
4. [API](#4-api)
5. [UI](#5-ui)
6. [Archivos](#6-archivos)

---

# 1. Introducción

Settings de **Customer KPI** registra novedades **IN FULL** (faltantes, daños, ajustes). El dashboard Outbound usa esas novedades para el KPI **In Full** de Orders Compliance.

**Ruta:** `/platform/customer-kpi/settings`  
**Visibilidad:** usuarios `company` (no aparece en el menú de clientes).

# 2. Reglas de negocio

- Columnas Excel: `CUSTOMER`, `REPORT DATE`, `RESOLUTION DATE`, `ORDER`, `TYPE`, `RESPONSIBLE`, `SKU`, `QTY`, `COST`, `STATUS`, `COMMENTS`. `ORDER DATE` y `DESPATCH DATE` se resuelven desde `mintsoft_orders_analytics` al guardar.
- Clave única: **ORDER + SKU** (texto recortado). No hay dos filas con la misma pareja.
- Carga Excel: si **cualquier** ORDER + SKU del archivo ya existe en BD, se rechaza **todo** el archivo y se informa solo la **primera** coincidencia. El alta manual con la misma pareja sí actualiza la fila existente.
- Filas sin ORDER o SKU se omiten y se reportan en `errors`.
- `QTY` y `COST` inválidos se guardan como nulos y se avisa en `errors`.
- Origen: `excel` o `manual`.
- Edición masiva (estado, tipo, responsable) y edición individual: cualquier usuario `company`.
- **Eliminar** (fila o selección): solo perfil `company_admin` (Administrador Quick). El API responde 403 al resto.
- Outbound **Orders Compliance** une estas novedades a `mintsoft_orders_analytics` por **CUSTOMER + ORDER normalizado** (se ignora el sufijo Mintsoft `-SO-` / `-ST-`). Solo STATUS **Approved / APROVED**. Varios SKUs de la misma orden cuentan **una sola orden**.

# 3. Tabla PostgreSQL

Script: `scripts/077_kpi_in_full.sql`  
Tabla de líneas: `kpi_in_full_novedad`  
PK: `(order_number, sku)`

Vista a grano orden: `scripts/078_kpi_in_full_order.sql` → `kpi_in_full_order`  
(`customer`, `order_number`, `sku_count`). Es la tabla de join hacia `mintsoft_orders_analytics`.

La DDL se aplica sola en el primer request (`ensure_kpi_in_full_schema`). En entornos controlados también se puede ejecutar el script a mano.

# 4. API

Prefijo `/api/kpi/in-full`. Lectura: `require_auth_context` (clientes solo ven su `CUSTOMER`). Alta/edición: `require_company_user`. Borrado: `require_company_admin`.

| Método | Ruta | Uso |
|--------|------|-----|
| GET | `/api/kpi/in-full` | Listado (`limit`, `offset`, `q`, `customer`) |
| POST | `/api/kpi/in-full` | Alta / update manual |
| POST | `/api/kpi/in-full/upload` | Excel `.xlsx` |
| GET | `/api/kpi/in-full/template` | Plantilla vacía |
| PATCH | `/api/kpi/in-full/bulk` | Actualización por claves ORDER+SKU |
| POST | `/api/kpi/in-full/delete` | Eliminación (solo `company_admin`) |

El listado acepta `customer` (coincide con el filtro Client de Outbound: `UPPER(TRIM(CUSTOMER))`). `All` o vacío no restringe. Los usuarios `client` quedan forzados a su `clientShortname`.

La página **Outbound** muestra la sección **DETAIL IN FULL** con los mismos registros (AG Grid, colapsada por defecto).

# 5. UI

La página está en `AppShell` con tema Ledger ([page-ui.md](../platform/page-ui.md)). Sección **IN FULL** con:

1. Loader Excel + descarga de plantilla
2. Formulario con los mismos campos
3. Tabla de novedades ya cargadas + CSV, flags de selección, edición por fila
4. Botones **Eliminar** visibles solo para Administrador Quick

# 6. Archivos

| Capa | Archivo |
|------|---------|
| SQL | `scripts/077_kpi_in_full.sql`, `scripts/078_kpi_in_full_order.sql` |
| Servicio | `services/kpi_in_full.py` |
| Router | `api/app/routers/kpi_in_full.py` |
| UI | `web/src/components/kpi/CustomerKpiSettingsPage.tsx` |
| UI Outbound | `web/src/components/kpi/InFullDetailTablePanel.tsx` |
| Tests | `tests/test_kpi_in_full.py` |
