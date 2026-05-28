# Despliegue — Quick Control Tower

Guía para **IT / plataforma** y checklist de variables. La aplicación es **Streamlit multipágina** con **ETL en proceso separado** (contenedor `scheduler`).

**Acceso web (configuración actual del proyecto):** URL **pública** — quien tenga el enlace puede usar las páginas **sin login de aplicación** (`QCT_AUTH_DISABLED=true`). La protección debe venir de **HTTPS**, red corporativa, VPN o controles del reverse proxy si el negocio lo exige.

---

## Arquitectura en producción

| Servicio | Rol | Comando |
|----------|-----|---------|
| **app** | UI web (puerto 8501) | `streamlit run Home.py` |
| **scheduler** | ETL Mintsoft, Bigin, EasyPost | `python -m services.etl.scheduler.scheduler` |
| **PostgreSQL** | Persistencia (gestionada por IT o contenedor `db`) | — |

No ejecutar el scheduler dentro del mismo proceso que Streamlit en producción.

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

### EasyPost (página Rates + job domingo)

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

Alternativa: sección `[bigin]` en `.streamlit/secrets.toml` (ver `secrets.toml.example`).

### ETL opcionales

Ver `docs/06-apis-externas-y-config.md` (`ETL_ORDERS_*`, `BIGIN_ACTIVITY_MODULES`, etc.).

---

## Red y firewall

El servidor/contenedor debe poder salir por **HTTPS** hacia:

- Host de **PostgreSQL** (puerto 5432 o el definido por IT)
- **Mintsoft** (`BASE_URL`)
- **EasyPost** (`api.easypost.com`)
- **Zoho Bigin** (`www.zohoapis.com` / accounts Zoho)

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

- **app** → puerto **8501** (sin pantalla de login si `QCT_AUTH_DISABLED=true`)
- **scheduler** → logs en volumen `logs/` del host si se monta
- **db** → solo para entornos de prueba; en producción usar RDS/PostgreSQL gestionado

### Healthcheck

```bash
docker compose exec app python scripts/healthcheck.py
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
# Opcional:
python -m services.etl.sync_easypost_weekly_rates
```

Luego validar en la UI: Inbound/Outbound en modo **PostgreSQL**.

---

## Publicación en repositorio para IT

**Subir al repo:**

- Código fuente, `Dockerfile`, `docker-compose.yml`, `requirements.txt`, `DEPLOY.md`, `.env.example`, `secrets.toml.example`

**No subir:**

- `.env`, `.streamlit/secrets.toml`, credenciales, dumps de BD

IT suele: construir imagen → registry → desplegar en Kubernetes/VM → inyectar **secrets** como variables de entorno → configurar **TLS** (ingress/reverse proxy) delante de Streamlit.

**Credenciales:** PostgreSQL, Mintsoft, Bigin y EasyPost son las del **entorno actual**; IT las configura en el servidor según `.env.example` (recibir por vault/ticket, no por Git).

---

## Go-live para IT: URL pública sin login

Con la configuración prevista (`QCT_AUTH_DISABLED=true` en `.env` o variables del contenedor), al abrir la URL los usuarios entran **directo** a Home y al menú de páginas (Inbound, Outbound, Commercial, Rates, Inventory). **No** aparece formulario de usuario/contraseña de la aplicación.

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

## Autenticación opcional

El código incluye login opcional en `utils/auth.py` (todas las páginas llaman `require_login()`). Solo aplica si **`QCT_AUTH_DISABLED` no es `true`**.

Para **activar login** en el futuro:

| Variable | Uso |
|----------|-----|
| `QCT_AUTH_DISABLED` | `false` |
| `QCT_AUTH_USERNAME` + `QCT_AUTH_PASSWORD` | Un usuario |
| o `QCT_AUTH_USERS` | `user1:pass1,user2:pass2` |

Sin usuarios configurados y con auth activada, la app muestra error y no carga contenido.

Recomendaciones si se expone en internet **sin** login de app:

1. **HTTPS** obligatorio en el dominio.
2. Valorar **VPN** o allowlist de IP en el balanceador.
3. No depender de que la URL sea “secreta”.

SSO corporativo puede añadirse después vía reverse proxy (OAuth2/OIDC).

---

## Desarrollo local

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Completar secrets + .env con BASE_URL/API_KEY si se usa modo API
```

Por defecto, con `QCT_AUTH_DISABLED=true` en `.env` o `secrets.toml`, no hace falta login local.

Para **probar el formulario de login** localmente:

```powershell
$env:QCT_AUTH_DISABLED="false"
$env:QCT_AUTH_USERNAME="admin"
$env:QCT_AUTH_PASSWORD="tu_clave"
streamlit run Home.py
```

En **desarrollo local**, `.streamlit/config.toml` usa `headless=false` (abre el navegador). En **Docker**, el `Dockerfile` fuerza `headless=true` y `0.0.0.0`.

---

## Solución de problemas

| Síntoma | Causa probable |
|---------|----------------|
| Pide login / error de auth | `QCT_AUTH_DISABLED` no está en `true`, o faltan `QCT_AUTH_*` con auth activada |
| Pantalla roja “no hay usuarios configurados” | `QCT_AUTH_DISABLED=false` sin definir `QCT_AUTH_USERNAME`/`PASSWORD` → poner `QCT_AUTH_DISABLED=true` o configurar usuarios |
| Usuarios ven dashboards vacíos | ETL no ejecutado o `DATABASE_URL` incorrecta |
| KPIs PG vacíos | ETL Mintsoft no ejecutado |
| Error al abrir Rates / Inventory online | `DATABASE_URL` incorrecta o DDL no aplicado |
| Modo API falla | `BASE_URL` / `API_KEY` incorrectos o firewall |
| EasyPost falla | `EASYPOST_API_KEY` o cuenta FedEx no validada |

Documentación técnica ampliada: carpeta `docs/`.
