# Arquitectura C4 — Quick Control Tower

Documentación de arquitectura en cuatro niveles ([C4 model](https://c4model.com/)). Leer en orden para onboarding de nuevos desarrolladores.

| Nivel | Documento | Audiencia |
|-------|-----------|-----------|
| **1 — Context** | [01-context.md](01-context.md) | Negocio, IT, stakeholders |
| **2 — Containers** | [02-containers.md](02-containers.md) | Arquitectos, DevOps, leads |
| **3 — Components** | [03-components.md](03-components.md) | Desarrolladores backend/frontend |
| **4 — Code** | [04-code.md](04-code.md) | Desarrolladores que implementan features |

## Resumen ejecutivo

Quick Control Tower es una **plataforma desacoplada**:

- **Frontend** (`web/`): Next.js — landing empresarial, i18n EN/ES, login 2FA, dashboards por rol.
- **Backend API** (`api/`): FastAPI — autenticación JWT, reutiliza `services/` (dominio + ETL).
- **PostgreSQL**: usuarios, códigos 2FA, audit log de login, analytics operativos/financieros.
- **Scheduler**: jobs ETL (Mintsoft, Bigin, EasyPost, BI Smart).

## Diagrama de contenedores (vista rápida)

```mermaid
flowchart TB
    User[Usuario interno / cliente externo]
    Web[web — Next.js :3000]
    API[api — FastAPI :8000]
    PG[(PostgreSQL)]
    SMTP[SMTP / Mailpit]
    ETL[scheduler — ETL]
    Ext[APIs externas Mintsoft Bigin EasyPost]

    User --> Web
    Web --> API
    API --> PG
    API --> SMTP
    ETL --> PG
    ETL --> Ext
    API --> Ext
```

## Relación con documentación existente

| Tema | Doc |
|------|-----|
| Flujo ETL | [overview.md](../overview.md), [02-containers.md](02-containers.md) |
| Tablas BD | [database-backend.md](../../reference/database-backend.md), [04-code.md](04-code.md) § Auth |
| UI / rutas | [platform-web-ui.md](../../reference/platform-web-ui.md) |
| Commercial KPIs | [Commercial.md](../../modules/Commercial.md) |
| Rates EasyPost | [RatesEasypost.md](../../modules/RatesEasypost.md) |
