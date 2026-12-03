# Migraciones en producción

Guía corta para IT. El DDL automático de Warehouse (Mintsoft, Operational Overview, KPI, locations) ya no corre en la API/ETL; el resto de módulos aún puede crear tablas al arrancar hasta las siguientes rondas B2.

Horarios de ETL: [`docs/modules/ETLScheduler.md`](../modules/ETLScheduler.md). Hacer este trabajo **fuera** del lote de madrugada (06:00–06:35 UTC), de la franja de orders (11:00–23:00 UTC) y de los slots Bigin (06:30 / 10:00 / 18:30 / 23:30 UTC).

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

## Local

Para probar sin tocar producción: `.\scripts\test-db.ps1 test` (PostgreSQL en `127.0.0.1:5433`, sin leer `.env`).
