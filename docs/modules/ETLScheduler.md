# ETL Scheduler

Catálogo de **todos** los jobs registrados en APScheduler: activos, encadenados e inactivos. Fuente de verdad del cron: [`services/etl/scheduler/scheduler.py`](../../services/etl/scheduler/scheduler.py).

**Proceso:** contenedor Docker `scheduler` (`python -m services.etl.scheduler.scheduler`).  
**Página de estado:** `web/src/features/etl-status/` en `/platform/settings/etl-status`.  
**Registro de ejecuciones:** tabla `etl_sync_run` (`pipeline`, `status`, `triggered_by`, `finished_at`).  
**Logs:** `logs/scheduler.log` dentro del contenedor (volumen `./scheduler-logs` en producción).

---

## 1. Diferencia de horario (obligatorio leer)

APScheduler usa la **hora local del servidor**, no la del navegador ni la de Colombia.

| Reloj | Zona | Cómo comprobarlo |
|-------|------|------------------|
| **Servidor (producción `od-quick-usa`)** | **UTC** (`+00:00`) | `date` o `docker compose exec scheduler date` |
| **Local (negocio / Colombia)** | **UTC−5** (`America/Bogota`) | Reloj de oficina; no DST |

**Regla:** hora Colombia = hora servidor UTC **menos 5 horas**.  
**Inverso:** si el negocio quiere las 06:00 Colombia, el cron debe ser `hour=11` (11:00 UTC).

Ejemplos:

| Cron en código (servidor UTC) | Hora en Colombia (UTC−5) |
|-------------------------------|--------------------------|
| 01:00 | 20:00 **del día anterior** |
| 02:00 | 21:00 **del día anterior** |
| 03:00 | 22:00 **del día anterior** |
| 10:00 | 05:00 |
| 11:00 | 06:00 |
| 12:30 | 07:30 |
| 17:30 | 12:30 |
| 22:30 | 17:30 |
| 23:00 | 18:00 |
| 23:30 | 18:30 |

`finished_at` en `etl_sync_run` queda en **UTC** (`+00:00`). Restar 5 horas para interpretarlo en Colombia.

Si el servidor deja de estar en UTC (p. ej. `America/Bogota`), **todos** los crons se desplazarían sin tocar código. Recalcular esta tabla.

---

## 2. Resumen diario

Horarios **servidor = UTC**. Columna Colombia = UTC−5.

