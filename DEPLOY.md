# Despliegue — Quick Control Tower

Guía para **IT / plataforma** y checklist de variables. La aplicación es **Next.js + FastAPI** con **ETL en proceso separado** (contenedor `scheduler`).

**Acceso web:** URL de la plataforma Next.js (`web`, puerto 3000). Login con **2FA por email** vía API (`QCT_AUTH_DISABLED=false` en producción recomendado).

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

### Acceso a la aplicación (sin login)

| Variable | Valor en producción (actual) |
|----------|------------------------------|
| `QCT_AUTH_DISABLED` | **`true`** — acceso abierto con la URL |
| `QCT_AUTH_USERNAME` / `QCT_AUTH_PASSWORD` | **No requeridos** si `QCT_AUTH_DISABLED=true` |
| `QCT_AUTH_USERS` | **No requerido** |

Si en el futuro se requiere login en la app, poner `QCT_AUTH_DISABLED=false` y definir `QCT_AUTH_USERNAME` + `QCT_AUTH_PASSWORD` (o `QCT_AUTH_USERS`). Ver sección [Autenticación opcional](#autenticación-opcional).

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

### Límites de subida (API)

| Variable | Default | Uso |
|----------|---------|-----|
| `QCT_MAX_UPLOAD_MB` | `25` | Tope para Finance `/uploads/*` y Rates master/quote (1–100). Middleware + lectura por chunks; HTTP 413 si se excede. |

### Cookies de sesión (API)

| Variable | Default | Uso |
|----------|---------|-----|
| *(ninguna)* | Secure **on** | Cookie `__Host-qct_access_token` (Secure, Path=/, sin Domain). En HTTP local (`QCT_COOKIE_INSECURE_DEV`) se usa `qct_access_token`. |
| `QCT_COOKIE_INSECURE_DEV` | unset | `true` solo en HTTP local (dev). Nunca en producción. |
| `QCT_COOKIE_SECURE` | *(opcional)* | Override explícito si hace falta; el default ya es seguro. |
| `QCT_COOKIE_NAME` | *(auto)* | Override del nombre; por defecto `__Host-…` si Secure. |
| `QCT_ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | TTL del JWT de acceso (5–1440). |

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
# Confirmar: QCT_AUTH_DISABLED=true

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

## Go-live para IT: URL pública sin login

Con la configuración prevista, al abrir la URL los usuarios acceden a **http://host:3000/platform** (login según `QCT_AUTH_DISABLED`).

Antes de comunicar la URL al negocio, IT debe:

1. Confirmar **`QCT_AUTH_DISABLED=true`** (valor por defecto en `docker-compose.yml` y `.env.example`).
2. Configurar **`DATABASE_URL`** y APIs (Mintsoft, Bigin, EasyPost) — mismas que el entorno actual salvo que IT provisione otra BD.
3. Publicar detrás de **HTTPS** si la URL es accesible desde internet.
4. Ejecutar el **ETL inicial** para que los dashboards no salgan vacíos.
5. Comunicar solo la **URL** a los usuarios (no hay credenciales de app que repartir).

### Checklist rápido antes de abrir la URL

| Paso | Verificación |
|------|----------------|
| 1 | `QCT_AUTH_DISABLED=true` en el entorno de despliegue |
| 2 | `DATABASE_URL` y APIs configuradas (mismas credenciales acordadas con negocio) |
| 3 | Prueba en ventana privada: abrir URL → **debe verse el dashboard**, no login |
| 4 | HTTPS activo si la URL es pública en internet |
| 5 | ETL Mintsoft (y Bigin si aplica) ejecutado al menos una vez |
| 6 | Comunicar URL a usuarios + contacto de soporte IT |

### Riesgo de acceso abierto

Cualquier persona con el enlace puede ver KPIs y datos mostrados en la app. Si el negocio requiere restricción, usar VPN/IP allowlist en el proxy o activar login (sección siguiente).

---

## Autenticación (login + 2FA por email)

Todas las páginas llaman `require_login()`. Con **`QCT_AUTH_DISABLED=true`** (default) no hay pantalla de login.

### Modo recomendado: `database` + 2FA

| Variable | Uso |
|----------|-----|
| `QCT_AUTH_DISABLED` | `false` |
| `QCT_AUTH_MODE` | `database` (si hay `DATABASE_URL`, es el default) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USE_TLS`, `SMTP_USE_SSL` | Envío de códigos 2FA y recuperación de contraseña |
| `SMTP_FROM` | Remitente mostrado en el correo |
| `SMTP_USER`, `SMTP_PASSWORD` | Solo si el servidor SMTP lo exige (no necesario con Mailpit por defecto) |
| `MAILPIT_SMTP_PORT`, `MAILPIT_UI_PORT` | Puertos expuestos del contenedor Mailpit en `docker-compose.yml` |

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

### Modo legacy (sin 2FA)

| Variable | Uso |
|----------|-----|
| `QCT_AUTH_MODE` | `env` |
| `QCT_AUTH_USERNAME` + `QCT_AUTH_PASSWORD` | Un usuario |
| o `QCT_AUTH_USERS` | `user1:pass1,user2:pass2` |

Sin usuarios configurados y con auth activada, la app muestra error y no carga contenido.

### Checklist login 2FA en producción

| Paso | Verificación |
|------|----------------|
| 1 | `QCT_AUTH_DISABLED=false`, `QCT_AUTH_MODE=database` |
| 2 | `SMTP_*` configurado (Mailpit en compose o SMTP corporativo); prueba con `scripts/test_smtp.py` |
| 3 | Usuarios creados en `app_users` (`create_app_user.py`) |
| 4 | `DATABASE_URL` apunta a la base correcta (p. ej. `usa_operation`) |
| 5 | HTTPS en el dominio público |

Recomendaciones si se expone en internet **sin** login de app:

1. **HTTPS** obligatorio en el dominio.
2. Valorar **VPN** o allowlist de IP en el balanceador.
3. No depender de que la URL sea “secreta”.

SSO corporativo puede añadirse después vía reverse proxy (OAuth2/OIDC).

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
$env:QCT_AUTH_MODE="database"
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
| Pide login / error de auth | `QCT_AUTH_DISABLED` no está en `true`, o faltan usuarios/SMTP con auth activada |
| Pantalla roja “no hay usuarios configurados” | `QCT_AUTH_DISABLED=false` en modo `env` sin `QCT_AUTH_*`, o modo `database` sin filas en `app_users` |
| Login falla tras contraseña | SMTP no configurado (o activar solo en dev `QCT_AUTH_DEV_SHOW_CODE`) |
| Usuarios ven dashboards vacíos | ETL no ejecutado o `DATABASE_URL` incorrecta |
| KPIs PG vacíos | ETL Mintsoft no ejecutado |
| Error al abrir Rates / Inventory online | `DATABASE_URL` incorrecta o DDL no aplicado |
| Modo API falla | `BASE_URL` / `API_KEY` incorrectos o firewall |
| EasyPost falla | `EASYPOST_API_KEY` o cuenta FedEx no validada |

Documentación técnica ampliada: carpeta `docs/`.
