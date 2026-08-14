# C4 Level 4 — Code

Referencia de código y esquema de datos para implementación y mantenimiento.

## Estructura del repositorio

```
Quick_Control_Tower/
├── api/                    # Backend FastAPI
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── dependencies.py
│       ├── routers/auth.py
│       ├── schemas/auth.py
│       └── services/jwt_service.py
├── web/                    # Frontend Next.js
│   ├── Dockerfile
│   ├── package.json
│   └── src/
│       ├── app/              # App Router pages
│       ├── components/
│       └── lib/              # api client, i18n, auth context
├── services/               # Dominio compartido (Python)
│   ├── app_auth_store.py
│   ├── login_log.py
│   ├── auth_email.py
│   ├── database.py
│   └── etl/ ...
├── scripts/
│   ├── 042_app_auth.sql
│   └── 043_app_auth_login_log.sql
└── docs/architecture/c4/
```

## Esquema PostgreSQL — autenticación

### `app_users` (`scripts/042_app_auth.sql`)

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `id` | serial PK | Identificador |
| `email` | text UNIQUE | Login (normalizado lower) |
| `password_hash` | text | bcrypt rounds=12 |
| `user_type` | text | `company` \| `client` |
| `client_shortname` | text | Obligatorio si `client`; NULL si `company` |
| `is_active` | boolean | Desactivar sin borrar |
| `failed_login_count` | integer | Intentos fallidos |
| `locked_until` | timestamptz | Bloqueo temporal |
| `last_login_at` | timestamptz | Último login exitoso |

### `app_auth_codes`

Códigos one-time hasheados (SHA-256) para `login_2fa` (10 min), `password_reset` (15 min) e `invite` (24 h). El propósito `invite` se usa al crear usuarios desde administración.

### `app_login_log` (`scripts/043_app_auth_login_log.sql`)

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `user_id` | FK → app_users | Nullable si usuario eliminado |
| `email` | text | Denormalizado para auditoría |
| `event_type` | text | `login_success`, `login_failed_password`, `login_failed_2fa`, `logout`, `password_reset`, `password_setup` |
| `ip_address` | inet | IP del cliente |
| `user_agent` | text | Navegador |
| `metadata` | jsonb | Detalle (ej. razón error) |
| `created_at` | timestamptz | Timestamp evento |

**Consulta admin — últimos logins:**

```sql
SELECT l.email, l.created_at, l.ip_address, u.user_type, u.client_shortname
FROM app_login_log l
LEFT JOIN app_users u ON u.id = l.user_id
WHERE l.event_type = 'login_success'
ORDER BY l.created_at DESC
LIMIT 50;
```

API equivalente: `GET /api/auth/login-log` (requiere usuario `company`).

### `app_profiles`, `app_dashboards`, `app_client_dashboards` (`scripts/044_app_profiles_dashboards.sql`)

- **Perfiles** (`company_admin`, `company_analyst`, `company_viewer`, `client_viewer`) con permisos JSON.
- **Dashboards** catalogados (Inbound/Outbound KPIs, Mintsoft, Primus, QuickBooks, Bigin).
- **Client dashboards** vincula `client_shortname` → dashboards visibles para usuarios `client`.

Servicio Python: `services/profile_dashboard.py` — `build_auth_user_payload()`, `get_dashboards_for_user()`.

## Módulos Python clave

### `services/app_auth_store.py`

| Función | Uso |
|---------|-----|
| `ensure_app_auth_schema()` | Aplica 042 + 043 + 044 + 054 + 066 |
| `authenticate_password()` | Valida credenciales + lockout |
| `issue_auth_code()` | Genera código 6 dígitos |
| `verify_auth_code()` | Valida código con TTL e intentos |
| `record_successful_login()` | Reset lockout + `last_login_at` |

### `services/login_log.py`

| Función | Uso |
|---------|-----|
| `record_login_event()` | Inserta fila en `app_login_log` |
| `list_recent_logins()` | Reporte admin |

### `api/app/services/jwt_service.py`

| Token | `type` claim | TTL |
|-------|--------------|-----|
| Pending 2FA | `pending` | 10 min |
| Access session | `access` | 480 min (configurable) |

## Crear usuarios

El flujo productivo es desde `/platform/settings/users`:

1. El administrador crea el usuario (nombre, correo, perfil, cliente si aplica).
2. El sistema genera un código de acceso (`invite`, 24 h) y lo envía por correo.
3. El usuario abre `/auth/setup-password` (enlace del correo o desde el login), ingresa correo + código y define su contraseña.
4. Luego inicia sesión con esa contraseña y el código 2FA enviado por email.

`QCT_PUBLIC_APP_URL` debe apuntar a la URL pública de la web para incluir el enlace en el correo.

Alternativa de bootstrap (SQL, con contraseña conocida):

```bash
python scripts/create_app_user.py \
  --email analista@empresa.com \
  --password 'ContraseñaSegura123' \
  --user-type company

python scripts/create_app_user.py \
  --email cliente@marca.com \
  --password 'ContraseñaSegura123' \
  --user-type client \
  --client-shortname LANDERS
```

Ejecutar el SQL generado contra PostgreSQL después de `ensure_app_auth_schema`.

## Desarrollo local

```bash
# Terminal 1 — API
pip install -r api/requirements.txt
set DATABASE_URL=postgresql+psycopg2://...
set QCT_JWT_SECRET=<openssl rand -hex 32>
set QCT_AUTH_DEV_SHOW_CODE=true
uvicorn api.app.main:app --reload --port 8000

# Terminal 2 — Web
cd web && npm install && npm run dev
```

## Tests relacionados

- `tests/test_auth_email.py` — SMTP helpers e invitación
- `tests/test_app_auth_store.py` — hash y TTL de códigos
- `tests/test_admin_users.py` — validación de perfiles y reenvío de invitación
- `tests/test_login_log.py` — audit log (si BD de prueba disponible)

## Convenciones

1. **Nunca** duplicar reglas de KPI/finanzas en `api/`; importar desde `services/`.
2. Eventos de auth siempre pasan por `record_login_event` en el router.
3. Clientes externos: validar `client_shortname` en cada endpoint de datos (fase KPI).