| Estado | Job | Servidor (UTC) | Colombia (UTC−5) | Encadenado |
|--------|-----|----------------|------------------|------------|
| **Activo** | `sync_services_report_all` | Diario **01:00** | **20:00 del día anterior** | Independiente (ya no lanza QuickApp) |
| **Activo** | `sync_quickapp_quotes` | Diario **06:20** | **01:20** | Tras Primus; independiente de BI Smart |
| **Activo** | `sync_primus_quotes` | Diario **06:22** | **01:22** | Transport Quotes LTL/FTL (`staging.primus_quote`) |
| **Activo** | `sync_warehouse_storage` | Diario **06:25** | **01:25** | Tras QBO / Primus / QuickApp; snapshot Storage `etl_date` |
| **Activo** | `sync_quickbooks_qbo` | Diario **06:00** | **01:00** | P&L Detail → `quickbooks` |
| **Activo** | `sync_primus_finance_daily` | Diario **06:15** | **01:15** | Tras QBO; hueco antes de QuickApp 06:20 |
| **Activo** | `sync_mintsoft_clients` | **Lunes 03:00** | **Domingo 22:00** | Independiente del lote Finances 06:00 UTC |
| **Activo** | `sync_mintsoft_orders` | Cada hora **:00** de **11:00 a 23:00** | **06:00–18:00** | → `orders_new` subprocess si OK |
| **Activo** | `sync_mintsoft_orders_new` | Tras orders + cron **:15** UTC de respaldo | Tras orders; reintento **06:15–18:15** | Solo si orders OK y no hay success posterior |
| **Activo** | `sync_outbound_dashboard_snapshots` | Cron **:05** UTC **11:05–23:05** (subprocess) | Tras el primer orders **06:00** (si ese falló, el :05 siguiente) | All + BENECASA / LANDERS / SALONIN. No se encadena a orders (OOM/SIGKILL -9 en 1G). Omite si ya hay success, si orders sigue `running`, si pisa ASN **:30** o el :00 siguiente. Timeout **12 min**. |
| **Opcional** | `send_warehouse_hourly_email` | Cron **:20 y :45** UTC **11–23**, **lun–vie** (subprocess) | Tras orders_new; el :45 recoge un sync tardío | Un correo por corte nuevo. No sale sábado ni domingo. Solo con `QCT_WAREHOUSE_EMAIL_ENABLED=true`. Timeout **5 min**. Ver `docs/modules/Warehouse.md`. |
| **Activo** | `sync_mintsoft_asn` | **12:30, 17:30, 22:30** | **07:30, 12:30, 17:30** | Caen a :30 dentro de la franja orders |
| **Activo** | `sync_bigin_deals` | **06:30, 10:00, 18:30, 23:30** | **01:30, 05:00, 13:30, 18:30** | Fuera de orders en punto (11:00–23:00 UTC) |
| **Activo** | `sync_bigin_activities` | +5 min vs deals | **01:35, 05:05, 13:35, 18:35** | No solapa el :00 de orders |
| **Activo** | `sync_finance_dashboard_snapshots` | Diario **10:20** | **05:20** | Mes default + último Analysis + Not Yet Invoiced. Sin from_scratch ni 18 meses. Corre aunque algún ETL haya fallado. |
| **Opcional** | `automation import_documents` (Outlook → ASN → BL) | Cada 30 min a **:10 y :40** | Cada 30 min | Solo con `QCT_IMPORT_DOCUMENTS_ENABLED=true`. Proceso hijo, timeout 20 min. Registro en `automation_run` / `automation_import_mail`, no en el log ETL. Ver `docs/modules/Automations.md`. |
| **Inactivo** | `sync_easypost_weekly_rates` | *(comentado; era domingo 00:00 UTC)* | — | Pausado |

Conversión usada: **Colombia UTC−5 → servidor UTC = hora local + 5 h**. Si el resultado cruza medianoche UTC, el cron usa el **día UTC siguiente** (ej. domingo 22:00 Colombia = **lunes** 03:00 UTC).

### Línea de tiempo (un día laborable, UTC)

```text
UTC 01:00  BI Smart services                             ← 20:00 Colombia día anterior
     03:00  clients (solo lunes 03:00 UTC = domingo 22:00 Colombia)
     06:00  QuickBooks QBO P&L → quickbooks              ← 01:00 Colombia
     06:15  Primus finance daily                         ← 01:15 Colombia
     06:20  QuickApp quotes                              ← 01:20 Colombia
     06:22  Primus quotes (Transport LTL/FTL)            ← 01:22 Colombia
     06:25  warehouse storage snapshot                   ← 01:25 Colombia
     06:30  Bigin deals (+ activities 06:35)             ← 01:30 Colombia
     10:00  Bigin deals (+ activities 10:05)             ← 05:00 Colombia (antes del primer orders)
     10:20  finance dashboard snapshots (JSON vistas)    ← 05:20 Colombia
     11:00  orders → orders_new                          ← 06:00 Colombia (inicio franja)
     11:05  outbound snapshots (solo el primer OK del día; horas siguientes omiten)
     11:20 / :45  warehouse hourly email (si hay corte nuevo y QCT_WAREHOUSE_EMAIL_ENABLED)
     12:00  orders → orders_new
     12:30  ASN                                          ← 07:30 Colombia
     13:00–16:00  orders cada :00
     17:00  orders → orders_new
     17:30  ASN                                          ← 12:30 Colombia
     18:00–21:00  orders cada :00
     18:30  Bigin deals (+ activities 18:35)             ← 13:30 Colombia
     22:00  orders → orders_new
     22:30  ASN                                          ← 17:30 Colombia
     23:00  orders → orders_new                          ← 18:00 Colombia (fin franja)
     23:30  Bigin deals (+ activities 23:35)             ← 18:30 Colombia (después del último orders)
```

Misma línea en **Colombia (UTC−5)**:

