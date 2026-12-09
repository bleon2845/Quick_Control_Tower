# Transport

Panel operativo de **Transport** (nombre visible en UI; código/rutas internas aún usan el prefijo `brokerage`). La interfaz está en `web/src/features/transport/`. Las rutas `web/src/components/brokerage/` citadas abajo son el código anterior y ya no existen.

Alimentado por el ETL Primus: extract API → `primus_shipments` / open-closed → `primus_shipments_analytics` → dashboard SSE.

## Propósito

Control operativo de shipments Primus: facturación y margen, pendientes de booking, track & trace en tránsito, concentración de clientes y ranking comercial (LTL / FTL).

## Identidad UI vs rutas técnicas

| Capa | Valor actual |
|------|----------------|
| Nombre en sidebar / títulos | **Transport** |
| Orden en menú (company) | Customer KPI → Finances → Commercial KPIs → Warehouse → **Transport** |
| Ruta UI | `/platform/brokerage` → `/platform/brokerage/dashboard` |
| API | `/api/brokerage/*` |
| i18n keys | `sidebar.brokerage`, `brokerage.*` |
| Código frontend | `web/src/features/transport/` |
| Código backend | `api/app/routers` + `api/app/services/brokerage/`, `services/brokerage_analysis.py` |

> Renombrar paths a `/platform/transport` o `/api/transport` es opcional y no está hecho; solo cambió el naming visible.

## Rutas

| Capa | Ruta |
|------|------|
| UI layout | `/platform/brokerage` |
| UI dashboard | `/platform/brokerage/dashboard` |
| UI quote form | `/platform/brokerage/quotes` |
| UI quote list | Pestaña Quotes de `/platform/brokerage/dashboard`. `/platform/brokerage/quote-list` redirige ahí |
| API | `/api/brokerage/*` |

Autenticación: rol **company** (`require_company_user`). Usuarios `client` son redirigidos fuera del módulo.

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/api/brokerage/meta` | Comerciales, clientes, líneas, rango de fechas, `rowCount`, **`lastSync`**, `defaultFilters`, `generatedAt` |
| `GET` | `/api/brokerage/summary` | KPIs, embudo, alertas, insight |
| `GET` | `/api/brokerage/charts` | Series mensuales LTL/FTL, tendencia por comercial, clientes nuevos |
| `GET` | `/api/brokerage/tables` | Booking, tránsito (+ status filters), clientes, ranking |
| `GET` | `/api/brokerage/quotes` | Quotes vs booked (paginado, Primus cost quotes) |
| `GET` | `/api/brokerage/freight-quotes` | Registro de cotizaciones del formulario. Filtros: `year`, `month` (mes de emisión, America/New_York), `preparer_email`, `service_type`. `summary` cuenta el mes completo (total, línea, usuario y estado) aunque la tabla esté filtrada |
| `GET` | `/api/brokerage/freight-quote-notifications` | Mensaje y correos de aviso por línea |
| `PUT` | `/api/brokerage/freight-quote-notifications/{service_type}` | Guarda el mensaje y los correos de esa línea |
| `GET` | `/api/brokerage/freight-quotes/{quote_number}` | Cotización completa para editarla |
| `PUT` | `/api/brokerage/freight-quotes/{quote_number}` | Actualiza la cotización. Conserva número, fecha de emisión y vigencia. Guarda `edited_at` y `edited_by` |
| `GET` | `/api/brokerage/stream` | SSE: `summary` → `charts` → `tables` → `done` |
| `POST` | `/api/brokerage/cache/invalidate` | Invalida caché en memoria del dataset |

En Drayage, `drayage_port_side` (`pickup` o `delivery`) marca el extremo que es puerto. El otro extremo usa ZIP, país, ciudad y estado del catálogo, y la dirección la escribe el usuario.

El listado de cotizaciones del formulario vive en la pestaña Quotes del dashboard: tarjetas del mes seleccionado (total, línea de negocio, usuario y estado) y descarga en CSV de la tabla visible. En **By Business Line** se puede alternar participación por **Quotes** o por **Sale**. **Open** = todas las quotes cuyo status no es Won, Lost ni Cancelled (incluye Working On The Price). Debajo sigue el panel Primus/QuickApp. Al crear una cotización, el API envía un correo a `preparer_email` (Your email) y a los correos adicionales de Transport → Settings para esa línea. Drayage conserva la carta de tarifa (ruta con ZIP del extremo que no es puerto, equipo, Sale Value y cargos adicionales fijos). FTL, LTL y Local usan el mismo HTML corporativo (negro `#0A0A0A` y amarillo `#FDD402`): asunto con tarifa y ciudades, tarifa all-in, vigencia, ruta, carga y botones de respuesta. Transport → Settings solo guarda los correos que reciben copia de cada línea. Si el correo no sale, la cotización queda guardada. Una edición no reenvía ese aviso. En Drayage, Commodity incluye General Cargo junto con las demás opciones, y el peso es opcional. En Local, Commodity queda en General Cargo, Bonded y Hazmat. En Drayage, si el precio todavía no está, Sale value no es obligatorio y el estado queda en Working On The Price hasta que se registre.

