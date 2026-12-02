# Despliegue — Quick Control Tower

Guía para **IT / plataforma** y checklist de variables. La aplicación es **Next.js + FastAPI** con **ETL en proceso separado** (contenedor `scheduler`).

**Acceso web:** URL de la plataforma Next.js (`web`, puerto 3000). En producción el login está **activo**: `QCT_AUTH_DISABLED=false`, usuarios en PostgreSQL y **2FA por correo**. `QCT_AUTH_DEV_SHOW_CODE` debe quedar apagado.

---

## Arquitectura en producción

| Servicio | Rol | Comando |
|----------|-----|---------|
| **web** | UI Next.js (puerto 3000) | imagen `web/Dockerfile` (user `nextjs`) |
| **api** | REST API (puerto 8000) | `uvicorn api.app.main:app` (user `qct` UID **10001**) |
| **worker** | Cola Finance (uploads, analysis, commits) | `python -m api.app.jobs.worker` (user `qct` UID **10001**) |
| **scheduler** | ETL Mintsoft, Bigin, EasyPost | `python -m services.etl.scheduler.scheduler` (user `qct` UID **10001**) |
| **mailpit** | SMTP + bandeja web para códigos 2FA (puertos 1025 / 8025) | imagen `axllent/mailpit` |
| **redis** | Cache KPI / sesiones / cola de jobs | imagen `redis:7-alpine` |
| **PostgreSQL** | Persistencia (gestionada por IT o contenedor `db`) | — |

API, worker y scheduler **no** corren como root (QCT-2026-09). En `compose.yml` llevan `user: "10001:10001"`.

Finance uploads usan el named volume `job-uploads` (compartido por `api` y `worker`). **No** bind-montar `./job-uploads`: Compose crea esa carpeta como `root:root` y el proceso 10001 recibe `PermissionError`.

No ejecutar el scheduler dentro del mismo proceso que la API en producción.

---

## Checklist de variables (obligatorias según uso)

### Acceso a la aplicación (login + 2FA)

| Variable | Valor en producción |
|----------|---------------------|
| `QCT_AUTH_DISABLED` | **`false`** — login obligatorio (también es el default si la variable no está definida: API y `compose.yml`) |
| `QCT_AUTH_DEV_SHOW_CODE` | **apagado** / `false` — nunca mostrar el código 2FA en pantalla |
| `DATABASE_URL` | Base con tablas `app_users` / `app_auth_codes` |
| `SMTP_*` | Correo real para códigos 2FA (no Mailpit expuesto a internet) |
| `QCT_JWT_SECRET` | Secreto aleatorio fuerte (mín. 32 caracteres; ver `.env.example`) |