```text
COL 20:00  BI Smart services
     22:00  clients (solo domingo 22:00)
     01:00  QuickBooks QBO P&L
     01:15  Primus
     01:20  QuickApp quotes
     01:22  Primus quotes (Transport LTL/FTL)
     01:25  warehouse storage snapshot
     01:30  Bigin deals → activities +5 min
     05:00  Bigin deals → activities +5 min
     06:00  primer orders → orders_new
     06:05  vistas Outbound (All, BENECASA, LANDERS, SALONIN)
     07:00  orders → orders_new
     07:30  ASN
     …orders cada hora en punto hasta 18:00…
     12:30  ASN
     13:30  Bigin deals → activities +5 min
     17:30  ASN
     18:00  último orders del día
     18:30  Bigin deals → activities +5 min
```

Primus, QBO, QuickApp y Primus quotes arrancan juntos a primera hora Colombia (**06:00 / 06:15 / 06:20 / 06:22 UTC**). El snapshot Storage de warehouse sigue a las **06:25 UTC**. Bigin Finances a las **06:30 UTC**. No comparten minuto de arranque.

---

## 3. Jobs activos

### 3.1 `sync_mintsoft_clients`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_mintsoft_clients.py` |
| **Cron** | `day_of_week=mon, hour=3, minute=0` |
| **Servidor (UTC)** | **Lunes 03:00** |
| **Colombia (UTC−5)** | **Domingo 22:00** |
| **Pipeline `etl_sync_run`** | `mintsoft_clients` |
| **UI que alimenta** | Filtros cliente Inbound / Outbound / Operational Overview |

**Qué actualiza:** catálogo Mintsoft `GET /api/Client` → tabla `mintsoft_client` (`active` Y/N). Los demás ETL Mintsoft solo procesan clientes `active='Y'`.

Domingo 22:00 Colombia ya es **lunes** en UTC (`+5 h` cruza medianoche). Por eso el cron no es `day_of_week=sun`.

**Manual:** `python -m services.etl.sync_mintsoft_clients`

---

### 3.2 `sync_mintsoft_orders`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_mintsoft_orders.py` |
| **Cron** | `hour=11-23, minute=0` |
| **Servidor (UTC)** | Cada hora en punto, **11:00–23:00** (13 corridas/día) |
| **Colombia (UTC−5)** | Cada hora en punto, **06:00–18:00** |
| **Pipeline `etl_sync_run`** | `mintsoft_orders` (+ analytics en el mismo flujo) |
| **UI que alimenta** | [Outbound](Outbound.md) (`/platform/customer-kpi/outbound`) |

**Qué actualiza:**

- `mintsoft_orders_list` (+ namevalues) desde `GET /api/Order/List` (ventana despacho ayer→hoy UTC por defecto).
- Insert de filas nuevas en `mintsoft_orders_analytics` (DESPATCHED recientes).
- Capas mensuales outbound (e inbound asociadas).
- **No** calienta pandas en el scheduler (las vistas Outbound van en `outbound_dashboard_snapshots` una vez al día).

**Duración observada (prod, 19 ago 2026):** ~3.4 min (warm cache ~71 % del tiempo; el warm cache horario se eliminó).

**Manual:** `python -m services.etl.sync_mintsoft_orders`

---

### 3.3 `sync_mintsoft_orders_new` (encadenado)

| | |
|--|--|
| **Estado** | Activo (subprocess tras orders OK; cron :15 de respaldo) |
| **Módulo Python** | `services/etl/sync_mintsoft_orders_new.py` |
| **Servidor / Colombia** | Tras cada `sync_mintsoft_orders` OK; reintento :15 UTC si no cerró |
| **Pipeline `etl_sync_run`** | `mintsoft_orders_new` |
| **UI que alimenta** | [Operational Overview](Warehouse.md) |

**Qué actualiza:** `mintsoft_orders_new` (cada `mintsoft_client` con `active = 'Y'`; ventana ~15 días). Si orders falla, **este job no corre**.

Encadenado en **subprocess** (el scheduler sobrevive un OOM del hijo). `run_sync` escribe `etl_sync_run` al **inicio** (`running`) y al **cierre** (`success`/`error`). Si el proceso muere, el padre cierra la fila `running` como `error`. Cron de respaldo **:15** UTC (11–23): reintenta solo si `mintsoft_orders` cerró OK y no hay `orders_new` success posterior (omite si el hijo sigue `running` < 12 min).

