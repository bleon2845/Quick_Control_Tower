# C4 Level 2 — Containers

## Contenedores de despliegue

```mermaid
flowchart TB
    subgraph browser [Cliente]
        Browser[Navegador web]
    end

    subgraph docker [Docker Compose / producción]
        Web[web<br/>Next.js 15<br/>Puerto 3000]
        API[api<br/>FastAPI<br/>Puerto 8000]
        SCH[scheduler<br/>APScheduler ETL]
        DB[(db<br/>PostgreSQL 16)]
        Redis[(redis)]
        MP[mailpit<br/>SMTP dev]
    end

    subgraph external [Externos]
        APIs[Mintsoft / Bigin / EasyPost]
        BIDB[(BI Smart DB)]
    end

    Browser --> Web
    Web -->|REST + cookies JWT| API
    API --> DB
    API --> Redis
    API --> MP
    SCH --> DB
    SCH --> APIs
    SCH --> BIDB
```

## Descripción por contenedor

| Contenedor | Tecnología | Responsabilidad |
|------------|------------|-----------------|
| **web** | Next.js, React, Tailwind | UI empresarial, i18n EN/ES, login, módulos `/platform/*` |
| **api** | FastAPI, Uvicorn | REST `/api/*`, JWT httpOnly, orquesta `services/` |
| **scheduler** | Python APScheduler | ETL programado (Mintsoft, Bigin, EasyPost, BI Smart) |
| **db** | PostgreSQL | Persistencia única: analytics + `app_users` + `app_login_log` |
| **mailpit** | Mailpit (dev) | Captura emails 2FA en desarrollo |

## Comunicación

| Origen | Destino | Protocolo | Datos |
|--------|---------|-----------|-------|
| web | api | HTTPS REST JSON | Login, verify 2FA, perfil usuario |
| api | db | SQLAlchemy / psycopg2 | Usuarios, códigos, login log |
| api | SMTP | SMTP | Códigos 2FA y reset password |
| scheduler | db | SQL batch | Tablas analytics |
| web | api | `credentials: include` | Cookie `qct_access_token` |

## Variables de entorno clave

| Variable | Contenedor | Uso |
|----------|------------|-----|
| `DATABASE_URL` | api, scheduler | Conexión PostgreSQL |
| `QCT_JWT_SECRET` | api | Firma tokens JWT |
| `QCT_CORS_ORIGINS` | api | Orígenes permitidos del frontend |
| `QCT_CORS_LAN_DEV` | api | Dev: regex CORS para LAN (`192.168`/`10.x`); nunca en prod |
| `QCT_MAX_UPLOAD_MB` | api | Tope de subidas Finance/Rates (default 25) |
| `NEXT_PUBLIC_API_URL` | web (build) | URL pública del API |
| `SMTP_*` | api | Envío códigos 2FA |
| `QCT_AUTH_DEV_SHOW_CODE` | api | Dev: mostrar código en respuesta JSON |

Ver [03-components.md](03-components.md) para detalle interno de `api` y `web`.
