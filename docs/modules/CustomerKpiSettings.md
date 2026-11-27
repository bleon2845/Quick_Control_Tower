# Customer KPI — Settings (On Time + In Full)

## Índice

1. [Introducción](#1-introducción)
2. [Reglas de negocio](#2-reglas-de-negocio)
3. [Tabla PostgreSQL](#3-tabla-postgresql)
4. [API](#4-api)
5. [UI](#5-ui)
6. [Archivos](#6-archivos)

---

# 1. Introducción

Settings de **Customer KPI** registra novedades de **On Time** (Outbound e Inbound) e **In Full** (Outbound). El dashboard Outbound usa las novedades **In Full** Approved para el KPI In Full de Orders Compliance. Las justifications On Time se almacenan aquí; aún no ajustan el KPI On Time de los dashboards.

**Ruta:** `/platform/customer-kpi/settings`  
**Visibilidad:** usuarios `company` (no aparece en el menú de clientes).

Pestañas:

1. **Outbound On Time**
2. **Outbound In Full**
3. **Inbound On Time**

# 2. Reglas de negocio

## Responsible

En In Full y On Time, **Responsible** admite `Quick` y `Customer`.

## In Full (Outbound)

- Columnas Excel: `CUSTOMER`, `REPORT DATE`, `RESOLUTION DATE`, `ORDER`, `TYPE`, `RESPONSIBLE`, `SKU`, `QTY`, `COST`, `STATUS`, `COMMENTS`. `ORDER DATE` y `DESPATCH DATE` se resuelven desde `mintsoft_orders_analytics` al guardar.
- Clave única: **ORDER + SKU** (texto recortado). No hay dos filas con la misma pareja.
- Carga Excel: si **cualquier** ORDER + SKU del archivo ya existe en BD, se rechaza **todo** el archivo y se informa solo la **primera** coincidencia. El alta manual con la misma pareja sí actualiza la fila existente.
- Filas sin ORDER o SKU se omiten y se reportan en `errors`.
- `QTY` y `COST` inválidos se guardan como nulos y se avisa en `errors`.
- Outbound **Orders Compliance** une estas novedades a `mintsoft_orders_analytics` por **CUSTOMER + ORDER normalizado** (se ignora el sufijo Mintsoft `-SO-` / `-ST-`). Solo STATUS **Approved / APROVED**. Varios SKUs de la misma orden cuentan **una sola orden**.

## On Time (Outbound e Inbound)

- No hay alta libre: la tabla muestra los mismos incumplimientos que **Late On-Time Orders** (Outbound) y **Late ASNs** (Inbound). Year / Month / Client son comunes a las tres pestañas y no se recargan al cambiar de pestaña. La tabla no carga hasta que los tres filtros tienen un valor distinto de `All`.
- Clic en una fila abre un modal para editar **Novedad**, **Responsible** y **Observation**.
- Novedad (lista): `Retraso en Asignación de Vehículo`, `Cliente Modifica Fecha de Entrega` (se irán añadiendo más).
- Responsible: `Quick` o `Customer`.
- Clave única al guardar: **STREAM + ORDER** (`outbound` usa `ORDERNUMBER`; `inbound` usa ASN `ID`).
- Las justifications aún no ajustan el KPI On Time de los dashboards.

## Permisos (todas las pestañas)

- In Full: origen `excel` o `manual`; edición masiva cualquier usuario `company`; **Eliminar** solo `company_admin`.
- On Time: guardar justificación cualquier usuario `company`.

# 3. Tabla PostgreSQL

## In Full

Script: `scripts/077_kpi_in_full.sql`  
Tabla: `kpi_in_full_novedad`  
PK: `(order_number, sku)`

Vista a grano orden: `scripts/078_kpi_in_full_order.sql` → `kpi_in_full_order`.

## On Time

Script: `scripts/109_kpi_on_time.sql`  
Tabla: `kpi_on_time_novedad`  
PK: `(stream, order_number)`  
`stream IN ('outbound', 'inbound')`.

La DDL se aplica sola en el primer request (`ensure_kpi_in_full_schema` / `ensure_kpi_on_time_schema`). En entornos controlados también se puede ejecutar el script a mano.

# 4. API

Prefijo In Full: `/api/kpi/in-full`. Prefijo On Time: `/api/kpi/on-time`. Lectura: `require_auth_context` (clientes solo ven su `CUSTOMER`). Alta/edición: `require_company_user`. Borrado: `require_company_admin`.

Los endpoints On Time exigen query `stream=outbound|inbound`.

| Método | Ruta | Uso |
|--------|------|-----|
| GET | `/api/kpi/in-full` | Listado In Full (`limit`, `offset`, `q`, `customer`, `year`, `month`) |
| POST | `/api/kpi/in-full` | Alta / update manual In Full |
| POST | `/api/kpi/in-full/upload` | Excel In Full `.xlsx` |
| GET | `/api/kpi/in-full/template` | Plantilla In Full |
| PATCH | `/api/kpi/in-full/bulk` | Actualización por claves ORDER+SKU |
| POST | `/api/kpi/in-full/delete` | Eliminación In Full (solo `company_admin`) |
| GET | `/api/kpi/on-time` | Late On Time / Late ASNs + justifications (`year`, `month`, `client`, `page`) |
| PUT | `/api/kpi/on-time/justification` | Guardar Novedad / Responsible / Observation |

El listado acepta `customer` (coincide con el filtro Client: `UPPER(TRIM(CUSTOMER))`). `All` o vacío no restringe. Los usuarios `client` quedan forzados a su `clientShortname`.

La página **Outbound** muestra la sección **DETAIL IN FULL** con los registros In Full (AG Grid, colapsada por defecto).

# 5. UI

La página está en `AppShell` con tema Ledger ([page-ui.md](../platform/page-ui.md)). Tres pestañas.

Filtros **Year / Month / Client** encima de las pestañas, persistentes al cambiar de pestaña. Las tablas no cargan hasta que los tres tienen un valor concreto (`All` no cuenta).

**On Time:** tabla Late On-Time / Late ASNs; clic abre modal de justificación.

**In Full:** loader Excel, formulario de alta y tabla de novedades filtrada por Year / Month / Client. Eliminar solo Administrador Quick.

# 6. Archivos

| Capa | Archivo |
|------|---------|
| SQL | `scripts/077_kpi_in_full.sql`, `scripts/078_kpi_in_full_order.sql`, `scripts/109_kpi_on_time.sql` |
| Servicio | `services/kpi_in_full.py`, `services/kpi_on_time.py` |
| Router | `api/app/routers/kpi_in_full.py`, `api/app/routers/kpi_on_time.py` |
| UI | `web/src/features/customer-kpi/components/CustomerKpiSettingsPage.tsx` |
| UI secciones | `InFullSettingsSection.tsx`, `OnTimeSettingsSection.tsx`, `InFullClaimForm.tsx`, `OnTimeClaimForm.tsx` |
| UI Outbound | `web/src/features/customer-kpi/components/InFullDetailTablePanel.tsx` |
| Tests | `tests/test_kpi_in_full.py`, `tests/test_kpi_on_time.py` |