**Manual:** `python -m services.etl.sync_mintsoft_orders_new`

---

### 3.3b `sync_outbound_dashboard_snapshots`

| | |
|--|--|
| **Estado** | Activo (subprocess a **:05** UTC tras el **primer** `mintsoft_orders` OK del día Colombia) |
| **Módulo Python** | `services/etl/sync_outbound_dashboard_snapshots.py` |
| **Cron** | `hour=11-23, minute=5`. No se encadena a orders: el pandas in-process + el hijo superaban **1G** y Docker mandaba SIGKILL **-9**. |
| **Servidor / Colombia** | **11:05 UTC / 06:05 Colombia** (si el primer orders falló, el :05 posterior al primer OK) |
| **Pipeline `etl_sync_run`** | `outbound_dashboard_snapshots` |
| **UI que alimenta** | [Outbound](Outbound.md) (`/platform/customer-kpi/outbound`) |

**Qué hace:** escribe JSON `summary` / `charts` / `tables_meta` en `dashboard_snapshot` para el año+mes Colombia actual y clientes **All, BENECASA, LANDERS, SALONIN** (`QCT_OUTBOUND_SNAPSHOT_CLIENTS`). Warehouse / Overview **no** usa este job (sigue el horario de `orders_new`).

**No interferir con otros jobs:** timeout **12 min**; no arranca si orders / orders_new siguen `running`, si el tramo pisaría un ASN **:30** o el orders **:00** siguiente; las horas posteriores del día lo omiten (`already_success_today`). Si el primer orders falló, el :05 siguiente al primer OK lo intenta.

**Manual:** `python -m services.etl.sync_outbound_dashboard_snapshots`

---

### 3.4 `sync_primus_finance_daily`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_primus_finance_daily.py` |
| **Cron** | `hour=6, minute=15` (diario) |
| **Servidor (UTC)** | **06:15** |
| **Colombia (UTC−5)** | **01:15** |
| **Pipeline `etl_sync_run`** | `primus_finance_daily` (también escribe `primus_shipments` / `primus_shipments_analytics`) |
| **UI que alimenta** | [Transport](Transport.md) · [Finances](Finances.md) |

**Qué actualiza:**

1. `bookDateFrom` = `MIN(book_date)` de `analytics.shipment_open` (si vacío: `PRIMUS_OPEN_SYNC_FALLBACK_DAYS`, default 90).
2. Append `raw.primus_api_extract` (BOLs no finalizados).
3. Upsert `staging.primus_shipment` + `analytics.shipment` (Transport).
4. Partición open/closed: `analytics.shipment_open` vs `analytics.shipment_closed` (`INVOICED` / `CANCELED` / `CANCELED BY CARRIER`).
5. Proyecta el **mes actual** a Finances `primus` + `primus_analytics`.

**Nota:** arranca a las **06:15 UTC** (01:15 Colombia), 15 min después de QBO P&L y 5 min antes de QuickApp. No coincide con orders (11:00 UTC).

**Variables:** `PRIMUS_USER`, `PRIMUS_PASSWORD`, opcional `PRIMUS_BASE_URL`, `PRIMUS_OPEN_SYNC_FALLBACK_DAYS`.

**Manual:** `python -m services.etl.sync_primus_finance_daily`  
En prod, preferir `docker compose run --rm --no-deps scheduler python -m services.etl.sync_primus_finance_daily` para no morir si el contenedor `scheduler` se reinicia.

---

### 3.5 `sync_mintsoft_asn`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_mintsoft_asn.py` |
| **Cron** | `hour=12,17,22` `minute=30` |
| **Servidor (UTC)** | **12:30, 17:30, 22:30** |
| **Colombia (UTC−5)** | **07:30, 12:30, 17:30** |
| **Pipeline `etl_sync_run`** | `mintsoft_asn` |
| **UI que alimenta** | [Inbound](Inbound.md) |

**Qué actualiza:** `GET /api/ASN/List` → `mintsoft_asn_list` (clientes `active='Y'`, ventana BookedIn ~5 días UTC por defecto), refresh de `mintsoft_asn_analytics` y capas mensuales inbound. Corre en **subprocess con timeout 15 min**. El join `Product/List` → PalletSizes no va en este cron (colgaba clientes grandes); se dispara desde Finances Settings.