### Query filters

| Param | Valores | Notas |
|-------|---------|--------|
| `mode` | `ALL` \| `LTL` \| `FTL` \| `DEDICATED` \| `TRANSFER` \| `DRAYAGE` | Línea de servicio (Quotes + dashboard Primus) |
| `comercial` | `ALL` o nombre | `user_name` en analytics |
| `client` | `ALL` o third party | `third_party_name` |
| `transitStatus` | `ALL` o status interno | Filtra tab / tabla de tránsito |

## Datos

| Tabla / artefacto | Rol |
|-------------------|-----|
| `raw.primus_api_extract` (vista `public.primus_api_extract`) | Historial append-only de validación API |
| `staging.primus_shipment` (vista `public.primus_shipments`) | Shipments upsert (Brokerage/Transport) |
| `staging.primus_quote` / `staging.quickapp_quote` | Quotes Primus / QuickApp |
| `analytics.shipment` (vista `public.primus_shipments_analytics`) | **Fuente del dashboard** |
| `analytics.shipment_open` / `analytics.shipment_closed` | Activos vs terminales (`INVOICED` / `CANCELED*`) |
| `transport.sync_meta` | Watermark sync del embudo Brokerage |

Capas: [`docs/architecture/transport-layers.md`](../architecture/transport-layers.md) (script **143**).

Campos clave en analytics: `etapa`, `linea`, `third_party_name`, `bill_to_amount`, `cost_amount`, `cost_source`, `lane`, `track_last_status_internal`, `db_updated_at`.

- Embudo (`etapa`) mapeado desde `track_last_status_internal`.
- `lastSync` en meta = `MAX(db_updated_at)` del frame preparado (`services/brokerage_analysis.build_meta_from_frame`).

## Frontend (estado actual)

Alineado al estándar visual de **Finances** (no al patrón AG Grid de Warehouse / Operational Overview).

| Pieza | Implementación |
|-------|----------------|
| Frame | `BrokerageModuleFrame` — `ModulePageHeader` Ledger |
| Filtros | `BrokerageFiltersPanel` — barra Ledger (regla superior tinta), rango y **Last Sync** |
| KPIs | `FinanceMetricCard` (`LedgerCard`) + `FinanceMetricCardRow` ([cards-ui.md](../platform/cards-ui.md)) |
| Tablas | AG Grid via `TransportStaticTable` → `FinanceTablePanel` + `FinanceGrid` ([tables-ui.md](../platform/tables-ui.md)) |
| Charts | `ChartCard` + `LazyEChart` + tema `qct-ledger`. LTL tinta, FTL oro (`LEDGER_COLORS`) |
| Datos | Hook SSE `useBrokerageProgressiveDashboard` |

### Layout Resumen — Operational alerts

1. **Operational alerts** (`SectionTitle`): grid **2×2** — Pending booking · Oldest (days) · In transit · Canceled  
2. **Client concentration** (sección aparte, 1×2): Active clients · Top 5 revenue %  


