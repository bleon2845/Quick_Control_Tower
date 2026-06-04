# Finances — lógica de archivos y resumen de ingresos

Página Streamlit: `screens/Finances.py`

## HISTORY BUDGET (sección superior)

- Título en pantalla: **HISTORY BUDGET** (carga de presupuesto y tabla histórica).
- Por cada mes visible: columna de **presupuesto** (`Jan 2026`, …) y columna **`Jan 2026 FACTURADO`**.
- **FACTURADO (histórico):** tabla **`quickbooks_analytics`** (ETL `refresh_quickbooks_analytics` tras guardar en **quickbooks**): reclasifica Name/Memo con reglas Business Line, mapea a BL y suma Amount por mes/año.
- Filtros del sidebar (Year / Month / Period) aplican a presupuesto y FACTURADO histórico.

### BUDGET COMPLIANCE (botón Analysis)

- **FACTURADO** en la matriz: archivo consolidado **Blue Jay + Quick Logistics** del periodo seleccionado (mismo criterio que Primus desde archivo cargado), **no** desde `quickbooks_analytics`.
- **Primus:** totales del archivo Primus en sesión.
- **QuickApp:** snapshot `bi_smart_services_report_all` del mes elegido.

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

### Business Line: `finance_business_line.py`

Tras pulsar **Analysis**, se consolidan ambos archivos y se asigna **Business Line** según centro de costos en **Name** y texto en **Memo/Description** (reglas 501010, 502010, 505010, 506010, 507010, fallback LTL/FTL en memo, etc.).

### Persistencia PostgreSQL (`quickbooks`)

- Módulo: `services/finance_db.py` — script `scripts/026_quickbooks_primus.sql`.
- Tras la consolidación y clasificación, al pulsar **Analysis** se insertan filas en la tabla **`quickbooks`** y se ejecuta **`refresh_quickbooks_analytics()`**.
- Clave única: columna **`Num`** (solo registros cuyo `Num` no existía previamente; `ON CONFLICT DO NOTHING`).
- Columnas: Date, Transaction Type, Num, Name, Memo/Description, Account, Split, Amount, Balance, Entity, Business Line.
- **`quickbooks_analytics`:** agregado `(bl, year, month, facturado)` para HISTORY BUDGET (`scripts/027_quickbooks_analytics.sql`).

---

## 2. File Primus

### Parser: `finance_primus_parser.py`

1. **Formato:** si el archivo viene en pocas líneas separadas por comas, se divide por comas; si no, lectura CSV/Excel normal.
2. **Filas:** se elimina la **primera fila**; la **segunda** son encabezados; desde la tercera, datos.
3. **BillTo Amount:** valores numéricos con separador decimal `.` se normalizan a `,` y se parsean a float.
4. **Filtro:** se excluyen filas con **Current Status** = `INVOICED` o `CANCELED BY CARRIER`.

### Totales hacia la matriz (INGRESO INTERSTATE LTL)

| Condición | Columna destino |
|-----------|-----------------|
| `Current Status` = `READY TO INVOICE` | **APROBADO NO FACTURADO** |
| `Current Status` ≠ `READY TO INVOICE` (y no excluido) | **EN EJECUCIÓN** |

Estos importes se **suman** al generar el resumen (no reemplazan otros orígenes en la misma celda).

### Persistencia PostgreSQL (`primus`)

- Al cargar el archivo Primus se guardan filas en la tabla **`primus`** (también se reintenta en **Analysis** por idempotencia).
- Clave única: columna **`BOL#`** del archivo (alias `BOL` aceptado en detección).
- Cada fila se almacena como `row_data` (JSONB) con todas las columnas del export.
- Solo se insertan `BOL#` que no existían en la tabla.

---

## 3. Resumen de ingresos (matriz)

### Fuente BI Smart

- Tabla local: `bi_smart_services_report_all` (ETL `services/etl/sync_services_report_all.py`, scheduler **05:00** diario).
- Mes seleccionado en pantalla: filtro por `source_created_at` en ese mes calendario.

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
| APROBADO NO FACTURADO | Sí | BI Smart + Primus (LTL) |
| FINALIZADO NO APROBADO | Sí | Solo BI Smart |
| EN EJECUCIÓN | Sí | BI Smart + Primus (LTL) |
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

**INGRESO INTERSTATE LTL** y **INGRESO BODEGA QUICK** no reciben filas desde BI Smart con estas reglas; LTL se completa con **File Primus**.

### ETL de servicios (referencia)

```bash
python -m services.etl.sync_services_report_all
```

Configuración: `BI_SMART_DATABASE_URL` (base `bi_smart`), destino `DATABASE_URL` (base del proyecto, p. ej. `usa_operation`).
