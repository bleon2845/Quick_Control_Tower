# Finances — Migración enterprise QCT

Migración de `screens/Finances.py` a Next.js + FastAPI en `/platform/finances`.

## Índice

1. [Alcance implementado](#alcance-implementado)
2. [API de dashboard](#api-de-dashboard-apifinance)
3. [API de cargue de archivos](#api-de-cargue-de-archivos)
4. [Carga Blue Jay Trucking y Quick Logistics](#carga-blue-jay-trucking-y-quick-logistics)
5. [Frontend](#frontend)
6. [Gaps vs Streamlit](#gaps-vs-streamlit-pendiente)
7. [Verificación](#verificación)
8. [Referencias](#referencias)

---

## Alcance implementado

| Fase | Entregable |
|------|------------|
| **A** | Filtros (mes análisis + BL), KPI cards YTD, Budget Compliance, gauges de ejecución |
| **B** | Charts mensuales (YTD total, heatmap BL), tablas lazy paginadas (quotes, customers) |
| **C** | SSE progresivo, TanStack Query SWR, ChartCard, export PNG, caché Redis/memoria |
| **D** | Settings: cargue secuencial de archivos, Analysis pipeline, updates Budget/Customer/New customer |

**Rutas en la aplicación:**

| Ruta | Componente | Descripción |
|------|------------|-------------|
| `/platform/finances` | `FinancesDashboard.tsx` | Dashboard principal (KPIs, charts, tablas) |
| `/platform/finances/settings` | `FinancesSettingsPage.tsx` | Cargue de archivos y ejecución de Analysis |

**Auth:** solo usuarios `company` (`require_company_user`).

---

## API de dashboard (`/api/finance`)

```
GET  /meta
GET  /summary?year=&month=&businessLine=
GET  /charts?year=&month=
GET  /tables/meta?year=&month=&businessLine=&bdm=&customer=
GET  /tables?table=quotes|customers&page=&pageSize=
GET  /stream          → SSE summary → charts → tables_meta → done
POST /cache/invalidate
```

---

## API de cargue de archivos

Router: `api/app/routers/finance.py`  
Servicio: `api/app/services/finance/upload_service.py`  
Sesión en memoria por usuario: `api/app/services/finance/session_store.py`

```
GET  /uploads/status
POST /uploads/{kind}              multipart/form-data, campo file
POST /uploads/budget/commit
POST /uploads/customer/commit
POST /uploads/newcustomer/commit
POST /uploads/analytics/refresh
GET  /templates/{kind}            budget | customer | newcustomer
GET  /analysis/status
POST /analysis/run
```

### Tipos de cargue (`UploadKind`)

| `kind` (URL) | UI (Settings) | Parser / servicio | Orden |
|--------------|---------------|-------------------|-------|
| `blue_jay` | Blue Jay Trucking | `parse_finance_register` | 1 — siempre habilitado |
| `quick_logistics` | Quick Logistics | `parse_finance_register` | 2 — requiere Blue Jay cargado |
| `primus` | Primus | `parse_primus_file` | 3 — requiere Quick Logistics cargado |
| `budget` | Budget file | `parse_budget_file` + commit | Independiente |
| `customer` | Customer file | `parse_customer_file` + commit | Independiente |
| `newcustomer` | New customer by BDM | `parse_newcustomer_by_bdm_file` + commit | Independiente |

### Reglas de sesión

- Cada usuario autenticado tiene una sesión en memoria (`FinanceUploadSession`).
- Al volver a cargar **Blue Jay**, se invalidan Quick Logistics, Primus y el último pipeline.
- Al volver a cargar **Quick Logistics**, se invalidan Primus y el último pipeline.
- `sessionFilesReady` = los tres archivos de sistema (Blue Jay, Quick Logistics, Primus) cargados y no vacíos.
- `analysisInputsReady` = `sessionFilesReady` **o** existen filas en PostgreSQL en tablas `quickbooks` y `primus`.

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
Streamlit y Next.js comparten esta lógica; no hay homologación distinta por UI.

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

Tras cargar los tres archivos de sistema, el usuario ejecuta **Analysis** (`POST /analysis/run`), que consolida registros, asigna Business Line y sincroniza PostgreSQL (`quickbooks`, analytics derivados, etc.). Ver `docs/finances.md` para persistencia y reglas de negocio post-Analysis.

### Tests

`tests/test_finance_register_parser.py` — valida homologación `Account Name` → `Account` y parseo de registro con encabezados alternativos.

---

## Frontend

| Ruta | Componente |
|------|------------|
| `/platform/finances` | `FinancesDashboard.tsx` |
| `/platform/finances/settings` | `FinancesSettingsPage.tsx` |
| Hook dashboard | `useFinanceProgressiveDashboard.ts` |
| Charts | `finance/charts/options.ts` (ECharts + heatmap) |

Reutiliza: `KpiRefreshIndicator`, `KpiSectionHeader`, `ChartCard`, `LazyEChart`, `DataTable`, `QueryProvider`.

---

## Gaps vs Streamlit (pendiente)

- Commercial performance YTD, New customers sections completas en dashboard Next.js
- Expanders MoM customers, pending review, inactive BL
- Paridad visual completa de todas las secciones colapsables de Streamlit

**Ya implementado (no es gap):** cargue secuencial Blue Jay → Quick Logistics → Primus, Analysis pipeline, updates Budget/Customer/New customer, homologación de encabezados QuickBooks en registro contable.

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

## Referencias

- [`finances.md`](../finances.md) — lógica de negocio, Primus, matriz Budget Compliance, persistencia PostgreSQL
- [`dashboard-snapshots.md`](dashboard-snapshots.md) — Fase 5 snapshots PostgreSQL
- [`kpi-enterprise-phase1.md`](kpi-enterprise-phase1.md)
- [`kpi-enterprise-phase2.md`](kpi-enterprise-phase2.md)
- [`.cursor/rules/migration-enterprise-qct.mdc`](../../.cursor/rules/migration-enterprise-qct.mdc)
- `services/finance_register_parser.py` — parser compartido Streamlit + API
- `api/app/services/finance/upload_service.py` — orquestación de cargues Next.js
