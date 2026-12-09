# Migraciones en producción

Guía corta para IT. El DDL automático de Warehouse (Mintsoft, Operational Overview, KPI, locations) ya no corre en la API/ETL; el resto de módulos aún puede crear tablas al arrancar hasta las siguientes rondas B2.

Horarios de ETL: [`docs/modules/ETLScheduler.md`](../modules/ETLScheduler.md). Hacer este trabajo **fuera** del lote de madrugada (06:00–06:35 UTC), de la franja de orders (11:00–23:00 UTC), de los slots Bigin (06:30 / 10:00 / 18:30 / 23:30 UTC) y del ETL BI Smart `sync_services_report_all` (01:00 UTC = 20:00 Colombia; tarda más de 30 min).

**Antes de detener el scheduler**, confirmar que no hay un job corriendo. `docker compose stop scheduler` corta el job en curso sin aviso (2026-12-03 se cortó BI Smart y quedó `public.bi_smart_services_report_all_staging`; la tabla final no se tocó y se recargó a mano):

```bash
grep -E "Iniciando job|finalizado|fallido" ~/services/tower/scheduler-logs/scheduler.log | tail -5
```

Si la última línea es `Iniciando job: …` sin su `finalizado`/`fallido`, esperar a que termine.

**ETL manuales** (después de un deploy o para recuperar una corrida): usar un contenedor aparte con la imagen del scheduler, que no lleva la etiqueta `autoheal` ni el healthcheck de la API:

```bash
docker compose run --rm --no-deps scheduler python -m services.etl.<modulo> > ~/<modulo>_$(date +%Y%m%d).log 2>&1; echo "exit=$?"; tail -8 ~/<modulo>_$(date +%Y%m%d).log
```

No usar `docker compose exec api …` para ETL largos: comparten 1 CPU / 1 GB con la API, y si el healthcheck falla `autoheal` reinicia `api` y corta el ETL (pasó con `sync_warehouse_storage` el 2026-12-03). `docker compose run --rm api scripts/migrate.py …` sigue siendo válido porque termina en segundos.

## Orden

1. **Snapshot de RDS**  
   Respaldo verificado (que se pueda restaurar), antes de tocar el esquema.

2. **Ver qué se va a aplicar y aplicarlo**  
   Desde el servidor o un puesto con `DATABASE_URL` de producción (no desde un `.env` de desarrollo que apunte a RDS por error). Primero la revisión, que no escribe nada (`--status` no consulta una base remota; `--check` sí, en solo lectura):

   ```bash
   python scripts/migrate.py --check --confirm-host <host-real-de-rds> | tee migrate-check-antes-$(date +%Y%m%d).txt
   ```

   Luego aplicar (imprime una línea por archivo y un resumen al final):

   ```bash
   python scripts/migrate.py --apply --confirm-host <host-real-de-rds>
   ```

   Aplica todas las pendientes desde 112, cada una en su propia transacción. Si no hay pendientes: `No había migraciones pendientes.`
   - En RDS (2026-12-02) ya están 112–123, el `--baseline` y el registro al día.
   - Si aparecen scripts **124+** nuevos en el repo, se aplican igual con `--apply`; deben ser idempotentes (no-op si la base ya tiene el cambio).
   - Si una migración falla, las anteriores quedan aplicadas. Corregir y volver a ejecutar `--apply`.

3. **Alta histórica (`--baseline`)**  
   Registra los scripts anteriores a 112 **sin ejecutar su SQL** (la base ya los tiene):

   ```bash
   python scripts/migrate.py --baseline --confirm-host <host-real-de-rds>
   ```

   Cada fila queda con `applied_by = baseline`. Si se corre otra vez, no duplica. Si un archivo cambió de contenido, se detiene.

4. **Comparar (`--check`) y guardar la salida**  

   ```bash
   python scripts/migrate.py --check --confirm-host <host-real-de-rds> | tee migrate-check-$(date +%Y%m%d).txt
   ```

   Solo lectura: no escribe. Lista lo que falta o sobra. **No revisa columnas añadidas con ALTER.** El esquema `public` no cuenta como sobrante. Las 4 vistas materializadas `mv_*` del script 045 (método viejo) no se exigen: las sustituyen las capas 051/053.