**Manual:** `python -m services.etl.sync_mintsoft_asn`

---

### 3.6 `sync_services_report_all`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_services_report_all.py` |
| **Cron** | `hour=1, minute=0` |
| **Servidor (UTC)** | **01:00** |
| **Colombia (UTC−5)** | **20:00 del día anterior** |
| **Pipeline `etl_sync_run`** | `bi_smart_services_report_all` |
| **UI que alimenta** | [Finances](Finances.md) (servicios / Budget Compliance) |

**Qué actualiza:** snapshot desde BI Smart (`services_report_all`, líneas Florida Local / Interstate Inland) → `bi_smart_services_report_all` en `DATABASE_URL`. Filtro de fechas: **1 de enero del año en curso → ayer** (YTD).

**Variables:** `BI_SMART_DATABASE_URL` o `BI_SMART_DB_*`.

**Manual:** `python -m services.etl.sync_services_report_all`

20:00 Colombia = **01:00 UTC del día calendario siguiente**.

---

### 3.7 `sync_quickapp_quotes`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_quickapp_quotes.py` |
| **Cron** | `hour=6, minute=20` (diario) |
| **Servidor (UTC)** | **06:20** |
| **Colombia (UTC−5)** | **01:20** |
| **Pipeline `etl_sync_run`** | `quickapp_quotes` |
| **UI que alimenta** | [Finances](Finances.md) (QuickApp quotes / clasificación) |

**Qué actualiza:** BI Smart `quotations_report_all` → `staging.quickapp_quote` (vista `public.quickapp_quotes`; mes en curso; Florida Local todas; Interstate solo `DRAYAGE.`). Corre a primera hora, 5 min después de Primus. Ya no depende de `sync_services_report_all`.

**Manual:** `python -m services.etl.sync_quickapp_quotes`

---

### 3.7a `sync_primus_quotes`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_primus_quotes.py` |
| **Cron** | `hour=6, minute=22` (diario) |
| **Servidor (UTC)** | **06:22** |
| **Colombia (UTC−5)** | **01:22** |
| **Pipeline `etl_sync_run`** | `primus_quotes` |
| **UI que alimenta** | [Transport](Transport.md) (pestaña Quotes · LTL / FTL) |

**Qué actualiza:** Primus `GET /api/v1/database/costquote` (ventana rolling, default últimos 3 días) → `staging.primus_quote`. Alimenta las tarjetas LTL/FTL y la tabla unificada de Quotes junto con QuickApp (`01:20`). Corre en **subprocess con timeout 12 min**.

**Manual:** `python -m services.etl.sync_primus_quotes`

---

### 3.7b `sync_warehouse_storage`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_warehouse_storage.py` |
| **Cron** | `hour=6, minute=25` (diario) |
| **Servidor (UTC)** | **06:25** |
| **Colombia (UTC−5)** | **01:25** |
| **Pipeline `etl_sync_run`** | `warehouse_storage` |
| **UI que alimenta** | [Finances](Finances.md) (Billing Warehouse · Storage) |

**Qué actualiza:** `GET /api/Reports/ProductsInLocationReport` por cliente Mintsoft activo, join PalletSizes vía `GET /api/Product/List` (fallback ASN), y escribe `analytics.storage_location_snapshot` (vista compat `public.warehouse_storage_location`) con `etl_date` (fecha Colombia) para histórico. El billing del mes usa el snapshot más reciente de ese mes. Allocation cobra 1 pallet por ubicación; Quarantine = Quantity / PalletSizes. Corre en **subprocess con timeout 15 min**.

**Manual:** `python -m services.etl.sync_warehouse_storage`

---

### 3.8 `sync_quickbooks_qbo`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_quickbooks_qbo.py` |
| **Cron** | `hour=6, minute=0` (diario) |
| **Servidor (UTC)** | **06:00** |
| **Colombia (UTC−5)** | **01:00** |
| **Pipeline `etl_sync_run`** | `quickbooks_qbo` |
| **UI que alimenta** | [Finances](Finances.md) |

