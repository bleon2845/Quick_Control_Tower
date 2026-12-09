# Finances

Migración a Next.js + FastAPI en `/platform/finances`. La interfaz está en `web/src/features/finance/`.

## Índice

1. [Alcance implementado](#alcance-implementado)
2. [API de dashboard](#api-de-dashboard-apifinance)
3. [API de cargue de archivos](#api-de-cargue-de-archivos)
4. [Carga Blue Jay Trucking y Quick Logistics](#carga-blue-jay-trucking-y-quick-logistics)
5. [Frontend](#frontend)
6. [Verificación](#verificación)
7. [HISTORY BUDGET y Budget Compliance](#history-budget-sección-superior)
8. [Carga secuencial de archivos](#carga-secuencial-de-archivos)
9. [Registro contable](#1-registro-contable-blue-jay--quick-logistics)
10. [File Primus](#2-file-primus)
11. [Resumen de ingresos](#3-resumen-de-ingresos-matriz)
12. [Referencias](#referencias)

---

## Alcance implementado

| Fase | Entregable |
|------|------------|
| **A** | Filtros (mes análisis + BL), KPI cards YTD (Compl. Acc. Bud. = Invoiced YTD / Budget YTD hasta el mes de análisis), Budget Compliance, gauges de ejecución |
| **B** | Charts mensuales (YTD total, heatmap BL con # clientes, heatmap clientes por BL), tablas lazy paginadas (quotes, customers) |
| **C** | SSE progresivo, TanStack Query SWR, ChartCard, export PNG, caché Redis/memoria |
| **D** | Settings: cargue secuencial de archivos, Analysis pipeline, Close Month, updates Budget/Customer/New customer |
| **E** | Billing (`/platform/finances/billing`): tarifario (Settings), PalletSizes desde Mintsoft Product/List en el ETL ASN, Receiving + Storage + Outbound por cliente, snapshot Storage diario (`etl_date`), charts y reportes desplegables |

**Rutas en la aplicación:**

| Ruta | Componente | Descripción |
|------|------------|-------------|
| `/platform/finances` | `FinancesDashboard.tsx` | Dashboard principal (KPIs, charts, tablas) |
| `/platform/finances/billing` | `FinancesBillingPage.tsx` | Billing Warehouse (Inbound, Storage, Outbound) |
| `/platform/finances/settings` | `FinancesSettingsPage.tsx` | Cargue de archivos y ejecución de Analysis |
| `/platform/finances/settings/customers` | `FinancesCustomersPage.tsx` | Catálogo de clientes (`customer_quickbooks`): listado, filtros, alta, edición y carga masiva CSV/Excel. Visible para cualquier usuario company. |

**Auth:** solo usuarios `company` (`require_company_user`).

**Carga rápida:** el front usa `NEXT_PUBLIC_FINANCE_API_MODE=snapshot` (`GET /snapshot/stream`). Un job diario **05:20 Colombia** (`finance_dashboard_snapshots`) arma las vistas JSON del **mes default (regla día 10)** y del último Analysis, más el snapshot de Not Yet Invoiced. **No** recalcula analytics QBO desde cero ni 18 meses. Corre después del lote ETL y Bigin 05:00, **aunque algún ETL haya fallado**. El stream sirve ese JSON aunque Bigin de la tarde o QBO hayan corrido después (PROSP. 90% queda el de las 05:20). Close Month borra el JSON de ese mes para forzar recálculo. Redis dura 6 h y se calienta al terminar el job. La clave de Redis y la de `dashboard_snapshot` llevan la versión `budget-compliance-2` (`FINANCE_PAYLOAD_VERSION`). Si esa clave aún no existe, el stream sirve `budget-compliance-1` para no dejar el dashboard vacío. Los importes de QuickBooks están en USD. Las sumas actuales son correctas. Si una fuente llega después en otra moneda, hay que conservar la moneda antes de sumar.

Un despliegue con campos nuevos deja de leer las respuestas y los snapshots del formato anterior: el stream vuelve al cálculo en vivo hasta el job de las 05:20. Filtros distintos de All caen a cálculo en vivo. Analysis también refresca el snapshot del mes analizado.

---

## API de dashboard (`/api/finance`)

```
GET  /meta
GET  /summary?year=&month=&businessLine=
GET  /charts?year=&month=
GET  /tables/meta?year=&month=&businessLine=&bdm=&customer=
GET  /tables?table=quotes|customers|warehouse_asn_pallets|warehouse_storage_locations&page=&pageSize=
GET  /stream          → SSE summary → charts → tables_meta → done (cálculo en vivo)
GET  /snapshot/stream → mismo SSE leyendo `dashboard_snapshot` (fallback a vivo)
POST /cache/invalidate
POST /close-month              body: { year, month }  → cierra Budget Compliance del mes
GET  /general-tariff           ?year=&month=&client=   → Summary semanal (lun–dom, dentro del mes)
GET  /general-tariff/template  ?client=                → CSV con las tarifas del cliente
POST /general-tariff           multipart file + client → reemplaza tarifas de ese cliente (`scripts/106`)
GET  /outbound-orders          ?year=&month=&client=   → Fulfillment Landers B2C despachado
GET  /catalog/customers        ?customer=&bdm=&assignedBdm=
POST /catalog/customers        alta (todos los campos de negocio obligatorios)
PUT  /catalog/customers        edición; body.originalNameCustomer identifica la fila; campos de perfil pueden ir vacíos (se puede actualizar un solo campo). Copia Assigned BDM a analytics de Customer Summary e invalida Redis.
```

**Catálogo de clientes:** tabla `customer_quickbooks` con perfil (`090`) y auditoría `created_at` / `created_by` / `updated_at` / `updated_by` (`scripts/099_customer_quickbooks_audit.sql`). Crear y actualizar (modal o archivo) graban el email del usuario. Alta/edición copian Assigned BDM a `quickbooks_customer_analytics` y tablas hermanas. Filtros: Cliente, BDM, BDM asignado. El archivo masivo no reconstruye analytics QBO salvo BDM-dependent; invalida la caché Redis de Finances. Customer Summary pisa Assigned BDM con el catálogo vigente.

---

## API de cargue de archivos

Router: `api/app/routers/finance.py`  
Servicio: `api/app/services/finance/upload_service.py`  
Sesión en memoria por usuario: `api/app/services/finance/session_store.py`

```
GET  /uploads/status
POST /uploads/clear-system-files
POST /uploads/{kind}              multipart/form-data, campo file
POST /uploads/budget/commit
POST /uploads/customer/commit
POST /uploads/newcustomer/commit
POST /uploads/analytics/refresh
GET  /templates/{kind}            budget | customer | newcustomer | warehouse_tariff
POST /uploads/warehouse-pallets/refresh   body: { year, month }
GET  /analysis/status
POST /analysis/run
```

### Tipos de cargue (`UploadKind`)

| `kind` (URL) | UI (Settings) | Parser / servicio | Orden |
|--------------|---------------|-------------------|-------|
| `blue_jay` | Blue Jay Trucking | `parse_finance_register` | 1 — siempre habilitado |
| `quick_logistics` | Quick Logistics | `parse_finance_register` | 2 — requiere Blue Jay cargado |
| `primus` | Primus (opcional) | `parse_primus_file` | Override manual; fuente preferida = API ETL 06:15 UTC / 01:15 Colombia |
| `budget` | Budget file | `parse_budget_file` + commit | Independiente |
| `customer` | Customer file (UI en **Customers**, no Settings) | `parse_customer_file` + upsert (alta y update) | Independiente |
| `newcustomer` | New customer by BDM | `parse_newcustomer_by_bdm_file` + commit | Independiente |
| `warehouse_tariff` | Tarifario warehouse | `parse_warehouse_tariff_file` + upsert inmediato | Independiente; reemplaza filas de los clientes del archivo |

### Reglas de sesión

- Cada usuario autenticado tiene una sesión en memoria (`FinanceUploadSession`).
- Al volver a cargar **Blue Jay**, se invalidan Quick Logistics, Primus y el último pipeline.
- Al volver a cargar **Quick Logistics**, se invalidan Primus y el último pipeline.
- `sessionFilesReady` = **Blue Jay + Quick Logistics** cargados (Primus ya no es obligatorio).
- `analysisInputsReady` = `sessionFilesReady` **o** existen filas en PostgreSQL en `quickbooks`.
- Tras un **Analysis** exitoso se vacían Blue Jay, Quick Logistics y Primus de la sesión (los loaders de SYSTEM FILES vuelven a *Choose file*). Lo mismo al salir de Settings (`POST /uploads/clear-system-files`), salvo que haya un upload o Analysis en curso. Budget / Customer / New customer pendientes no se tocan.
- `POST /uploads/clear-system-files` debe declararse **antes** de `POST /uploads/{kind}`.

### Respuesta de cargue exitoso

```json
{
  "ok": true,
  "rows": 12345,
  "blueJay": { "loaded": true, "rows": 12345 },
  "quickLogistics": { "loaded": false, "rows": 0 },
  "primus": { "loaded": false, "rows": 0 },
  "sessionFilesReady": false,
  ...
}
```

### Errores habituales

| Código | Causa |
|--------|-------|
| 400 | Archivo inválido, encabezados faltantes, orden de cargue incorrecto |
| 503 | Falta dependencia Excel en el API (`openpyxl`) |

---

## Carga Blue Jay Trucking y Quick Logistics

Ambos archivos usan **el mismo parser** (`services/finance_register_parser.py`).  
Next.js y la API FastAPI comparten esta lógica.

### Formatos aceptados (frontend)

| Archivo | Extensiones (`accept`) |
|---------|------------------------|
| Blue Jay Trucking | `.csv`, `.xlsx`, `.xls` |
| Quick Logistics | `.csv`, `.xlsx`, `.xls` |

### Columnas canónicas requeridas

El parser busca una fila (dentro de las primeras **250** filas del archivo) que contenga **todas** estas columnas, en cualquier posición horizontal:

| Columna canónica | Uso |
|------------------|-----|
| `Date` | Fecha de la transacción |
| `Transaction Type` | Tipo (Invoice, Payment, etc.) |
| `Num` | Número de documento |
| `Name` | Cliente / entidad |
| `Memo/Description` | Descripción o memo |
| `Account` | Cuenta contable (centro de costos) |
| `Split` | Cuenta split |
| `Amount` | Monto |
| `Balance` | Saldo |

### Homologación de encabezados (aliases)

Si el export de QuickBooks trae nombres alternativos, el parser los normaliza al nombre canónico antes de validar la fila de títulos. La comparación es **insensible a mayúsculas** y colapsa espacios múltiples.

| Nombre en el archivo exportado | Se interpreta como |
|--------------------------------|--------------------|
| `Date` | `Date` |
| `Transaction date` | `Date` |
| `Transaction Type` | `Transaction Type` |
| `Num` | `Num` |
| `Name` | `Name` |
| `Memo/Description` | `Memo/Description` |
| `Memo` | `Memo/Description` |
| `Description` | `Memo/Description` |
| `Account` | `Account` |
| `Full name` | `Account` |
| **`Account Name`** | **`Account`** |
| `Split` | `Split` |
| `Item split account` | `Split` |
| `Amount` | `Amount` |
| `Balance` | `Balance` |

> **Nota:** `Account Name` se agregó para alinear exports recientes de QuickBooks que usan ese encabezado en lugar de `Full name` o `Account`. Aplica igual a Blue Jay y Quick Logistics.

Implementación: diccionario `_HEADER_ALIASES` en `services/finance_register_parser.py`.

### Detección de filas de datos

| Parámetro | Valor | Descripción |
|-----------|-------|-------------|
| `_MAX_HEADER_SCAN_ROWS` | `250` | Máximo de filas escaneadas buscando encabezados |
| `DEFAULT_DATA_ROW_OFFSET` | `2` | Primera fila de datos: normalmente 2 filas debajo del encabezado |
| Rango de búsqueda de datos | `+1` a `+7` filas bajo encabezado | Si no hay fecha en la fila preferida, busca la primera con fecha válida |
| Fin de datos | Última fila con fecha en columna `Date` | Filas posteriores sin fecha se ignoran |

### Lectura de archivo

| Formato | Comportamiento |
|---------|----------------|
| `.csv` | Intenta encodings `utf-8`, `latin-1`, `cp1252` |
| `.xlsx` / `.xls` | `pandas.read_excel` (requiere `openpyxl` en el entorno API) |

### Normalización post-lectura

- `Date` → `datetime`
- `Amount`, `Balance` → numérico (se eliminan comas de miles en texto)

### Flujo end-to-end (Next.js)

```
FinancesSettingsPage.tsx
  → apiUploadFinanceFile(token, "blue_jay" | "quick_logistics", file)
  → POST /api/finance/uploads/{kind}
  → upload_finance_file(user_id, kind, file_bytes, filename)
  → parse_finance_register(...)
  → DataFrame en sesión (blue_jay | quick_logistics)
  → GET /uploads/status refleja loaded + rows
```

Tras cargar los tres archivos de sistema, el usuario ejecuta **Analysis** (`POST /analysis/run`), que consolida registros, asigna Business Line y sincroniza PostgreSQL (`quickbooks`, analytics derivados, etc.). Ver [Finances.md](Finances.md) para persistencia y reglas de negocio post-Analysis.

### Tests

`tests/test_finance_register_parser.py` — valida homologación `Account Name` → `Account` y parseo de registro con encabezados alternativos.

---

## Frontend

| Ruta | Componente |
|------|------------|
| `/platform/finances` | redirect → `/platform/finances/dashboard` |
| `/platform/finances/dashboard` | `FinancesDashboard.tsx` |
| `/platform/finances/billing` | `FinancesBillingPage.tsx` (`WarehouseBillingSection`) |
| `/platform/finances/settings` | `FinancesSettingsPage.tsx` |
| `/platform/finances/settings/customers` | `FinancesCustomersPage.tsx` |

## Diseño

Chrome Ledger: [page-ui.md](../platform/page-ui.md), tarjetas [cards-ui.md](../platform/cards-ui.md), gráficas `qct-ledger` / `LEDGER_COLORS`, tablas [tables-ui.md](../platform/tables-ui.md). Acciones: `btn-primary` (no `text-white` sobre fondo ink). Títulos de página en Title Case.

En Settings, Analysis Month y el mes de Warehouse pallets no usan el `<select>` nativo (en Windows el listado se pintaba negro). Usan `LedgerSelect`: lista blanca en el primer clic.
| Hook dashboard | `useFinanceProgressiveDashboard.ts` |
| Charts | `finance/charts/options.ts` (ECharts + heatmap) |

Reutiliza: `KpiRefreshIndicator`, `KpiSectionHeader`, `ChartCard`, `LazyEChart`, `DataTable`, `QueryProvider`.  
Estándares UI: [page-ui.md](../platform/page-ui.md) · [cards-ui.md](../platform/cards-ui.md) · [graphs-ui.md](../platform/graphs-ui.md) · [tables-ui.md](../platform/tables-ui.md).

---

## Verificación

```powershell
uvicorn api.app.main:app --reload --port 8000
cd web && npm run dev:clean
# Login company user → /platform/finances/settings
```

```powershell
cd web && npm run build
python -m pytest tests/test_finance_register_parser.py -q
python -c "from api.app.routers.finance import router; print(router.prefix)"
```

### Checklist de cargue Blue Jay / Quick Logistics

1. Subir archivo Blue Jay (`.csv` / `.xlsx` / `.xls`) — debe mostrar filas cargadas.
2. Subir Quick Logistics — habilitado solo tras Blue Jay.
3. Verificar en archivo fuente que existan las 9 columnas (o sus aliases de la tabla anterior).
4. Si falla con mensaje de encabezados faltantes, revisar si falta algún alias; el caso conocido es `Account Name` → `Account`.

---

## HISTORY BUDGET (sección superior)

- Título en pantalla: **HISTORY BUDGET** (carga de presupuesto y tabla histórica).
- Por cada mes visible: columna de **presupuesto** (`Jan 2026`, …) y columna **`Jan 2026 FACTURADO`**.
- **FACTURADO (histórico):** tabla **`quickbooks_analytics`** (ETL `refresh_quickbooks_analytics` tras guardar en **quickbooks**): reclasifica Name/Memo con reglas Business Line, mapea a BL y suma Amount por mes/año.
- Filtros del sidebar (Year / Month / Period) aplican a presupuesto y FACTURADO histórico.

### BUDGET COMPLIANCE (multi-usuario)

- Al abrir la pantalla, los indicadores se cargan **automáticamente desde PostgreSQL** (no hace falta subir archivos si ya hay snapshots).
- El mes por defecto sigue la **misma regla que el ETL QBO** (Colombia): días **1–10 inclusive** abren el **mes anterior**; desde el **día 11**, el **mes calendario actual**. El último Analysis (`quickapp_analytics`) ya no define el default.
- El selector **Analysis month** incluye el mes calendario actual, meses con datos operativos y **cualquier mes con presupuesto en `budget`**, aunque el mes anterior no esté cerrado o el mes sea futuro (p. ej. noviembre/diciembre cargados en octubre). Budget Compliance, forecast y YTD usan el presupuesto de ese mes al seleccionarlo.
- Selector **Analysis month** en el sidebar; botón **Refresh PostgreSQL data** invalida caché y recarga desde BD.
- **UPLOADS** queda al final de la página (colapsado): solo para ingesta o actualización de fuentes.
- Módulo de contexto: `services/finance_view_context.py` (periodo default, token de caché, banner de frescura).
- En el dashboard, debajo de Filtros, hay un panel desplegable **Cómo se actualizan los datos** (cerrado por defecto): horario Colombia, ventana por fuente y cuándo empieza el mes siguiente.
- Banner del filtro (`dataStatus`): **QuickBooks** usa el ETL diario `quickbooks_qbo` (`Automatically Update`) o el Analysis/Excel de emergencia (`finance_analysis_quickbooks`, `Manual Update`) — gana el más reciente. **Primus** usa la última carga **manual de archivo Primus** (`finance_primus_file`) o la última corrida del scheduler (`primus_finance_daily` / `primus_api_extract`). Un Analysis de Blue Jay + Quick Logistics **no** actualiza la hora de Primus. **QuickApp** (ETL `quickapp_quotes` 01:20 Colombia) como `Automatically Update`.
- Cierre de mes (`POST /api/finance/close-month`): el administrador confirma el mes del filtro Analysis en Settings. Para ese mes, Budget Compliance deja IN PROGRESS y **PROSP. 90%** en 0 e iguala INVOICED = ACCUMULATED TOTAL = CLOSING FORECAST = **CLOSING + DEALS**. En **Month-over-Month Invoiced Customers**, el bloque Invoiced / In Progress / Total pasa al mes siguiente. Tabla `finance_closed_month` (`scripts/076_finance_closed_month.sql`).
- Todos los usuarios ven la misma matriz leyendo desde PostgreSQL (`services/finance_multisuser.py`).
- **Quick Books:** tabla **`quickbooks`** (sync al pulsar **Analysis**).
- **Primus:** tabla **`primus`** (reemplazo completo al cargar el archivo).
- **QuickApp:** tabla **`staging.quickapp_quote`** (vista `public.quickapp_quotes`) / **`quickapp_quotes_analytics`**. ETL diario **01:20 Colombia** (06:20 UTC), después de Primus.
- Metadatos de última sync: **`finance_snapshot_meta`** (`quickbooks`, `primus`).
- **Analysis pipeline:** checklist visual en pantalla (expander *Analysis pipeline — table updates*) y un registro por tabla en **`etl_sync_run`** (`pipeline` = `finance_analysis_*`, mismo `batch_id` por ejecución; resumen en `finance_analysis`).

## Carga secuencial de archivos

| Orden | Archivo | Habilitación | Módulo |
|------|---------|--------------|--------|
| 1 | File Blue Jay Trucking | Siempre | `services/finance_register_parser.py` |
| 2 | File Quick Logistics | Tras éxito del paso 1 | `services/finance_register_parser.py` |
| 3 | File Primus | Tras éxito del paso 2 | `services/finance_primus_parser.py` |

Si se vuelve a cargar un archivo anterior, se invalidan los pasos posteriores (session state).

---

## 1. Registro contable (Blue Jay + Quick Logistics)

### Parser: `finance_register_parser.py`

- Detecta fila de encabezados: Date, Transaction Type, Num, Name, Memo/Description, Account, Split, Amount, Balance.
- Los encabezados pueden empezar en cualquier columna.
- Datos: desde ~2 filas bajo el encabezado hasta la última fila con **Date** válida.
- **Homologación de nombres alternativos (QuickBooks):** `Transaction date` → Date; `Description` → Memo/Description; `Full name` / **`Account Name`** → Account; `Item split account` → Split.
- Documentación completa del cargue en Next.js: [Carga Blue Jay Trucking y Quick Logistics](#carga-blue-jay-trucking-y-quick-logistics).

### Business Line: `finance_business_line.py`

Tras pulsar **Analysis**, se consolidan ambos archivos y se asigna **Business Line** según centro de costos en **Name** y texto en **Memo/Description** (reglas 501010, 502010, 505010, 506010, 507010, fallback LTL/FTL en memo, etc.).

### Persistencia PostgreSQL (`quickbooks`)

- Módulo: `services/finance_db.py` — script `scripts/026_quickbooks_primus.sql`.
- Tras la consolidación y clasificación, al pulsar **Analysis** se sincroniza la tabla **`quickbooks`** y se ejecuta **`refresh_quickbooks_analytics()`**.
- El ETL diario **`sync_quickbooks_qbo`** (01:00 Colombia / 06:00 UTC) escribe el mismo registro desde P&L Detail de QBO (ingresos + costos/gastos). `num` puede ser nulo (Expenses). FACTURADO y tablas de clientes usan solo Invoice / Credit Memo / Sales Receipt.
- El Excel de Settings queda como **emergencia**: mismas transformaciones. Si el archivo es solo ingresos, no borra Bills/Expenses del ETL.
- Sincronización Analysis: para cada par **(Date, Entity)** presente en el lote cargado, se **eliminan** las filas existentes de ese par (solo tipos ingreso si el archivo no trae costos) y se **insertan** todas las del archivo (permite **`Num` repetidos o nulos**).
- Clave técnica: **`id`** (serial). **`Num`** ya no es único.
- Columnas: Date, Transaction Type, Num, Name, Memo/Description, Account, Split, Amount, Balance, Entity, Business Line.
- **`quickbooks_analytics`:** agregado `(bl, year, month, facturado)` para HISTORY BUDGET (`scripts/027_quickbooks_analytics.sql`).

---

## 2. File Primus

### Parser: `finance_primus_parser.py`

1. **Formato:** si el archivo viene en pocas líneas separadas por comas, se divide por comas; si no, lectura CSV/Excel normal.
2. **Filas:** se elimina la **primera fila**; la **segunda** son encabezados; desde la tercera, datos.
3. **BillTo Amount:** valores numéricos con separador decimal `.` se normalizan a `,` y se parsean a float.
4. **Columnas requeridas:** `BillTo Amount`, `Current Status`, `Mode`.
5. **Filtro de estado:** se excluyen filas con **Current Status** = `INVOICED`, `CANCELED`, `CANCELED BY CARRIER` (y variantes `CANCELLED*`).
6. **Filtro Mode (matriz Budget Compliance):**
   - **Mode** = `LTL` → fila **INGRESO INTERSTATE LTL**
   - **Mode** = `FULL TRUCKLOAD` → fila **INGRESO INTERSTATE FTL**

### Fuente API (preferida) — opcional el upload

- El upload de Primus en Settings es **opcional**. Analysis solo exige **Blue Jay + Quick Logistics** (o snapshot `quickbooks` en BD).
- Job diario **06:15 UTC** (01:15 Colombia; ver [ETLScheduler.md](ETLScheduler.md)) (`sync_primus_finance_daily`):
  1. `bookDateFrom` = **MIN(book_date)** de ``analytics.shipment_open`` (abiertos). Si vacío: `PRIMUS_OPEN_SYNC_FALLBACK_DAYS` (default 90).
  2. Append ``raw.primus_api_extract`` solo de BOLs **no** ya finalizados.
  3. Upsert ``staging.primus_shipment`` + ``analytics.shipment`` (Transport) excluyendo ya cerrados.
  4. Partición: abiertos → ``analytics.shipment_open``; `INVOICED` / `CANCELED` / `CANCELED BY CARRIER` → ``analytics.shipment_closed`` (no se persiguen después).
  5. Proyecta el **mes actual** a Finances ``primus`` + ``primus_analytics``.
- Carga inicial / validación: `python -m services.etl.sync_primus_api_extract [--start … --end …] [--also-shipments] [--from-oldest-open]`
- Mapper: `services/finance_primus_from_api.py` (`FTL`→`FULL TRUCKLOAD`, BillTo desde invoice/customer quote, status desde `lastStatusInternal`).

### Clasificación y totales hacia la matriz (LTL y FULL TRUCKLOAD)

Tras ejecutar **Analysis**, cada fila válida (LTL o FULL TRUCKLOAD) recibe **Columna resumen** con las mismas reglas:

| Condición | Columna resumen (interna) | Etiqueta en UI |
|-----------|---------------------------|----------------|
| `Current Status` = `READY TO INVOICE` | **APROBADO NO FACTURADO** | APPROVED – PENDING INVOICING |
| `Current Status` ≠ `READY TO INVOICE` (y no excluido) | **EN EJECUCIÓN** | IN PROGRESS |

**COMPLETED - PENDING APPROVAL** (`FINALIZADO NO APROBADO`) no se llena desde Primus; solo desde BI Smart.

Estos importes se **suman** al generar el resumen (no reemplazan otros orígenes en la misma celda).

### Persistencia PostgreSQL (`primus`)

- Al **cargar** el archivo Primus solo se parsea y se **reemplaza** la tabla **`primus`** (`sync_primus_snapshot`). No se calculan totales ni matriz en este paso.
- Clave única: columna **`BOL#`** del archivo (alias `BOL` aceptado en detección).
- Cada fila se almacena como `row_data` (JSONB) con todas las columnas del export.

### Persistencia PostgreSQL (`primus_analytics`)

- Tras **Analysis** se lee **`primus`** desde BD, se aplican filtros/agregados y se reemplaza **`primus_analytics`** (`refresh_primus_analytics`).
- **`quickapp_analytics`** y **`quickapp_service_classification`** se actualizan **solo al pulsar Analysis** (mes/año del dropdown, mismas reglas que Budget Compliance para el agregado).
- Agregado por **mode**, **current_status**, **columna_resumen** con suma de **billto_amount** y conteo de filas.
- Incluye todos los **Mode** del archivo; Budget Compliance usa LTL y FULL TRUCKLOAD según la tabla anterior.

---

## 3. Resumen de ingresos (matriz)

### Fuente BI Smart

- Tabla local: `bi_smart_services_report_all` (ETL `services/etl/sync_services_report_all.py`, scheduler **01:00 UTC** = 20:00 Colombia del día anterior). Quotes: `quickapp_quotes` a las **06:20 UTC** / 01:20 Colombia.
- Mes seleccionado en pantalla: filtro por **`fecha_solicitud`** (origen BI Smart: **Fecha de Solicitud**) en ese mes calendario.
- Detalle fila a fila: **FILES → DETAIL TABLES → Show QuickApp Detail**.

### Filas (BL)

- INGRESO TRANSFER
- INGRESO DEDICATED
- INGRESO DRAYAGE
- INGRESO INTERSTATE LTL
- INGRESO INTERSTATE FTL
- INGRESO BODEGA QUICK
- TOTAL (suma de filas anteriores, solo columnas con reglas)

### Columnas

| Columna | ¿Se llena? | Notas |
|---------|------------|--------|
| FACTURADO | No | Sin reglas definidas |
| APROBADO NO FACTURADO | Sí | BI Smart + Primus (LTL / FULL TRUCKLOAD) |
| FINALIZADO NO APROBADO | Sí | Solo BI Smart |
| EN EJECUCIÓN | Sí | BI Smart + Primus (LTL / FULL TRUCKLOAD) |
| TOTAL ACUMULADO | No | Sin reglas definidas |
| % CUMPLIMIENTO | No | Sin reglas definidas |

### Reglas BI Smart (1–12) — `finance_services_summary.py`

Línea **FLORIDA LOCAL INLAND FREIGHT**:

| Tipo de Servicio | Estado | Invoicing status | Columna |
|------------------|--------|------------------|---------|
| AIRPORT TRANSFER, FTL, LTL | Finalizado | To be invoiced | APROBADO NO FACTURADO → **INGRESO TRANSFER** |
| DEDICATED, DISTRIBUTION | Finalizado | To be invoiced | APROBADO NO FACTURADO → **INGRESO DEDICATED** |
| AIRPORT TRANSFER, FTL, LTL | Finalizado | Pending approval | FINALIZADO NO APROBADO → **INGRESO TRANSFER** |
| DEDICATED, DISTRIBUTION | Finalizado | Pending approval | FINALIZADO NO APROBADO → **INGRESO DEDICATED** |
| AIRPORT TRANSFER, FTL, LTL | Asignado, En Transito, En Espera | Pending approval | EN EJECUCIÓN → **INGRESO TRANSFER** |
| DEDICATED, DISTRIBUTION | Asignado, En Transito, En Espera | Pending approval | EN EJECUCIÓN → **INGRESO DEDICATED** |

Línea **INTERSTATE INLAND FREIGHT**:

| Tipo de Servicio | Estado | Invoicing status | Columna |
|------------------|--------|------------------|---------|
| DRAYAGE | Finalizado | To be invoiced | APROBADO NO FACTURADO → **INGRESO DRAYAGE** |
| FTL | Finalizado | To be invoiced | APROBADO NO FACTURADO → **INGRESO INTERSTATE FTL** |
| DRAYAGE | Finalizado | Pending approval | FINALIZADO NO APROBADO → **INGRESO DRAYAGE** |
| FTL | Finalizado | Pending approval | FINALIZADO NO APROBADO → **INGRESO INTERSTATE FTL** |
| DRAYAGE | Asignado, En Transito, En Espera | Pending approval | EN EJECUCIÓN → **INGRESO DRAYAGE** |
| FTL | Asignado, En Transito, En Espera | Pending approval | EN EJECUCIÓN → **INGRESO INTERSTATE FTL** |

**INGRESO INTERSTATE LTL** y **INGRESO BODEGA QUICK** no reciben filas desde BI Smart con estas reglas; LTL se completa con **File Primus** (Mode = LTL). **INGRESO INTERSTATE FTL** recibe además totales Primus con Mode = FULL TRUCKLOAD (además de BI Smart con Tipo FTL).

### Festivos (días hábiles)

- Tabla PostgreSQL: **`finance_holidays`** (`scripts/035_finance_holidays.sql`).
- Al primer uso se siembran las fechas de ``US_HOLIDAYS``; Budget Compliance y **Work Days** leen desde BD. El 12 oct 2026 **no** es festivo (octubre 2026 = 22 hábiles lun–vie).
- Columnas de cierre en resumen BL: **CLOSING FORECAST** = ACCUMULATED TOTAL + (ACCUMULATED TOTAL / Cutoff Days) × Remaining Working Days (FTL resta 2 días hábiles al remaining). **DRAYAGE desde diciembre 2026** no proyecta ritmo: CLOSING FORECAST = ACCUMULATED TOTAL (y % COMPL. FORECAST / CLOSING + DEALS / % COMPL. + DEALS usan ese valor). Noviembre 2026 y meses cerrados no usan ritmo ni IN PROGRESS: INVOICED = ACCUMULATED = CLOSING. **WH QUICK** = INVOICED + IN PROGRESS. **% COMPL. FORECAST** = CLOSING FORECAST / BUDGET. **CLOSING + DEALS** y **% COMPL. + (DEALS 90%)** usan ese mismo CLOSING FORECAST.
- **PROSP. 90%** = monto de deals Bigin **abiertos** con probabilidad **90%** cuya **`closing_date`** (Closing_Date del ETL `sync_bigin_deals` → `bigin_deal` / `bigin_deal_analytics`) cae en el **mes de Analysis** de Budget Compliance. Esa fecha es el cierre previsto del deal; no se usa `created_time`. Sin `closing_date`, o con fecha de otro mes, el deal no entra. Mapeo de BL: LOCAL→TRANSFER, DEDICATED→DEDICATED, DRAYAGE→DRAYAGE, LTL→LTL, FTL→FTL, WAREHOUSE/FULFILLMENT→WH QUICK. MULTILINEA y OTHER no se asignan. En modo snapshot la columna es la del job **05:20** (tras Bigin 05:00); los Bigin de 13:30/18:30 no recargan Finances. Tras Close Month la columna queda en 0 para ese mes. Implementación: `services/finance_prospecting_90.py`.
- **CLOSING + DEALS** = CLOSING FORECAST + PROSP. 90%.
- **% COMPL. + (DEALS 90%)** = CLOSING + DEALS / BUDGET. Tras Close Month, PROSP. 90% = 0 y las dos columnas nuevas coinciden con CLOSING FORECAST y % COMPL. FORECAST.

### ETL de servicios (referencia)

Solo este job (manual o scheduler 01:00 UTC / 20:00 Colombia del día anterior), desde la raíz del repo con venv y `.env`:

```bash
python -m services.etl.sync_services_report_all
```

Actualiza solo `bi_smart_services_report_all`. Las tablas `quickapp_analytics` y `quickapp_service_classification` se refrescan en **Analysis**.  
Configuración: `BI_SMART_DATABASE_URL` (base `bi_smart`), destino `DATABASE_URL` (base del proyecto, p. ej. `usa_operation`). Fecha origen: **Fecha de solicitud**.

### Reconstruir analytics de QuickBooks desde cero

Si **`quickbooks`** ya tiene histórico pero **`quickbooks_analytics`**, **`quickbooks_customer_analytics`** o **`quickbooks_customer_bl_analytics`** no se actualizaron (sync interrumpido, carga manual, etc.):

**CLI (recomendado):**

```bash
python scripts/refresh_quickbooks_analytics.py
```

### Extracción de prueba QuickBooks Online (P&L)

No sustituye Analysis ni la tabla `quickbooks`. Usa `QB_CLIENT_ID` / `QB_CLIENT_SECRET` y realm por compañía. El refresh token vigente está en `quickbooks_oauth_token`; `QB_*_REFRESH_TOKEN` en `.env` es solo bootstrap / reconnect.

```bash
python -m services.etl.sync_quickbooks_qbo_extract_test --start 2026-09-01 --full-month --report ProfitAndLossDetail
python -m services.etl.sync_quickbooks_qbo_extract_test --start 2026-09-01 --full-month --report ProfitAndLoss
python scripts/compare_qbo_extract_vs_upload.py --year 2026 --month 9
```

Tablas: `quickbooks_qbo_extract_test` (filas QBO) y `quickbooks_qbo_extract_compare` (MATCHED / ONLY_QBO / ONLY_UPLOAD vs el registro cargado). CSV locales: `data/qbo-extract-review/`.

**Desde la UI:** sección **UPDATES** → expander **QuickBooks analytics rebuild** → **Refresh analytics from quickbooks**.

Ambas opciones llaman a `refresh_all_quickbooks_derived_analytics_from_scratch()` en `services/finance_analytics_refresh.py`: borran y recalculan **`quickbooks_analytics`**, **`quickbooks_customer_analytics`**, **`quickbooks_customer_bl_analytics`** y **`quickbooks_commercial_ytd`** leyendo todo el contenido actual de **`quickbooks`**.

### Commercial Performance YTD

- Tabla PostgreSQL: **`quickbooks_commercial_ytd`** (`scripts/031_quickbooks_commercial_ytd.sql`) — montos mensuales por **BDM** (comercial).
- Se actualiza en **Analysis** (meses afectados) y con **Refresh analytics from quickbooks**.
- Sección **COMMERCIAL PERFORMANCE YTD** en pantalla: tabla YTD, gráfica de barras acumulada, tarjetas por comercial y alertas de crecimiento. Excluye **Renta** y **Descartar**. Tarjetas, tabla y gráficas suman solo Invoice / Credit Memo / Sales Receipt **positivos**; los créditos no bajan el YTD y se revisan en **Negative income transactions**.
- En Budget Compliance, tras **Customers without BDM assignment**, la tabla **Negative income transactions** (`negative_income`) lista ingresos con Amount < 0 (YTD hasta el mes de análisis): Date, Transaction Type, Num, Name, BDM, ASSIGNED BDM, Amount, Business Line, Entity, Memo.
- Tabla PostgreSQL: **`quickbooks_newcustomer_by_bdm`** (`scripts/032_quickbooks_newcustomer_by_bdm.sql`) — un registro por **`name_customer`**, **BDM**, mes y **`amount`** (cliente sin ingresos en meses anteriores del histórico en `quickbooks_customer_analytics`). El cálculo empieza el mes siguiente al primer período con datos.

### Customers (dashboard)

Heatmap **Customers by Business Line** (`customerBlHeatmap`): mismas filas que las tarjetas (1 Business Line … N Business Lines), no TRANSFER/LTL/etc. Cada mes cuenta clientes distintos facturados (`amount > 0`) según cuántas BL distintas facturaron ese mes, con Δ% MoM. Color por crecimiento (—, < 0%, 0–10%, ≥ 10%). Última fila **Total**: suma de la columna (clientes distintos facturados ese mes) y su Δ% MoM. **Invoiced by Business Line** tiene toggle **Summary** (monto + compliance %) y **Clients** (conteo + avg $/cliente por BL).

**BDM** = comercial de la transacción (a menudo `CORPORATIVO`). **ASSIGNED BDM** = dueño de cuenta en el catálogo `customer_quickbooks` (`scripts/071_customer_assigned_bdm.sql`). En las tablas siguientes, **ASSIGNED BDM** se muestra **inmediatamente después de BDM**.

| Título UI | `table` API | Columnas fijas |
|-----------|-------------|----------------|
| Month-over-Month Invoiced Customers | `mom_customers` | Name Customer, **BDM**, **ASSIGNED BDM**, Business Line, meses, Total. En el **mes abierto** (el siguiente al último Close Month, o el mes calendario si no hay cierre) el mes se desdobla en **`{Mon YYYY} Invoiced`**, **`{Mon YYYY} In Progress`** y **`{Mon YYYY} Total`** (Invoiced + In Progress). Tras **Close Month**, ese bloque pasa al mes siguiente y el mes cerrado vuelve a una sola columna facturada. In Progress = Primus LTL/FTL abiertos (`Third Party`) + QuickApp del mes (`Empresa`); WH QUICK no se reparte por cliente. |
| Customers Not Yet Invoiced vs Previous Month | `inactive_customers` | Priority, Name Customer, **BDM**, **ASSIGNED BDM**, Business Line, Prior Month Amount. Snapshot `quickbooks_customer_inactive_bl_snapshot`: se reconstruye en el ETL QBO (~01:00 Colombia), en el job de vistas 05:20 y en Analysis. |
| Customer Summary | `customers` | Name Customer, **BDM**, **ASSIGNED BDM**, Business Line, meses facturados, Total (sin el desdoble In Progress del mes abierto) |

Implementación: `services/finance_customer_summary.py`, `services/finance_mom_customers.py`, `services/finance_customer_inactive_bl.py`, `api/app/services/finance/tables_service.py`. El mes abierto lo resuelve `open_finance_month()` en `services/finance_closed_month.py`. Si el snapshot no trae `assigned_bdm`, se completa desde el catálogo al armar la tabla.

Carga masiva: **Finances → Customers** (plantilla, descarga del catálogo y archivo). Columnas: `NAME CUSTOMER`, `BDM`, `ASSIGNED BDM`, `CUSTOMER PROFILE`, `INDUSTRY`, `ORIGIN COUNTRY`, `CUSTOMER LANGUAGE`, `REGION`. `NAME CUSTOMER` + `BDM` + `ASSIGNED BDM` son obligatorios. Si el nombre ya existe se **actualiza**; si no, se crea. Columnas de perfil ausentes no se pisan en un update. El commit reconstruye analytics dependientes de BDM. Settings ya no tiene el uploader de clientes.

---

## Billing Warehouse

Página `/platform/finances/billing` (el payload sigue visible con BL **All** o **WH QUICK**; la página no muestra aún el filtro de Business Line) y tarifario en Settings.

**Tablas:** `warehouse_tariff` (`scripts/085_warehouse_billing.sql`). Columnas ASN: `analytics.asn_line` (vista compat `mintsoft_asn_analytics`) con `pallet_sizes`, `qty_pallets`, `product_id` (`scripts/086_asn_pallet_sizes.sql`). Snapshot Storage: `analytics.storage_location_snapshot` (vista compat `public.warehouse_storage_location`; scripts `087`/`088`/`119`/`132`) con PK `(etl_date, client_id, product_in_location_id)`.

**Tarifario (Client, Service, Item, Fee):** upload `warehouse_tariff` aplica de inmediato y reemplaza las filas de cada cliente presente en el archivo. Receiving usa `In x Pallet`; Storage usa `Pallet (up to 48 x 40 x 60 inches)`; Outbound usa `Out Pallet`.

**PalletSizes:** no se guarda catálogo de productos. El ETL `sync_mintsoft_asn` llama `GET /api/Product/List` por cliente, hace join por `item_productid` (fallback SKU) y escribe `pallet_sizes` + `qty_pallets = quantity_booked / PalletSizes` en analytics. Filas nuevas se rellenan si `pallet_sizes` está vacío.

**Recálculo:** Settings → Recalcular PalletSizes exige **año/mes**. `POST /uploads/warehouse-pallets/refresh` `{ year, month }` vuelve a consultar Mintsoft y **sobrescribe** PalletSizes/Qty Pallets solo en ASN con `booked_in_date` de ese mes. El mismo job captura `GET /api/Reports/ProductsInLocationReport` y escribe el snapshot Storage del **día** (`etl_date` Colombia).

**Receiving:** monto = `qty_pallets` × fee Receiving (`In x Pallet`). `qty_pallets` se muestra con 1 decimal. SKU sin PalletSizes se marca en rojo (`highlightMissingPalletSizes`). Reporte `warehouse_asn_pallets`.

**Storage:** ETL diario `sync_warehouse_storage` a las **06:25 UTC** (01:25 Colombia), después de QBO / Primus / QuickApp. Una fila por ubicación-SKU con la fecha del ETL para histórico. El billing del mes usa el `MAX(etl_date)` de ese mes.

- `% ocupación` = `Quantity / PalletSizes × 100` (1 decimal).
- `Type = Allocation`: `qty_pallets = 1` por **ubicación**. Las filas extra de la misma ubicación quedan en 0 y `Status = Location Duplied`.
- El reporte `ProductsInLocationReport` pagina con `PageNo` de 1000 filas. Sin eso el snapshot de Benecasa se cortaba en el pasillo T y faltaban U–Z, AA y AB.
- `Type = Quarantine`: `qty_pallets = Quantity / PalletSizes` (1 decimal).
- Fee Storage del tarifario. Reporte `warehouse_storage_locations`.

**Outbound:** `NumberOfParcels` ya vive en `mintsoft_orders_list.row_payload` y `mintsoft_orders_analytics.analytics_row` (cabecera Mintsoft, repetido por SKU). Liquidación del mes por `despatch_date` de órdenes **DESPATCHED**.

- Un cobro por **orden**: `NumberOfParcels` × fee Outbound (`Out Pallet`).
- Si la orden tiene varios SKUs, el campo se cobra solo en la **primera línea**; el resto queda en 0 pallets.
- Pallets a 1 decimal. Órdenes sin `NumberOfParcels` se marcan en rojo (`highlightMissingParcels`). Reporte `warehouse_outbound_orders`.

**Filtros de la página:** mes de análisis y **Client** (`warehouseClient`) en el mismo panel. No hay filtro de Business Line en Billing. El cliente aplica a `GET /api/finance/warehouse-billing` y a las tablas lazy. No altera el dashboard de Finances.

**Banner de actualización:** Inbound (`mintsoft_asn`), Outbound (`mintsoft_orders`) y Storage (`warehouse_storage`), con el mismo formato Manual/Automatically Update. No muestra QuickBooks, Primus ni QuickApp.

**Alerta Benecasa:** si una ubicación con `Type` distinto de Quarantine del cliente Benecasa tiene más de 2 SKU distintos, la página muestra un aviso con warehouse, location, type y cantidad de SKU (`skuLocationAlerts`). Quarantine no entra en la alerta.

**KPI cards:** tres tarjetas Ledger (Inbound / Storage / Outbound), borde izquierdo de estado, valor en tinta, sin hover. Iconos: descarga (`ArrowDownToLine`), almacenamiento (`Warehouse`), cargue (`ArrowUpFromLine`). La variación dice `vs. Prior Month`. Mini gráfica de los últimos 6 meses de monto facturado (verde si sube, rojo si baja). El payload incluye `receivingTrend` / `storageTrend` / `outboundTrend`. La gráfica mensual no lleva subtítulo de fuentes.

**API:** charts incluye `warehouseBilling` (cliente All); tablas lazy `warehouse_asn_pallets`, `warehouse_storage_locations` y `warehouse_outbound_orders` respetan `warehouseClient`.

**Tarifario general (Summary):** tabla `finance_general_tariff_item` (`scripts/105_finance_general_tariff.sql`, cliente en `scripts/106_finance_general_tariff_client.sql`). Upload en Settings (`POST /api/finance/general-tariff` con `client`) reemplaza solo las tarifas de ese cliente. Billing muestra el Summary por semanas de lunes a domingo dentro del mes (`GET /api/finance/general-tariff?year=&month=&client=`). Si el día 1 no es lunes, la primera semana arranca ese día y cierra el domingo; la última cierra el último día del mes. Receiving cuenta un contenedor por BL en la semana del Booked Date cuando existen las tablas de documentos de importación. Las cajas de ese documento van a Inventory Classification / Unit - Receiving de Inbound, una vez por documento. Si esas tablas no existen, las cantidades quedan vacías. Fullfilment de Landers toma las órdenes B2C despachadas de `mintsoft_orders_list`: la cantidad de órdenes va a `Order Fullfilment Primer Picking B2C - Unit` y las unidades despachadas menos esa cantidad van a `Order Fullfilment Extra Item B2C - Unit`, en la semana de `despatch_date` (Colombia). La tabla está en `GET /api/finance/outbound-orders`.

---

## Referencias

- [`dashboard-snapshots-api-backend.md`](../platform/dashboard-snapshots-api-backend.md) — Fase 5 snapshots PostgreSQL
- [`kpi-enterprise-phase1-ui-backend.md`](../platform/kpi-enterprise-phase1-ui-backend.md)
- [`kpi-enterprise-phase2-ui.md`](../platform/kpi-enterprise-phase2-ui.md)
- [enterprise-module-standards-ui-api.md](../platform/enterprise-module-standards-ui-api.md)
- `services/finance_register_parser.py` — parser compartido API + servicios
- `api/app/services/finance/upload_service.py` — orquestación de cargues Next.js
