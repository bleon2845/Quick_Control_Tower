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

- Granularidad: **orden** (sin SKU, QTY ni COST).
- Columnas Excel: `CUSTOMER`, `REPORT DATE`, `RESOLUTION DATE`, `ORDER`, `TYPE`, `RESPONSIBLE`, `STATUS`, `COMMENTS`.
- Inbound: `ORDER` es el **ASN ID**. También se aceptan encabezados `ASN`, `ASN ID`, `PO`, `PO REFERENCE`.
- Clave única: **STREAM + ORDER** (`outbound` o `inbound`).
- Carga Excel: si **cualquier** ORDER del archivo ya existe en ese stream, se rechaza **todo** el archivo. El alta manual con el mismo ORDER sí actualiza.
- Tipos Outbound: `Late Despatch`, `Customer Delay`, `Carrier Delay`, `Warehouse Delay`, `Other`.
- Tipos Inbound: `Late Receipt`, `Customer Delay`, `Carrier Delay`, `Warehouse Delay`, `Other`.
- Fechas de evento: Outbound toma ORDER DATE / DESPATCH DATE de `mintsoft_orders_analytics`. Inbound toma BOOKED IN DATE de `mintsoft_asn_analytics` (ASN ID o PO reference).

## Permisos (todas las pestañas)

- Origen: `excel` o `manual`.
- Edición masiva (estado, tipo, responsable) y edición individual: cualquier usuario `company`.
- **Eliminar** (fila o selección): solo perfil `company_admin` (Administrador Quick). El API responde 403 al resto.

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
| GET | `/api/kpi/in-full` | Listado In Full (`limit`, `offset`, `q`, `customer`) |
| POST | `/api/kpi/in-full` | Alta / update manual In Full |
| POST | `/api/kpi/in-full/upload` | Excel In Full `.xlsx` |
| GET | `/api/kpi/in-full/template` | Plantilla In Full |
| PATCH | `/api/kpi/in-full/bulk` | Actualización por claves ORDER+SKU |
| POST | `/api/kpi/in-full/delete` | Eliminación In Full (solo `company_admin`) |
| GET | `/api/kpi/on-time` | Listado On Time (`stream` obligatorio) |
| POST | `/api/kpi/on-time` | Alta / update manual On Time |
| POST | `/api/kpi/on-time/upload` | Excel On Time `.xlsx` |
| GET | `/api/kpi/on-time/template` | Plantilla On Time por stream |
| PATCH | `/api/kpi/on-time/bulk` | Actualización por ORDER en el stream |
| POST | `/api/kpi/on-time/delete` | Eliminación On Time (solo `company_admin`) |

El listado acepta `customer` (coincide con el filtro Client: `UPPER(TRIM(CUSTOMER))`). `All` o vacío no restringe. Los usuarios `client` quedan forzados a su `clientShortname`.

La página **Outbound** muestra la sección **DETAIL IN FULL** con los registros In Full (AG Grid, colapsada por defecto).

# 5. UI

La página está en `AppShell` con tema Ledger ([page-ui.md](../platform/page-ui.md)). Tres pestañas; cada una con:

1. Loader Excel + descarga de plantilla
2. Formulario con los mismos campos (In Full incluye SKU/QTY/COST; On Time no)
3. Tabla de novedades ya cargadas + CSV, flags de selección, edición por fila
4. Botones **Eliminar** visibles solo para Administrador Quick

# 6. Archivos

| Capa | Archivo |
|------|---------|
| SQL | `scripts/077_kpi_in_full.sql`, `scripts/078_kpi_in_full_order.sql`, `scripts/109_kpi_on_time.sql` |
| Servicio | `services/kpi_in_full.py`, `services/kpi_on_time.py` |
| Router | `api/app/routers/kpi_in_full.py`, `api/app/routers/kpi_on_time.py` |
| UI | `web/src/components/kpi/CustomerKpiSettingsPage.tsx` |
| UI secciones | `InFullSettingsSection.tsx`, `OnTimeSettingsSection.tsx`, `InFullClaimForm.tsx`, `OnTimeClaimForm.tsx` |
| UI Outbound | `web/src/components/kpi/InFullDetailTablePanel.tsx` |
| Tests | `tests/test_kpi_in_full.py`, `tests/test_kpi_on_time.py` |