**Qué actualiza:** P&L Detail de QBO (Blue Jay + Quick Logistics) → `quickbooks` con las mismas transformaciones que Analysis (Business Line, Name Customer). Incluye costos y gastos. FACTURADO / clientes siguen usando solo Invoice, Credit Memo y Sales Receipt. Tras el load recalcula analytics derivadas, incluido `quickbooks_customer_inactive_bl_snapshot` (Not Yet Invoiced).

**OAuth:** el access token vive solo en memoria (~1 h). Intuit rota el refresh token en cada renovación; la fila vigente se guarda en `quickbooks_oauth_token` (script `082_quickbooks_oauth_token.sql`). `.env` (`QB_*_REFRESH_TOKEN`) solo siembra la tabla si aún no hay fila (`ON CONFLICT DO NOTHING`). Un reconnect manual (token nuevo en `.env` distinto al de BD) se reintenta una vez tras `invalid_grant` y se persiste si Intuit lo acepta. Local y el scheduler de `od-quick-usa` leen la misma RDS: no hace falta copiar el refresh a mano.

**Ventana:** mes actual (día 1 → hoy). Hasta el día 10 inclusive también reescribe el mes anterior completo.

**Manual:** `python -m services.etl.sync_quickbooks_qbo`

El cargue Excel en Settings sigue como emergencia: mismos transforms; un archivo solo de ingresos no borra Bills/Expenses del ETL.

---

### 3.9 `sync_bigin_deals`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_bigin_deals.py` |
| **Cron** | `hour=6 minute=30`, `hour=10 minute=0` y `hour=18,23 minute=30` |
| **Servidor (UTC)** | **06:30, 10:00, 18:30, 23:30** |
| **Colombia (UTC−5)** | **01:30, 05:00, 13:30, 18:30** |
| **Pipeline `etl_sync_run`** | `bigin_deals` |
| **UI que alimenta** | [Commercial](Commercial.md) |

**Qué actualiza:** deals Zoho Bigin → `bigin_deal`, historial de probabilidad/cierre, `bigin_deal_analytics` y `bigin_deal_lifecycle`. Corre en **subprocess con timeout 12 min** (los slots 13:30 / 18:30 Colombia son un job id aparte; un hang de Zoho no debe bloquear el siguiente turno).

**Manual:** `python -m services.etl.sync_bigin_deals`

---

### 3.10 `sync_bigin_activities`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_bigin_activities.py` |
| **Cron** | +5 min respecto a deals (`06:35, 10:05, 18:35, 23:35` UTC) |
| **Colombia (UTC−5)** | **01:35, 05:05, 13:35, 18:35** |
| **Pipeline `etl_sync_run`** | `bigin_activities` |
| **UI que alimenta** | Commercial |

**Qué actualiza:** actividades Bigin → `bigin_activity`. Misma aislamiento en subprocess (timeout 12 min) que deals.

**Manual:** `python -m services.etl.sync_bigin_activities`

---

### 3.11 `sync_finance_dashboard_snapshots`

| | |
|--|--|
| **Estado** | Activo |
| **Módulo Python** | `services/etl/sync_finance_dashboard_snapshots.py` |
| **Cron** | `hour=10, minute=20` (diario) |
| **Servidor (UTC)** | **10:20** |
| **Colombia (UTC−5)** | **05:20** |
| **Pipeline `etl_sync_run`** | `finance_dashboard_snapshots` |
| **UI que alimenta** | [Finances](Finances.md) dashboard (cards, gráficas, meta de tablas) · panel **Estado ETL** |

**Qué hace:** no llama APIs externas. Tras el lote de madrugada y el Bigin 10:00/10:05 UTC, refresca `quickbooks_customer_inactive_bl_snapshot` (Not Yet Invoiced) y escribe JSON en `dashboard_snapshot` **solo del mes default (regla día 10) y del último Analysis** (filtros All). No hace `from_scratch` de analytics QBO ni 18 meses (eso era timeout 30 min). Calienta Redis (TTL 6 h, cubre el pico ~05:20–11:20 Colombia). **Corre aunque algún ETL del lote haya fallado.** `status=success` en Estado ETL = vistas creadas; `rows_upserted` = períodos escritos. Encaja entre Bigin 10:05 y orders 11:00 (timeout 30 min). El stream de Finances **no** se invalida con Bigin 13:30/18:30.