5. **Confirmar que la operación sigue normal**  
   Abrir la plataforma (login, Finances, Warehouse, Receiving y una cotización) y revisar en Settings → ETL status que el siguiente ETL termine bien.

## Paso B2

- **Ronda 1 (hecha en código):** Warehouse deja de crear tablas en runtime; si falta un objeto responde con *Falta … Aplica las migraciones con scripts/migrate.py --apply.*
- **Siguientes rondas:** Finance, Auth, Quotes, etc. Solo después de que `--check` no muestre faltantes relevantes.

## Capas ASN (scripts 124–126)

Desplegar **código + migraciones en el mismo cambio**. Ventana **fuera** del ETL de ASN (ver `ETLScheduler.md`).

1. Respaldo puntual de las dos tablas:
   ```bash
   pg_dump "$DATABASE_URL" -t public.mintsoft_asn_list -t public.mintsoft_asn_analytics \
     -f asn-before-layers-$(date +%Y%m%d).sql
   ```
2. `--check --confirm-host <host>` y guardar salida.
3. `--apply --confirm-host <host>` (debe aplicar 124, 125 y 126; cada una imprime `aplicada`).
4. `--check` de nuevo: no deben faltar `staging.mintsoft_asn_line` ni `analytics.asn_line`; en `public` deben aparecer como **VIEW**.

**Rollback (si hace falta revertir solo el movimiento):**

```sql
DROP VIEW IF EXISTS public.mintsoft_asn_list;
ALTER TABLE staging.mintsoft_asn_line RENAME TO mintsoft_asn_list;
ALTER TABLE staging.mintsoft_asn_list SET SCHEMA public;

DROP VIEW IF EXISTS public.mintsoft_asn_analytics;
ALTER TABLE analytics.asn_line RENAME TO mintsoft_asn_analytics;
ALTER TABLE analytics.mintsoft_asn_analytics SET SCHEMA public;
```

Luego redeploy del código anterior a las capas. `raw.mintsoft_asn` se puede dejar o `DROP TABLE` si no se usa.

## Capas Orders / Outbound histórico (scripts 127–128)

Desplegar **código + migraciones en el mismo cambio**. Ventana **fuera** del job de órdenes `:00` (11–23 UTC) y del correo horario `:20`/`:45`. Detener el scheduler antes de aplicar.

1. Respaldo puntual de las tres tablas:
   ```bash
   pg_dump "$DATABASE_URL" \
     -t public.mintsoft_orders_list \
     -t public.mintsoft_orders_namevalues_list \
     -t public.mintsoft_orders_analytics \
     -f orders-before-layers-$(date +%Y%m%d).sql
   ```
2. Detener el contenedor/proceso del scheduler ETL.
3. `--check --confirm-host <host>` y guardar salida.
4. `--apply --confirm-host <host>` (debe aplicar 127 y 128; cada una imprime `aplicada`).
5. `--check` de nuevo: no deben faltar `raw.mintsoft_order`, `staging.mintsoft_order_line`, `staging.mintsoft_order_namevalue` ni `analytics.order_line`; en `public` los tres nombres viejos deben ser **VIEW**.
6. Levantar scheduler y, si aplica, recargar nginx.

**Rollback (si hace falta revertir solo el movimiento):**

```sql
DROP VIEW IF EXISTS public.mintsoft_orders_list;
ALTER TABLE staging.mintsoft_order_line RENAME TO mintsoft_orders_list;
ALTER TABLE staging.mintsoft_orders_list SET SCHEMA public;

DROP VIEW IF EXISTS public.mintsoft_orders_namevalues_list;
ALTER TABLE staging.mintsoft_order_namevalue RENAME TO mintsoft_orders_namevalues_list;
ALTER TABLE staging.mintsoft_orders_namevalues_list SET SCHEMA public;

DROP VIEW IF EXISTS public.mintsoft_orders_analytics;
ALTER TABLE analytics.order_line RENAME TO mintsoft_orders_analytics;
ALTER TABLE analytics.mintsoft_orders_analytics SET SCHEMA public;
```

Luego redeploy del código anterior a las capas. `raw.mintsoft_order` se puede dejar o `DROP TABLE` si no se usa.

**Nota:** si el sync de órdenes falla tras el despliegue, `sync_mintsoft_orders_new` (Operational Overview + correo) no se dispara. Validar una corrida OK fuera de la ventana crítica.

