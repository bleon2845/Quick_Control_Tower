# C4 Level 3 — Components

## API (`api/app/`)

```mermaid
flowchart TB
    subgraph api [FastAPI application]
        Main[main.py<br/>CORS + routers]
        AuthRouter[routers/auth.py]
        Deps[dependencies.py<br/>JWT + roles]
        JWT[jwt_service.py]
        Schemas[schemas/auth.py]
    end

    subgraph domain [services/ — dominio compartido]
        AuthStore[app_auth_store.py]
        LoginLog[login_log.py]
        AuthEmail[auth_email.py]
        Database[database.py]
    end

    Main --> AuthRouter
    AuthRouter --> Deps
    AuthRouter --> JWT
    AuthRouter --> Schemas
    AuthRouter --> AuthStore
    AuthRouter --> LoginLog
    AuthRouter --> AuthEmail
    AuthStore --> Database
    LoginLog --> Database
```

### Endpoints de autenticación

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/auth/status` | Estado sesión (cookie JWT) |
| GET | `/api/auth/me` | Perfil completo + dashboards + permisos |
| GET | `/api/dashboards` | Dashboards visibles según rol/cliente |
| POST | `/api/auth/login` | Email + password → pending token + email 2FA |
| POST | `/api/auth/verify` | Código 2FA → JWT cookie |
| POST | `/api/auth/logout` | Cierra sesión + log |
| POST | `/api/auth/forgot-password` | Envía código reset |
| POST | `/api/auth/reset-password` | Actualiza contraseña |
| GET | `/api/auth/login-log` | Últimos logins (solo `company`) |

### Flujo login 2FA

```mermaid
sequenceDiagram
    participant U as Usuario
    participant W as web LoginModal
    participant A as api/auth
    participant S as app_auth_store
    participant M as SMTP
    participant L as login_log

    U->>W: email + password
    W->>A: POST /login
    A->>S: authenticate_password
    S-->>A: user OK
    A->>S: issue_auth_code
    A->>M: send_auth_code_email
    A-->>W: pending_token
    U->>W: código 6 dígitos
    W->>A: POST /verify
    A->>S: verify_auth_code
    A->>S: record_successful_login
    A->>L: login_success
    A-->>W: Set-Cookie JWT + user profile
```

## Frontend (`web/src/`)

```mermaid
flowchart TB
    subgraph web [Next.js App Router]
        Layout[app/layout.tsx]
        Home[app/page.tsx<br/>Landing]
        Dash[app/dashboard/page.tsx]
        Header[components/Header.tsx]
        Login[components/LoginModal.tsx]
        Lang[components/LanguageToggle.tsx]
        I18n[lib/i18n/]
        AuthCtx[lib/auth-context.tsx]
        ApiClient[lib/api.ts]
    end

    Layout --> Header
    Layout --> Home
    Layout --> Dash
    Header --> Login
    Header --> Lang
    Login --> ApiClient
    AuthCtx --> ApiClient
    I18n --> Home
    I18n --> Header
    I18n --> Login
```

### Roles en UI

| `user_type` | Comportamiento frontend |
|-------------|-------------------------|
| `company` | Dashboard con acceso completo (módulos migrados) |
| `client` | Dashboard restringido; solo enlaces Inbound/Outbound filtrados por `client_shortname` |

## Dominio compartido (`services/`)

Los componentes de negocio (KPIs, finanzas, ETL) permanecen en `services/` y serán consumidos por:

- **api** (nuevo) — endpoints REST
- **screens/** (Streamlit) — hasta completar migración
- **scheduler** — jobs batch

No duplicar lógica en `api/app/`; solo orquestación y autorización.

## Scheduler (`services/etl/scheduler/`)

Componente separado del request/response web. Ejecuta syncs sin bloquear la API.

Ver [04-code.md](04-code.md) para tablas SQL y módulos Python concretos.