**Manual:** `python -m services.etl.sync_finance_dashboard_snapshots`  
Timeout subprocess **30 min**.

---

## 4. Jobs inactivos (registrados en código, cron comentado)

### 4.1 `sync_easypost_weekly_rates`

| | |
|--|--|
| **Estado** | **Pausado** (`# scheduler.add_job` en `scheduler.py`) |
| **Módulo Python** | `services/etl/sync_easypost_weekly_rates.py` |
| **Cron previsto (no corre)** | Domingo 00:00 hora servidor |
| **Colombia si se reactivara** | Sábado 19:00 |
| **Pipeline** | `easypost_weekly_rates` |
| **UI** | [Rates](RatesEasypost.md) |

**Qué actualizaría:** cotización semanal de la maestra EasyPost (FedEx por defecto) → `easypost_rate_quote_run` + `easypost_rate_quotes`.

**Manual (sigue disponible):** `python -m services.etl.sync_easypost_weekly_rates`

---

## 5. CLI fuera del scheduler

No tienen cron. Solo corrida manual / one-shot:

| Comando | Uso |
|---------|-----|
| `python -m services.etl.sync_primus_quotes` | Quotes Primus (manual; el diario va en cron 01:22 Colombia) |
| `python -m services.etl.sync_primus_shipments` | Shipments + analytics (legacy / ventana corta) |
| `python -m services.etl.sync_primus_ytd_backfill` | Backfill YTD quotes+shipments |
| `python scripts/backfill_quickapp_quotes_history.py --from YYYY-MM --to YYYY-MM` | Backfill histórico `quickapp_quotes` (el diario solo pisa el mes en curso) |
| `python -m services.etl.sync_primus_api_extract` | Historial append-only `primus_api_extract` |
| `python -m services.etl.sync_quickbooks_qbo` | P&L QBO diario → `quickbooks` (manual) |
| `python -m services.etl.sync_quickbooks_qbo_extract_test --start YYYY-MM-DD --full-month` | P&L QuickBooks → `quickbooks_qbo_extract_test` |
| `python scripts/compare_qbo_extract_vs_upload.py --year YYYY --month M` | Compara P&L Detail vs `quickbooks` y exporta CSV |

El job diario de Transport + Finances es **`sync_primus_finance_daily`**, no estos CLI.

---

## 6. Cómo verificar una corrida

En el servidor (`~/services/tower`):

```bash
date                                          # zona del servidor (debe ser UTC)
docker compose logs scheduler --since "24h" | grep -iE 'Iniciando job|Job finalizado|Job fallido'

docker compose exec scheduler python -c "
from services.etl.sync_run_log import fetch_recent_runs
for r in fetch_recent_runs(limit=20):
    print(r['pipeline'], r['status'], r.get('triggered_by'), r.get('finished_at'), r.get('rows_upserted'))
"
```

`triggered_by=scheduler` = cron. `manual` = CLI / `docker compose exec|run`.  
`finished_at` está en UTC; restar 5 h para Colombia.

`GET /etl/runs` agrega `durationSeconds` (fin − inicio, en segundos). Si el fin es anterior al inicio, o falta una marca, el campo queda vacío. La pantalla sigue mostrando minutos u horas. No hay caché de esa lista.

---

## 7. Relación con otros docs

| Tema | Documento |
|------|-----------|
| Código del cron | [`services/etl/scheduler/scheduler.py`](../../services/etl/scheduler/scheduler.py) |
| Runbook ops (parcial) | [operations/maintenance-api-backend.md](../operations/maintenance-api-backend.md) |
| Inbound / ASN | [Inbound.md](Inbound.md) |
| Outbound / orders | [Outbound.md](Outbound.md) |
| Operational Overview | [Warehouse.md](Warehouse.md) |
| Transport / Primus | [Transport.md](Transport.md) |
| Finances (Primus + BI Smart) | [Finances.md](Finances.md) |
| Rates | [RatesEasypost.md](RatesEasypost.md) |
| Commercial / Bigin | [Commercial.md](Commercial.md) · [etl-bigin-backend.md](../reference/etl-bigin-backend.md) |

Al cambiar un `hour=` / `minute=` en `scheduler.py`, actualizar **este archivo** (secciones 2 y 3) en el mismo cambio.