## Capas Overview / Operational Overview (script 129)

Desplegar **código + migración en el mismo cambio**. `TRUNCATE` sobre la vista fallaría: el escritor debe apuntar a `analytics.overview_order_line` en el mismo deploy. Ventana **sin** job de órdenes `:00`, follow-up `:15` ni correo `:20`/`:45`. Detener el scheduler.

1. Respaldo puntual de las cinco tablas:
   ```bash
   pg_dump "$DATABASE_URL" \
     -t public.mintsoft_orders_new \
     -t public.operational_overview_snapshot_run \
     -t public.operational_overview_snapshot_section \
     -t public.operational_overview_snapshot_order \
     -t public.operational_overview_snapshot_status \
     -f overview-before-layers-$(date +%Y%m%d).sql
   ```
2. Detener el contenedor/proceso del scheduler ETL.
3. `--check --confirm-host <host>` y guardar salida.
4. `--apply --confirm-host <host>` (debe aplicar 129; imprime `aplicada`).
5. `--check` de nuevo: no deben faltar `analytics.overview_order_line` ni `analytics.overview_snapshot_*`; en `public` los cinco nombres viejos deben ser **VIEW**.
6. Levantar scheduler y, si aplica, recargar nginx.
7. Correr a mano `python -m services.etl.sync_mintsoft_orders_new` y verificar el Overview (UI o API) y un corte de snapshot.

**Rollback (si hace falta revertir solo el movimiento; hijos antes que run):**

```sql
DROP VIEW IF EXISTS public.operational_overview_snapshot_status;
DROP VIEW IF EXISTS public.operational_overview_snapshot_section;
DROP VIEW IF EXISTS public.operational_overview_snapshot_order;
DROP VIEW IF EXISTS public.operational_overview_snapshot_run;
DROP VIEW IF EXISTS public.mintsoft_orders_new;

ALTER TABLE analytics.overview_snapshot_status RENAME TO operational_overview_snapshot_status;
ALTER TABLE analytics.operational_overview_snapshot_status SET SCHEMA public;
ALTER TABLE analytics.overview_snapshot_section RENAME TO operational_overview_snapshot_section;
ALTER TABLE analytics.operational_overview_snapshot_section SET SCHEMA public;
ALTER TABLE analytics.overview_snapshot_order RENAME TO operational_overview_snapshot_order;
ALTER TABLE analytics.operational_overview_snapshot_order SET SCHEMA public;
ALTER TABLE analytics.overview_snapshot_run RENAME TO operational_overview_snapshot_run;
ALTER TABLE analytics.operational_overview_snapshot_run SET SCHEMA public;
ALTER TABLE analytics.overview_order_line RENAME TO mintsoft_orders_new;
ALTER TABLE analytics.mintsoft_orders_new SET SCHEMA public;
```

Luego redeploy del código anterior a las capas.

## Capas KPI mensuales + novedades (script 130)

Desplegar **código + migración en el mismo cambio**. Ventana **sin** sync de órdenes `:00` ni de ASN; **avisar que nadie edite novedades In Full / On Time** durante el deploy. Detener el scheduler.

1. Respaldo puntual de las 11 tablas (la 12.ª es VIEW `kpi_in_full_order`):
   ```bash
   pg_dump "$DATABASE_URL" \
     -t public.inbound_monthly_kpi_archive \
     -t public.inbound_monthly_kpi_recent \
     -t public.inbound_monthly_ontime_archive \
     -t public.inbound_monthly_ontime_recent \
     -t public.outbound_monthly_kpi_archive \
     -t public.outbound_monthly_kpi_recent \
     -t public.outbound_monthly_ontime_archive \
     -t public.outbound_monthly_ontime_recent \
     -t public.outbound_monthly_ontime_overrides \
     -t public.kpi_in_full_novedad \
     -t public.kpi_on_time_novedad \
     -f kpi-before-layers-$(date +%Y%m%d).sql
   ```
2. Detener el scheduler ETL.
3. `--check --confirm-host <host>` y guardar salida.
4. `--apply --confirm-host <host>` (debe aplicar 130).
5. `--check` de nuevo: capas en `analytics.*`, novedades/overrides en `warehouse.*`; nombres viejos en `public` como **VIEW**.
6. Levantar scheduler y, si aplica, recargar nginx.
7. Correr a mano un sync de ASN y de órdenes; verificar Customer KPI Inbound/Outbound y que un PATCH de novedad escriba en `warehouse.*`.

