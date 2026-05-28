# Despliegue — Quick Control Tower

Guía para **IT / plataforma** y checklist de variables. La aplicación es **Streamlit multipágina** con **ETL en proceso separado** (contenedor `scheduler`).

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

### Siempre en producción pública

| Variable | Descripción |
|----------|-------------|
| `QCT_AUTH_USERNAME` | Usuario de acceso a la app |
| `QCT_AUTH_PASSWORD` | Contraseña (usar secret manager del orchestrator) |
| **o** `QCT_AUTH_USERS` | Varios usuarios: `user1:pass1,user2:pass2` |
| ~~`QCT_AUTH_DISABLED`~~ | **No** usar `true` en producción |

### Base de datos (casi todas las páginas)

| Variable | Descripción |
|----------|-------------|
| `DATABASE_URL` | `postgresql+psycopg2://user:pass@host:5432/dbname` |

### Mintsoft WMS (modo API en KPIs + ETL)

| Variable | Descripción |
|----------|-------------|
| `BASE_URL` | URL base de la API (sin barra final) |
| `API_KEY` | Clave `ms-apikey` |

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

docker compose build
docker compose up -d
```

Servicios:

- **app** → http://localhost:8501 (login con `QCT_AUTH_*`)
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

---

## Go-live para IT: publicación y usuarios finales

**Quick Control Tower no queda abierta sin login** cuando se despliega en producción con la configuración prevista. Al abrir la URL, cada persona verá primero la pantalla *Inicio de sesión — Quick Control Tower* (usuario y contraseña). Solo después de validar credenciales podrá usar Home, KPIs, Rates e Inventory. Si alguien entra sin pedir login, revise el entorno: casi siempre `QCT_AUTH_DISABLED=true` está activo por error (variable solo para desarrollo) o se desplegó un `.env` de prueba. Si nadie puede entrar y solo aparece un error rojo sobre autenticación, faltan `QCT_AUTH_USERNAME` y `QCT_AUTH_PASSWORD` (o `QCT_AUTH_USERS`) en el secret manager / variables del contenedor — la app **bloquea el acceso**, no lo deja público.

Antes de comunicar la URL al negocio, IT debe: (1) definir usuarios en secrets y confirmar `QCT_AUTH_DISABLED=false`; (2) publicar la app detrás de **HTTPS**; (3) completar `DATABASE_URL` y el **ETL inicial** para que los dashboards no salgan vacíos; (4) entregar a cada usuario (o equipo) su **URL**, **usuario** y **contraseña** por canal seguro — no por email masivo sin cifrar si los datos son sensibles. Los usuarios pueden cerrar sesión desde el sidebar (*Cerrar sesión*). La sesión es por navegador: al cerrar la pestaña o tras inactividad puede volver a pedirse login (comportamiento normal de Streamlit). Este login **no es SSO** (Azure AD / Google); es control de acceso a la aplicación. Para SSO corporativo, planificar reverse proxy con OIDC delante del servicio en una fase posterior.

### Checklist rápido antes de abrir la URL

| Paso | Verificación |
|------|----------------|
| 1 | `QCT_AUTH_USERNAME` + `QCT_AUTH_PASSWORD` definidos (o `QCT_AUTH_USERS`) |
| 2 | `QCT_AUTH_DISABLED` **no** está en `true` |
| 3 | Prueba manual: abrir URL en ventana privada → debe aparecer login, no el dashboard |
| 4 | HTTPS activo en el dominio público |
| 5 | ETL Mintsoft (y Bigin si aplica) ejecutado al menos una vez |
| 6 | Comunicación a usuarios: URL + credenciales + contacto de soporte IT |

---

## Autenticación y exposición pública

La app incluye **login por formulario** (`utils/auth.py`, llamado en `Home.py` y en cada archivo de `pages/`). Sin usuarios configurados, la app **no muestra** el contenido (solo mensaje de error y se detiene con `st.stop()`).

Recomendaciones adicionales para URL pública:

1. **HTTPS** obligatorio (nginx, Traefik, Application Gateway, etc.)
2. Contraseñas fuertes solo en secret manager
3. Valorar **VPN** o IP allowlist si los datos son sensibles
4. No depender solo de “seguridad por oscuridad” de la URL

`st.login` / SSO corporativo se puede añadir después vía reverse proxy (OAuth2/OIDC) delante del servicio.

---

## Desarrollo local

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Completar secrets + .env con BASE_URL/API_KEY si se usa modo API

# Solo desarrollo: desactivar login
set QCT_AUTH_DISABLED=true   # Windows
export QCT_AUTH_DISABLED=true  # Linux/macOS

streamlit run Home.py
```

En **desarrollo local**, `.streamlit/config.toml` usa `headless=false` (abre el navegador). En **Docker**, el `Dockerfile` fuerza `headless=true` y `0.0.0.0` independientemente del TOML.

---

## Solución de problemas

| Síntoma | Causa probable |
|---------|----------------|
| Pantalla de login sin fin / error de auth | Faltan `QCT_AUTH_USERNAME` / `QCT_AUTH_PASSWORD` |
| Cualquiera entra sin login | `QCT_AUTH_DISABLED=true` en producción — corregir y redesplegar |
| Usuarios ven dashboards vacíos | ETL no ejecutado o `DATABASE_URL` incorrecta |
| KPIs PG vacíos | ETL Mintsoft no ejecutado |
| Error al abrir Rates / Inventory online | `DATABASE_URL` incorrecta o DDL no aplicado |
| Modo API falla | `BASE_URL` / `API_KEY` incorrectos o firewall |
| EasyPost falla | `EASYPOST_API_KEY` o cuenta FedEx no validada |

Documentación técnica ampliada: carpeta `docs/`.
