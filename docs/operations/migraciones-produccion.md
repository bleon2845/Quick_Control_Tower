# Migraciones en producción (paso B1)

Guía corta para IT. No retira el DDL automático de la API ni de los ETL: eso es el paso B2, solo cuando la comparación diga que no falta nada.

Horarios de ETL: [`docs/modules/ETLScheduler.md`](../modules/ETLScheduler.md). Hacer este trabajo **fuera** del lote de madrugada (06:00–06:35 UTC), de la franja de orders (11:00–23:00 UTC) y de los slots Bigin (06:30 / 10:00 / 18:30 / 23:30 UTC).

## Orden

1. **Snapshot de RDS**  
   Respaldo verificado (que se pueda restaurar), antes de tocar el esquema.

2. **Ver qué se va a aplicar y aplicarlo**  
   Desde el servidor o un puesto con `DATABASE_URL` de producción (no desde un `.env` de desarrollo que apunte a RDS por error). Primero la revisión, que no escribe nada (`--status` no consulta una base remota; `--check` sí, en solo lectura):

   ```bash
   python scripts/migrate.py --check --confirm-host <host-real-de-rds> | tee migrate-check-antes-$(date +%Y%m%d).txt
   ```

   Las migraciones pendientes deben ser 112 a 122. Si aparece otro archivo, detenerse y consultar. Luego aplicar:

   ```bash
   python scripts/migrate.py --apply --confirm-host <host-real-de-rds>
   ```

   Aplica todas las pendientes desde 112, cada una en su propia transacción:
   - `112` crea el registro `ops.schema_migration` y `117` cambia su clave al nombre de archivo, para admitir los números repetidos del legado.
   - `113`–`116` (ASN abiertos y cotizaciones) y `118`–`122` repiten lo que la API y los ETL ya hacen hoy al arrancar o correr. Si el cambio ya está hecho, no hacen nada. Las pruebas de integración aplican cada una dos veces, con la base vacía y con las tablas existentes.
   - `119` borra duplicados de `warehouse_storage_location` (se queda la captura más reciente del día), igual que hoy hace el código. `122` borra `quotes_quickapp` y `quotes_consolidated`, que el código ya borra y nadie lee.

   Si una migración falla, las anteriores quedan aplicadas y registradas. Corregir y volver a ejecutar `--apply`: solo aplica lo que falta.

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

   Solo lectura: no escribe. Lista lo que falta o sobra entre lo que anuncian los `CREATE` del repo y la base. **No revisa columnas añadidas con ALTER.** Guarda el archivo para el ticket y compártelo con desarrollo: define qué se puede retirar del código en el paso B2.

5. **Confirmar que la operación sigue normal**  
   Abrir la plataforma (login, Finances, Warehouse, Receiving y una cotización) y revisar en Settings → ETL status que el siguiente ETL termine bien.

## Paso B2 (después)

El retiro del DDL del código (arranque de la API, `ensure_*` de ETL, etc.) **solo** se hace cuando `--check` **no muestre faltantes**. Hasta entonces, la API y los ETL siguen creando y ajustando tablas como hoy.

## Local

Para probar sin tocar producción: `.\scripts\test-db.ps1 test` (PostgreSQL en `127.0.0.1:5433`, sin leer `.env`).