**Rollback:** DROP VIEW public de las 12 relaciones; devolver `warehouse.in_full_order` (VIEW) antes que `in_full_issue`; SET SCHEMA public de analytics/warehouse según encabezado de `130_warehouse_move_kpi_layers.sql`; redeploy del código anterior.

## Capas Storage (scripts 131–132)

Desplegar **código + migraciones en el mismo cambio**. Ventana **fuera** de `sync_warehouse_storage` **06:25 UTC**, de orders `:00` y de BI Smart **01:00 UTC**. **Avisar que nadie pulse sync de ubicaciones en Storage** durante el deploy. Revisar que no haya job corriendo antes de detener el scheduler.

1. Respaldo puntual:
   ```bash
   pg_dump "$DATABASE_URL" \
     -t public.warehouse_location \
     -t public.warehouse_storage_location \
     -f storage-before-layers-$(date +%Y%m%d).sql
   ```
2. Detener el scheduler ETL.
3. `--check --confirm-host <host>` y guardar salida.
4. `--apply --confirm-host <host>` (debe aplicar **131** y **132**).
5. `--check` de nuevo: `raw.mintsoft_location`, `warehouse.location`, `analytics.storage_location_snapshot`; nombres viejos en `public` como **VIEW**.
6. Levantar scheduler; recargar nginx si aplica.
7. Correr a mano el snapshot Storage y probar el sync de ubicaciones desde la app:
   ```bash
   docker compose run --rm --no-deps scheduler \
     python -m services.etl.sync_warehouse_storage
   ```
   En la UI Storage: sync de ubicaciones (escribe `raw.mintsoft_location` + `warehouse.location`).

**Rollback:** DROP VIEW `public.warehouse_location` y `public.warehouse_storage_location`; SET SCHEMA public según encabezado de `132_warehouse_move_storage.sql`; `DROP TABLE IF EXISTS raw.mintsoft_location`; redeploy del código anterior.

## Capas Transport Brokerage (script 143)

Desplegar **código + migración en el mismo cambio** (incluye retiro de DDL runtime Primus/QuickApp). Ventana **fuera** de `primus_finance_daily` **06:15**, `quickapp_quotes` **06:20**, `primus_quotes` **06:22** UTC; también BI Smart **01:00**, orders `:00` y Storage **06:25**. Revisar que no haya job corriendo antes de detener el scheduler.

1. Respaldo puntual:
   ```bash
   pg_dump "$DATABASE_URL" \
     -t public.primus_api_extract \
     -t public.primus_shipments \
     -t public.primus_quotes \
     -t public.quickapp_quotes \
     -t public.primus_shipments_analytics \
     -t public.primus_shipments_open \
     -t public.primus_shipments_closed \
     -t public.primus_brokerage_sync_meta \
     -f transport-before-layers-$(date +%Y%m%d).sql
   ```
2. Detener el scheduler ETL.
3. `--check --confirm-host <host>` y guardar salida.
4. `--apply --confirm-host <host>` (debe aplicar **143**).
5. `--check` de nuevo: `raw.primus_api_extract`, `staging.primus_shipment|primus_quote|quickapp_quote`, `analytics.shipment|shipment_open|shipment_closed`, `transport.sync_meta`; nombres viejos en `public` como **VIEW**.
6. Levantar scheduler; recargar nginx si aplica.
7. Correr a mano:
   ```bash
   docker compose run --rm --no-deps scheduler \
     python -m services.etl.sync_primus_shipments
   docker compose run --rm --no-deps scheduler \
     python -m services.etl.sync_primus_quotes
   docker compose run --rm --no-deps scheduler \
     python -m services.etl.sync_quickapp_quotes
   ```
   Verificar `/platform/brokerage` y que Finances proyección Primus lea `analytics.shipment_open`.

**Rollback:** DROP VIEW public de las 8 relaciones; RENAME + SET SCHEMA public según encabezado de `143_transport_move_primus_quickapp_to_layers.sql`; redeploy del código anterior.

## Local

Para probar sin tocar producción: `.\scripts\test-db.ps1 test` (PostgreSQL en `127.0.0.1:5433`, sin leer `.env`).