Alta de usuarios: `scripts/create_app_user.py`. Detalle en [Autenticación (login + 2FA por email)](#autenticación-login--2fa-por-email).

### Base de datos (casi todas las páginas)

| Variable | Descripción |
|----------|-------------|
| `DATABASE_URL` | `postgresql+psycopg2://user:pass@host:5432/dbname` |

Usar las **mismas credenciales** del entorno actual si IT despliega contra la misma instancia PostgreSQL (entregar por canal seguro, no en Git).

### Mintsoft WMS (modo API en KPIs + ETL)

| Variable | Descripción |
|----------|-------------|
| `BASE_URL` | URL base de la API (sin barra final) |
| `API_KEY` | Clave `ms-apikey` |

Mismos valores que el entorno actual si aplica.

### EasyPost (Rates + job domingo)

| Variable | Descripción |
|----------|-------------|
| `EASYPOST_API_KEY` | API key EasyPost |

### Zoho Bigin (Commercial + ETL)

| Variable | Descripción |
|----------|-------------|
| `BIGIN_CLIENT_ID` | OAuth client ID |
| `BIGIN_CLIENT_SECRET` | OAuth client secret |
| `BIGIN_REFRESH_TOKEN` | Refresh token |
| `BIGIN_BASE_URL` | Opcional; default `https://www.zohoapis.com/bigin/v2` |

Alternativa: archivo opcional `config/secrets.toml` (mismas claves que `.env`).

### ETL BI Smart (Finances — job diario 05:00)

| Variable | Descripción |
|----------|-------------|
| `BI_SMART_DATABASE_URL` | URL completa a la base fuente `bi_smart` |
| o `BI_SMART_DB_HOST`, `BI_SMART_DB_PORT`, `BI_SMART_DB_USER`, `BI_SMART_DB_PASSWORD`, `BI_SMART_DB_NAME` | Por partes |
| `BI_SMART_SOURCE_SCHEMA` / `BI_SMART_SOURCE_TABLE` | Opcional (default tabla `services_report_all`) |

El destino del snapshot es **`DATABASE_URL`** (p. ej. `usa_operation`), tabla `bi_smart_services_report_all`. Manual: `python scripts/sync_bi_smart_services.py`.

### ETL opcionales

Ver `docs/reference/external-apis-backend.md` (`ETL_ORDERS_*`, `BIGIN_ACTIVITY_MODULES`, etc.).

### Límites de subida (API) — trabajo reciente

| Variable | Default | Uso |
|----------|---------|-----|
| `QCT_MAX_UPLOAD_MB` | `25` | Tope para Finance `/uploads/*` y Rates master/quote (1–100). Middleware + lectura por chunks; HTTP 413 si se excede. |

### JWT y cookies de sesión (API) — trabajo reciente

| Variable | Default | Uso |
|----------|---------|-----|
| `QCT_JWT_SECRET` | *(obligatorio)* | Firma del JWT. Alias legado `JWT_SECRET` solo si `QCT_JWT_SECRET` falta. |
| `QCT_ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | TTL del JWT de acceso (5–1440). |
| *(cookie)* | Secure **on** | Cookie `__Host-qct_access_token` (Secure, Path=/, sin Domain). En HTTP local (`QCT_COOKIE_INSECURE_DEV`) se usa `qct_access_token`. |
| `QCT_COOKIE_INSECURE_DEV` | unset | `true` solo en HTTP local (dev). Nunca en producción. |
| `QCT_COOKIE_SECURE` | *(opcional)* | Override explícito si hace falta; el default ya es seguro. |
| `QCT_COOKIE_NAME` | *(auto)* | Override del nombre; por defecto `__Host-…` si Secure. |

### Transporte — umbrales (trabajo reciente)

| Variable | Default | Uso |
|----------|---------|-----|
| `QCT_TRANSPORT_GP_HEALTHY_PCT` | `0.15` | GP sano desde este valor (escala 0–1 del panel). |
| `QCT_TRANSPORT_SHARE_POSITIVE_PCT` | `0.25` | Participación `positive` desde este valor. |
| `QCT_TRANSPORT_SHARE_NEUTRAL_PCT` | `0.10` | Participación `neutral` desde este valor. |

---

## Red y firewall

El servidor/contenedor debe poder salir por **HTTPS** hacia:

- Host de **PostgreSQL** (puerto 5432 o el definido por IT)
- **Mintsoft** (`BASE_URL`)
- **EasyPost** (`api.easypost.com`)
- **Zoho Bigin** (`www.zohoapis.com` / accounts Zoho)
- **Mailpit** (puerto **1025** SMTP interno) o **SMTP** corporativo (587/465) si login con 2FA está activo

Si Mintsoft restringe por IP, registrar la IP pública del servidor de despliegue.

---

## Docker (referencia)

```bash
cp .env.example .env
# Editar .env con valores reales (no commitear)
# Producción: QCT_AUTH_DISABLED=false y QCT_AUTH_DEV_SHOW_CODE sin activar

docker compose build
docker compose up -d
```

Servicios:

- **web** → puerto **3000** (Next.js)
- **api** → puerto **8000** (FastAPI)
- **worker** → jobs Finance (Redis); comparte el volumen `job-uploads` con `api`
- **mailpit** → SMTP **1025**, interfaz web **8025** (correos 2FA capturados; ver [Mailpit](https://mailpit.axllent.org/docs/install/))
- **scheduler** → ETL en background
- **db** → solo para entornos de prueba; en producción usar RDS/PostgreSQL gestionado

### Healthcheck

```bash
docker compose exec api python -c "from api.app.main import app; print('ok')"
docker compose exec scheduler python scripts/healthcheck.py
python scripts/check_database.py
```

El healthcheck del contenedor **no falla** si la BD está vacía (falta ETL inicial); sí falla si no hay conexión.

---

## ETL inicial (primera puesta en marcha)

Con `DATABASE_URL` configurada, desde el contenedor **scheduler** o un job one-shot:

```bash
python -m services.etl.sync_mintsoft_clients
python -m services.etl.sync_mintsoft_asn
python -m services.etl.sync_mintsoft_orders
python -m services.etl.sync_bigin_deals
python -m services.etl.sync_bigin_activities
python -m services.etl.sync_services_report_all
# Opcional:
python -m services.etl.sync_easypost_weekly_rates
```

Con Finances: ejecutar **Analysis** en la UI tras cargar QuickBooks/Primus, o `python scripts/refresh_quickbooks_analytics.py`.

### Alta de usuarios (solo si login 2FA activo)

```bash
python scripts/create_app_user.py --email admin@empresa.com --password "..." --user-type company
# Pegar el SQL generado en la base DATABASE_URL (tablas app_users / app_auth_codes se crean al primer login).
```

Luego validar en la UI: Inbound/Outbound en modo **PostgreSQL**.

---

## Publicación en repositorio para IT

**Subir al repo:**

- Código fuente, `Dockerfile`, `docker-compose.yml`, `requirements.txt`, `DEPLOY.md`, `.env.example`

**No subir:**

- `.env`, `config/secrets.toml`, credenciales, dumps de BD

IT suele: construir imagen → registry → desplegar en Kubernetes/VM → inyectar **secrets** como variables de entorno → configurar **TLS** (ingress/reverse proxy) delante de **web** y **api**.

**Cabeceras de seguridad (QCT-2026-10):** Next.js (`web/next.config.js`) envía HSTS, CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options`, `Referrer-Policy` y `Permissions-Policy`. Conviene **replicar el mismo conjunto** en el ingress/reverse proxy. Ajuste `connect-src` de la CSP si la API pública no coincide con `NEXT_PUBLIC_API_URL`.

`/platform`, `/auth`, `/dashboard`, `/quotes`, `/qct-api` y sus subrutas también envían `X-Robots-Tag: noindex, nofollow`. `/` y `/es` no. `robots.txt` permite `/`, bloquea solo `/qct-api/` e indica `https://tower.quick.us/sitemap.xml`. El sitemap incluye únicamente `/` y `/es`.

`NEXT_PUBLIC_GA_MEASUREMENT_ID` y `NEXT_PUBLIC_PRIVACY_URL` se hornean al **compilar** la web. Cambiarlas exige volver a construir la imagen (`web/Dockerfile` las declara como `ARG` y `ENV` de la etapa de compilación; `compose.yml` las pasa como argumentos). Vacías, o inválidas, la medición no existe: no hay aviso ni dominios de Google en la CSP. Solo se activa si el identificador cumple `G-` más letras y números, y la privacidad es `https` de `quick.us` o de un subdominio. No usar el identificador de quick.us sin decisión del responsable.

Si alguien carga otra página y después pasa a la landing sin recargar, esa visita no se mide. Es intencional: las demás páginas no permiten Google en su CSP y el navegador conserva esa política. Con Atrás y Adelante, el navegador cambia la URL antes de avisar a la página, así que `ga-disable` se activa al recibir `popstate`. Con `pushState` y `replaceState`, se activa antes de cambiar la URL.

En el flujo de datos de Google Analytics hay que **desactivar todas las opciones de «Enhanced measurement»**, en especial formularios y cambios del historial. También hay que desactivar los datos proporcionados por usuarios, las señales de Google y los anuncios. Así no aparecen eventos fuera de la lista de la landing. Crear como dimensiones personalizadas `language`, `placement`, `service`, `destination`, `metric_name`, `metric_rating` y `metric_update`, y `metric_value` como métrica. LCP, INP y CLS se evalúan con el percentil 75 y al menos 28 días. Los informes normales de Google Analytics pueden no mostrar ese percentil: usar BigQuery o el informe Core Web Vitals de Search Console. Con pocas visitas, no hay datos suficientes.

`tower.quick.us` explica la torre de control. `quick.us` tiene las páginas completas de servicios. No se copia el contenido de un sitio en el otro. Después de publicar, una persona de Quick confirma el dominio en Search Console, envía el sitemap y valida la página. Esos pasos no se ejecutan desde el repositorio.

**Credenciales:** PostgreSQL, Mintsoft, Bigin y EasyPost son las del **entorno actual**; IT las configura en el servidor según `.env.example` (recibir por vault/ticket, no por Git).

---

## Go-live para IT: URL pública con login

Al abrir la URL, los usuarios deben ver la **pantalla de login** (no el dashboard a pelo). Tras email + contraseña reciben un código 2FA por correo.

Antes de comunicar la URL al negocio, IT debe:

1. Confirmar **`QCT_AUTH_DISABLED=false`** y **`QCT_AUTH_DEV_SHOW_CODE` apagado** (default de la API y de `compose.yml` para `QCT_AUTH_DISABLED`: login activo si la variable no está definida).
2. Configurar **`DATABASE_URL`**, **`QCT_JWT_SECRET`**, **SMTP** corporativo y APIs (Mintsoft, Bigin, EasyPost).
3. Crear usuarios en `app_users` (`scripts/create_app_user.py`).
4. Publicar detrás de **HTTPS**.
5. Ejecutar el **ETL inicial** para que los dashboards no salgan vacíos.
6. Comunicar **URL + credenciales de cada usuario** (o el flujo de invitación) y el contacto de soporte IT.

### Checklist rápido antes de abrir la URL

| Paso | Verificación |
|------|----------------|
| 1 | `QCT_AUTH_DISABLED=false` y `QCT_AUTH_DEV_SHOW_CODE` apagado |
| 2 | `DATABASE_URL`, `QCT_JWT_SECRET`, SMTP y APIs configuradas |
| 3 | Usuarios de prueba creados en `app_users` |
| 4 | Prueba en ventana privada: abrir URL → **debe verse el login**; completar 2FA con correo real |
| 5 | HTTPS activo en el dominio público |
| 6 | ETL Mintsoft (y Bigin si aplica) ejecutado al menos una vez |
| 7 | Comunicar URL y acceso a usuarios + contacto de soporte IT |

---

## Autenticación (login + 2FA por email)

La API exige sesión en las rutas protegidas. Con **`QCT_AUTH_DISABLED=false`** (producción y default si la variable no está definida) hay pantalla de login. Solo desarrollo local puede poner `QCT_AUTH_DISABLED=true` para omitir login.

### Producción: PostgreSQL + 2FA por correo

| Variable | Uso |
|----------|-----|
| `QCT_AUTH_DISABLED` | `false` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, `SMTP_USE_SSL` | Envío de códigos 2FA y recuperación de contraseña |
| `SMTP_FROM` | Remitente mostrado en el correo |
| `SMTP_USER`, `SMTP_PASSWORD` | Solo si el servidor SMTP lo exige (no necesario con Mailpit por defecto) |
| `MAILPIT_SMTP_PORT`, `MAILPIT_UI_PORT` | Puertos expuestos del contenedor Mailpit en Compose (solo entornos de prueba) |

**No usar en producción:** `QCT_AUTH_DEV_SHOW_CODE=true` (muestra el código en pantalla).

#### Mailpit (envío SMTP en Docker)

Con `docker compose`, el servicio **mailpit** ([documentación](https://mailpit.axllent.org/docs/install/)) recibe los correos de la app por SMTP. Valores típicos en `.env`:

| Variable | Valor (contenedor `app`) |
|----------|--------------------------|
| `SMTP_HOST` | `mailpit` |
| `SMTP_PORT` | `1025` |
| `SMTP_USE_TLS` | `false` |
| `SMTP_USE_SSL` | `false` |
| `SMTP_FROM` | `noreply@su-dominio.com` |

Los códigos 2FA quedan en la **bandeja web** de Mailpit (`http://<servidor>:8025`). Restringir el puerto 8025 a red interna o VPN; opcionalmente proteger la UI con `MP_UI_AUTH` (ver [configuración Docker de Mailpit](https://mailpit.axllent.org/docs/install/docker/)).

Para que los usuarios reciban el código en su **bandeja real** (Gmail, Outlook, etc.), IT puede:

1. Sustituir `SMTP_*` por el servidor corporativo (Office 365, etc.), o  
2. Configurar **rele SMTP saliente** en Mailpit hacia el proveedor corporativo.

Prueba de envío desde el contenedor:

```bash
docker compose exec app python scripts/test_smtp.py --to usuario@empresa.com
# Ver el mensaje en Mailpit → http://localhost:8025
```

Usuarios en PostgreSQL (`app_users`); alta manual con `scripts/create_app_user.py`. Roles:

- **company** — menú completo (Finances, Commercial, etc.)
- **client** — solo Inbound/Outbound KPIs (cliente asignado)

Flujo: email + contraseña → código de 6 dígitos por correo (10 min) → sesión.

Sin usuarios en `app_users` y con auth activada, el login no puede completarse.

### Checklist login 2FA en producción

| Paso | Verificación |
|------|----------------|
| 1 | `QCT_AUTH_DISABLED=false`, `QCT_AUTH_DEV_SHOW_CODE` apagado |
| 2 | `SMTP_*` corporativo; prueba con `scripts/test_smtp.py` |
| 3 | Usuarios creados en `app_users` (`create_app_user.py`) |
| 4 | `DATABASE_URL` apunta a la base correcta (p. ej. `usa_operation`) |
| 5 | `QCT_JWT_SECRET` fuerte y distinto del de otros entornos |
| 6 | HTTPS en el dominio público |

SSO corporativo puede añadirse después vía reverse proxy (OAuth2/OIDC).

---

## Publicar una versión

Pasos para llevar a producción lo que está en `main`. No ejecutar ETL ni la API desde un puesto de desarrollo cuyo `.env` apunte a producción.

1. **CI en verde** — pipelines de GitHub/Gitea OK (tests unitarios + lint/build de Next.js) en el commit a publicar.
2. **Anotar la versión actual** — imagen/tag o commit desplegado hoy, para poder volver atrás.
3. **Snapshot de RDS** — tomar respaldo y **probar** que se puede restaurar (no basta con crearlo).
4. **Revisar el `.env` del servidor** — sobre todo:
   - `QCT_AUTH_DISABLED=false`
   - `QCT_AUTH_DEV_SHOW_CODE` apagado
   - `QCT_JWT_SECRET`, `QCT_ACCESS_TOKEN_EXPIRE_MINUTES`, `QCT_MAX_UPLOAD_MB`
   - `QCT_TRANSPORT_*` si se quieren umbrales distintos del default
   - SMTP, `DATABASE_URL`, APIs y `NEXT_PUBLIC_*` de build
5. **Publicar fuera de las ventanas de ETL** — ver horarios en [`docs/modules/ETLScheduler.md`](docs/modules/ETLScheduler.md). Evitar en especial:
   - lote Finances de madrugada (**06:00–06:35 UTC**),
   - franja de orders Mintsoft (**11:00–23:00 UTC**),
   - slots Bigin (**06:30 / 10:00 / 18:30 / 23:30 UTC**).
6. **Recargar el proxy** — el contenedor `nginx` (fuera de este compose, puertos 80/443) guarda la IP interna de `api` y `web` al arrancar. Si se recrean (`docker compose up -d api …`), cambian de IP y nginx responde **502** hasta recargarlo:

   ```bash
   docker exec nginx nginx -t && docker exec nginx nginx -s reload
   ```

   Arreglo permanente (IT, en la configuración de nginx): `resolver 127.0.0.11 valid=10s;` y `proxy_pass` con variable (`set $api http://api:8000;`) para que resuelva el nombre en cada petición.
7. **Pruebas después de publicar**
   - Login con 2FA (correo real).
   - Tableros por módulo (Finances, Commercial, Warehouse/KPI, Transport, Rates).
   - Cotización pública (formulario cliente).
   - Envío de correo (2FA o prueba SMTP).
   - Confirmar que el **siguiente ETL** programado corre bien (Estado ETL).

### Advertencia al volver atrás (cotizaciones)

La API, al arrancar, ejecuta de nuevo scripts de cotizaciones, entre ellos `scripts/100_public_freight_quotes_drayage_price_pending.sql` y `scripts/116_public_freight_quotes_client_submission.sql` (ver [`docs/modules/Quotes.md`](docs/modules/Quotes.md)). **Volver a una versión anterior de la API puede fallar** si ya existen solicitudes de Drayage creadas con la regla nueva: el script 100 viejo intentaría un `UPDATE` incompatible. Antes de un rollback a esa versión, hay que alinear también el script 100.

---

## Desarrollo local

```bash
pip install -r requirements.txt
pip install -r api/requirements.txt
# Producción / Docker: hashes en *.lock (QCT-2026-15). Regenerar:
#   docker run --rm -v "${PWD}:/app" -w /app python:3.11-slim-bookworm \
#     bash -c "pip install -q pip-tools && python scripts/generate_pip_hashes.py"
cp .env.example .env
# Completar .env con DATABASE_URL, BASE_URL/API_KEY, etc.
cd web && npm install
.\scripts\dev-enterprise.ps1
```

Para **probar login 2FA** localmente (con Mailpit, SMTP corporativo o modo dev):

```powershell
# Opción A: Mailpit en Docker (recomendado)
docker run -d --name mailpit -p 8025:8025 -p 1025:1025 axllent/mailpit

$env:QCT_AUTH_DISABLED="false"
$env:SMTP_HOST="localhost"
$env:SMTP_PORT="1025"
$env:SMTP_USE_TLS="false"
$env:SMTP_USE_SSL="false"
$env:SMTP_FROM="noreply@quickcontroltower.local"
uvicorn api.app.main:app --reload --port 8000
# Web: cd web && npm run dev → http://localhost:3000
# Tras iniciar sesión, abrir http://localhost:8025 para ver el código 2FA

# Opción B: sin SMTP (solo desarrollo)
# $env:QCT_AUTH_DEV_SHOW_CODE="true"
```

---

## Solución de problemas

| Síntoma | Causa probable |
|---------|----------------|
| Pide login / error de auth | Esperado en producción (`QCT_AUTH_DISABLED=false`). Si no debería pedir login solo en **dev local**, poner `QCT_AUTH_DISABLED=true` |
| No se puede completar el login | Faltan filas en `app_users`, SMTP mal configurado, o `QCT_JWT_SECRET` inválido |
| Login falla tras contraseña | SMTP no configurado (o activar solo en dev `QCT_AUTH_DEV_SHOW_CODE`) |
| Dashboard visible sin login en producción | `QCT_AUTH_DISABLED=true` por error; corregir a `false` y reiniciar API |
| Usuarios ven dashboards vacíos | ETL no ejecutado o `DATABASE_URL` incorrecta |
| KPIs PG vacíos | ETL Mintsoft no ejecutado |
| Error al abrir Rates / Inventory online | `DATABASE_URL` incorrecta o DDL no aplicado |
| Modo API falla | `BASE_URL` / `API_KEY` incorrectos o firewall |
| EasyPost falla | `EASYPOST_API_KEY` o cuenta FedEx no validada |

Documentación técnica ampliada: carpeta `docs/`.