### Tabs

1. **Summary** — panel por línea de servicio (LTL, FTL, Dedicated, Transfer, Drayage): Overall Performance, Services By Stage, Service Lines, Revenue & GP By Month, Top Performers, Month Over Month; al final el reporte Services (Primus + QuickApp). Ver [Summary por línea de servicio](#summary-por-línea-de-servicio).  
2. **Quotes** — cotizaciones registradas en el formulario de Quick Control Tower  
3. **Pending Booking** — KPIs de riesgo + tabla de shipments  
4. **In Transit** — tabla filtrable por `transitStatus` (filtro en panel superior)  
5. **Client Concentration** — ranking o detalle por cliente (select Client en filtros)  
6. **Sales Ranking** — tabla reps, tendencia, clientes nuevos  

Estilo de pestañas (tema Ledger): texto activo/hover en `ledger-ink` (casi negro corporativo) con underline `quick-yellow`; se evita blanco sobre fondo claro.

### Archivos clave UI

```
web/src/app/platform/brokerage/
web/src/components/brokerage/BrokerageDashboard.tsx
web/src/components/brokerage/BrokerageFiltersPanel.tsx
web/src/components/brokerage/BrokerageModuleFrame.tsx
web/src/components/brokerage/TransportQuotesTab.tsx
web/src/components/brokerage/TransportStaticTable.tsx
web/src/components/brokerage/charts/options.ts
web/src/hooks/useBrokerageProgressiveDashboard.ts
web/src/types/brokerage.ts
services/brokerage_quotes_panel.py
web/src/i18n/translations.ts   # sidebar.brokerage = "Transport"
```

Estándares UI: [page-ui.md](../platform/page-ui.md) · [cards-ui.md](../platform/cards-ui.md) · [graphs-ui.md](../platform/graphs-ui.md) · [tables-ui.md](../platform/tables-ui.md) (AG Grid Finances; el doc histórico `finance-tables.md` apunta a este archivo).

## Backend / análisis

| Pieza | Ubicación |
|-------|-----------|
| Agregaciones | `services/brokerage_analysis.py` |
| Load + TTL cache | `api/app/services/brokerage/data_service.py` (`DATASET_KEY = "brokerage"`) |
| Dashboard service | `api/app/services/brokerage/dashboard_service.py` |

El caché guarda el marco de Primus, no el JSON del panel. `TRANSPORT_PAYLOAD_VERSION` es `share-gp-1` (`qct/modules/transport/api.py`). El panel de cotizaciones sigue en `trend-funnel-1` (`qct/modules/quotes/api.py`): ese JSON no ganó estos campos. Una caché de respuesta futura del resumen debe incluir `share-gp-1`. La clave del marco no cambia.

Los importes de BI Smart y de QuickApp están en USD. Las sumas actuales son correctas. Si una fuente llega después en otra moneda, hay que conservar la moneda antes de sumar.

## ETL

Calendario completo: [ETLScheduler.md](ETLScheduler.md).

Jobs diarios activos:

| Job | Cron UTC | Colombia | Pipeline | Qué alimenta |
|-----|----------|----------|----------|----------------|
| `sync_primus_finance_daily` | `06:15` | **01:15** | `primus_finance_daily` | Shipments / dashboard Transport + Finances Primus |
| `sync_quickapp_quotes` | `06:20` | **01:20** | `quickapp_quotes` | Quotes Dedicated / Transfer / Drayage |
| `sync_primus_quotes` | `06:22` | **01:22** | `primus_quotes` | Quotes LTL / FTL |

Flujo diario:

1. `bookDateFrom` = `MIN(book_date)` de `primus_shipments_open` (fallback `PRIMUS_OPEN_SYNC_FALLBACK_DAYS`, default 90).
2. Append `primus_api_extract`.
3. Upsert `primus_shipments` + `primus_shipments_analytics` (**Transport**).
4. Partición open / closed.
5. Proyección a Finances (`primus` + `primus_analytics`) desde open (mes actual).

```bash
# Validación / historial append-only
python -m services.etl.sync_primus_api_extract
python -m services.etl.sync_primus_api_extract --start 2026-01-01 --end 2026-08-18 --also-shipments

# Diario (scheduler): open → extract → analytics Transport → Finances
python -m services.etl.sync_primus_finance_daily
# Prod recomendado:
# docker compose run --rm --no-deps scheduler python -m services.etl.sync_primus_finance_daily

# Ventana rolling corta (legacy)
python -m services.etl.sync_primus_quotes
python -m services.etl.sync_primus_shipments

# Backfill histórico YTD (chunks mensuales)
python -m services.etl.sync_primus_ytd_backfill
python -m services.etl.sync_primus_ytd_backfill --year 2026
```

Variables: `PRIMUS_USER`, `PRIMUS_PASSWORD`, opcional `PRIMUS_BASE_URL`, `PRIMUS_SYNC_LOOKBACK_DAYS`, `PRIMUS_BACKFILL_YEAR`, `PRIMUS_OPEN_SYNC_FALLBACK_DAYS`.

**Open / closed:** los cerrados no se vuelven a perseguir en el sync diario; el ancla de fechas usa el open más antiguo para no perder BOLs abiertos de meses anteriores.

## Relación con Finances

El mismo job diario alimenta Transport (analytics shipments) y Finances (proyección Primus desde `primus_shipments_open`). Ver [Finances.md](Finances.md).

## Clasificación Primus / QuickApp

La pestaña Quotes ya no muestra las tarjetas ni el reporte Primus + QuickApp. Summary y Services siguen clasificando esas filas con `services/brokerage_quotes_panel.py`.

### Fuentes de datos

| Origen UI (`dataOrigin`) | API / ETL | Tabla destino | Líneas en tarjetas |
|--------------------------|-----------|---------------|--------------------|
| **Primus** | Primus `GET /api/v1/database/costquote` → `sync_primus_quotes` | `primus_quotes` | **LTL**, **FTL** |
| **QuickApp** | BI Smart quotations → `sync_quickapp_quotes` | `quickapp_quotes` | **Dedicated**, **Transfer**, **Drayage** |

> Las líneas Dedicated / Transfer / Drayage coinciden con la taxonomía comercial (Bigin / Finances). En Quotes se alimentan desde **QuickApp** (BI Smart), no desde el API de deals Bigin.

### Clasificación Line (Primus)

En el payload de cost quote, `vendorInformation.name`:

| Condición | `Line` |
|-----------|--------|
| `vendor_name` (trim, case-insensitive) = `FTL` | **FTL** |
| Cualquier otro vendor (Estes, XPO, ABF, …) | **LTL** |

Código: `classify_primus_quote_line()`. También se aplica en `build_quotes_vs_booked` (Quotes vs booked).

### Clasificación Line (QuickApp)

Misma lógica de tipos que Finances services summary (`resolve_quickapp_quote_service_line`):

| `service_line` | `service_type` (normalizado) | `Line` tarjeta |
|----------------|------------------------------|----------------|
| FLORIDA LOCAL INLAND FREIGHT | AIRPORT TRANSFER, FTL, LTL | **TRANSFER** |
| FLORIDA LOCAL INLAND FREIGHT | DEDICATED, DISTRIBUTION | **DEDICATED** |
| INTERSTATE INLAND FREIGHT | DRAYAGE | **DRAYAGE** |

### Tarjetas resumen

Por cada línea (LTL, FTL, Dedicated, Transfer, Drayage):

| Métrica | Definición |
|---------|------------|
| Valor principal | Suma USD del mes filtrado (`primus_quotes.total` / `quotation_total_invoice_value`) |
| Cantidad | Número de cotizaciones del mes |
| Sparkline | Valor de los **últimos 3 meses** (mes−2, mes−1, mes actual) |
| Avg. Prior Month % | `(valor_mes − valor_mes_anterior) / valor_mes_anterior`; color verde si ≥ 0, rojo si &lt; 0 |

### Tabla unificada — mapa de campos

Campos obligatorios homologados entre Primus y QuickApp:

| Campo tabla | Primus (`primus_quotes` + booking) | QuickApp (`quickapp_quotes.row_payload`) |
|-------------|-------------------------------------|------------------------------------------|
| **Origin** (fuente) | Literal `Primus` | Literal `QuickApp` |
| **Line** | `vendor_name` → FTL/LTL (ver arriba) | `service_line` + `service_type` → Dedicated/Transfer/Drayage |
| **Quote** | `quote_number` (fallback `cost_quote_id`) | `id_quote` |
| **Status** | `Won` si existe shipment con el mismo `cost_quote_id`; si no `Quoted` | `quotation_status` del API (quoted / pending_rate / won / …), capitalizado |
| **Service Numb** | `bol_number` de `primus_shipments` (join por `cost_quote_id`). Status **Won** se deriva de la existencia del shipment, no del BOL; el BOL es el número de servicio cuando existe. | `ID Servicio` de `bi_smart_services_report_all` vía `reference_order_no` = `Número de orden`; fallback `reference_order_no` |
| **Value** | `total` | `quotation_total_invoice_value` |
| **Date** | `quote_date` | `quote_date` |
| **Origin City / State / ZIP** | ZIP de `origin_zipcode`; city/state vía booking (`primus_shipments`) o catálogo ZIP (`public_quote_locations` + zips de shipments) | `CITY:` + `, ST ZIP` en `stops_text` (ADDRESS) |
| **Dest. City / State / ZIP** | Igual con `destination_zipcode` / consignee | Último stop de `stops_text` |

> Primus costquote **solo** envía zipcodes. No hay tabla maestros US completa en el repo; el enriquecimiento usa zips ya vistos en `primus_shipments` y `public_quote_locations` (~cobertura parcial en origin, alta en destination).
| **Pieces** | `total_pieces` | Primer entero de `packages` |
| **Weight** | `total_weight` | Valor `Kg` parseado de `packages` |
| **Responsible** | `primus_shipments_analytics.user_name` (join por `cost_quote_id`) | `bdm_name` (fallback `who_created_the_quote`) |
| **Client** | `primus_shipments_analytics.third_party_name` (join por `cost_quote_id`) | `client_company_name` (fallback `client_name`) |

### Cómo se unen Quotes ↔ Shipments / Servicios

| Origen | Join | Status | Service Numb. |
|--------|------|--------|---------------|
| **Primus** | `primus_quotes.cost_quote_id` = `primus_shipments.cost_quote_id` | Won si hay shipment; Quoted si no; **Duplicated** si es duplicado no keeper | `bol_number` |
| **QuickApp** | `reference_order_no` = `bi_smart_services_report_all.«Número de orden»` | `quotation_status` nativo | `ID Servicio` (fallback order no.) |

### Duplicados Primus (tabla + tarjetas LTL/FTL)

Fingerprint: misma `quote_date`, origin ZIP5, destination ZIP5, pieces, weight (2 dec) y valor redondeado al dólar más cercano (p. ej. $22.29 y $22.35). Ejemplo: quotes **78619** / **78634**.

- Keeper: prioriza fila con `Service Numb`; si ninguna, menor `quote_id`.
- No keepers → Status **Duplicated** (siguen visibles en la tabla).
- Tarjetas **LTL / FTL** (y TOTAL): solo cuentan keepers; QuickApp no aplica esta regla.

Notas:

- Primus cost quote **no** trae cliente ni sales rep en el payload; se enriquecen con el booking/analytics cuando existe `cost_quote_id` en shipments.
- Primus costquote **no** expone `quotation_status` / `won` / `pending_rate`; el status Won se deriva del shipment.
- QuickApp origin/destino son ciudades derivadas de `stops_text` (no zipcodes).
- Filtro de período: `year` / `month` del panel de filtros Transport (`quote_date` en ambas fuentes).

### Filtros BDM / Assigned BDM (Summary)

El cliente Primus (`primus_shipments_analytics.third_party_name`) se cruza con `customer_quickbooks` (mismo canonicalize que Finances) para enriquecer cada shipment con **BDM** y **Assigned BDM**. Esos valores alimentan filtros del panel Transport (aplican a Summary / charts / tablas Primus).

Quotes públicas marcadas **Won** deben guardar `service_number` (BOL Primus o ID de servicio QuickApp) para validar después contra el ETL de servicios.

### Reporte Services (Primus + QuickApp) — Summary

Implementación: `services/brokerage_services_panel.py`, UI `TransportServicesReport` al final de Summary, API `GET /api/brokerage/services-panel`.

| Origen | ETL | Tabla destino | Identificador de servicio | Cliente → BDM |
|--------|-----|---------------|---------------------------|---------------|
| **Primus** | `sync_primus_finance_daily` (vía analytics) | `primus_shipments_analytics` | `bol_number` | `third_party_name` → `customer_quickbooks` |
| **QuickApp** | `sync_services_report_all` | `bi_smart_services_report_all` | `ID Servicio` | `Empresa` → `customer_quickbooks` |

Alerta (estilo Finances): clientes que **no cruzaron** el catálogo; BDM / Assigned BDM vacíos o unmatched en rojo.

## Summary por línea de servicio

Implementación: `services/brokerage_summary_panel.py`, API `GET /api/brokerage/summary-panel` (mismos filtros del panel: Year, Month, Line, Sales Rep, BDM, Assigned BDM, Client), UI `web/src/components/brokerage/TransportSummaryPanel.tsx`. Diseño aprobado: `design-proposals/transport-summary/transport-summary-final.png`.

| Regla | Detalle |
|-------|---------|
| Periodo | Enero del año elegido hasta el mes elegido. Overall: número principal = mes elegido; debajo Monthly Avg; crecimiento vs Prior Month (sin tarjeta Avg Monthly). |
| Fuentes | Primus (`primus_shipments_analytics`, LTL / FTL por `track_book_date`) + QuickApp (`bi_smart_services_report_all`, Dedicated / Transfer / Drayage por `fecha_solicitud`). Sin tablas nuevas: reutiliza analytics Primus + `bi_smart_services_report_all`. |
| Revenue | Primus `bill_to_amount`; QuickApp `Precio Total`. Los cancelados no suman revenue ni servicios. |
| GP | Primus: `profit_usd_actual`, si no `bill_to_amount − cost_amount` cuando hay costo. QuickApp: `Precio Total − Ganancias` calculado en el ETL y guardado en `bi_smart_services_report_all.gp_usd` / `gp_pct`. |
| Avg Amount / Service | Invoiced ÷ servicios (ticket promedio). |
| Etapas QuickApp | Asignado / En Espera → pending; En Transito → transit; Finalizado + invoicing_status ≠ Invoiced → delivered (pending approval); Finalizado + Invoiced → invoiced; Cancelado / Finalizado Cancelado → canceled. |
| Services By Stage | Abiertos (pending, transit, delivered) = todo lo abierto del año; Invoiced / Canceled = mes elegido. Aviso de pendientes con más de 3 **workdays** (lun–vie) desde la fecha del servicio hasta hoy. |
| Día a día | Mes elegido acumulado por día vs mes anterior; si es el mes en curso se corta en el día de hoy. |
| Top Lanes | Solo LTL + FTL: QuickApp no trae origen / destino (`Origen` es el tipo de servicio, p. ej. "Express"). |
| BDM / Assigned BDM | Catálogo `customer_quickbooks` (cliente Primus `third_party_name` / QuickApp `Empresa`). Sin match = "Unassigned". |
| Sales Rep (QuickApp) | `Business Developer Manager` del payload (fallback `BDM`). |

## Historial de naming

| Antes | Ahora |
|-------|--------|
| Brokerage (nombre UI) | **Transport** |
| `docs/modules/brokerage.md` | **`docs/modules/Transport.md`** |
