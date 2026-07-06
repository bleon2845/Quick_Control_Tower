# Objetivo general y flujo de negocio

## Qué hace el sistema

**Quick Control Tower** es una plataforma web interna (**Next.js + FastAPI**) orientada a:

- **Analítica operativa y comercial:** dashboards de KPIs para procesos *inbound* (ASN/recepciones) y *outbound* (órdenes / despachos), con métricas de puntualidad, tiempos de proceso y volúmenes.
- **Datos comerciales CRM (Zoho Bigin):** consulta de *deals* y sincronización opcional hacia PostgreSQL para reporting estable.
- **Tarifas / envíos (EasyPost):** maestra de lanes, cotización inmediata y corridas semanales persistidas en PostgreSQL.
- **Automatización de datos:** ETL Mintsoft (ASN/órdenes), Bigin, EasyPost; dashboards leen tablas analíticas por defecto.

La arquitectura separa **presentación** (`web/`), **API REST** (`api/`) y **lógica de negocio** reutilizable (`services/`).

## Flujo principal de negocio (alto nivel)

1. **Configuración:** credenciales y URLs vía `.env` (y opcionalmente `config/secrets.toml`).
2. **Ingesta:**
   - **On-demand en la plataforma web:** subidas (Finances, Rates), KPIs vía API desde PostgreSQL.
   - **Jobs ETL (scheduler/CLI):** Bigin (`sync_bigin_*`), Mintsoft (`sync_mintsoft_*`), EasyPost semanal (`sync_easypost_weekly_rates`).
3. **Transformación y reglas:** pipelines inbound/outbound, `columns`, `filters`, `asn_analysis` / `out_analysis`.
4. **Presentación:** rutas Next.js en `web/src/app/platform/**` consumen FastAPI (`/api/*`).

```mermaid
flowchart LR
    subgraph config [Configuración]
        SEC[.env / secrets.toml]
    end
    subgraph ingest [Ingesta]
        WEB[Next.js /platform]
        API[FastAPI /api]
        ETL[ETL scheduler]
    end
    subgraph transform [Transformación]
        SVC[services: columns filters analysis]
    end
    subgraph persist [Persistencia opcional]
        PG[(PostgreSQL)]
    end
    SEC --> WEB
    SEC --> API
    SEC --> ETL
    WEB --> API
    API --> SVC
    ETL --> PG
    SVC --> API
    PG --> API
```

## Actores y datos

| Actor | Rol |
|-------|-----|
| Analista / operaciones | Dashboards Inbound/Outbound (PostgreSQL por defecto), filtros por cliente/fecha. |
| Operador almacén | Página Inventory: pistoleo y capturas; opcional persistencia en BD. |
| Comercial | Commercial KPIs (API Bigin) o reporting sobre tablas `bigin_*`. |
| Plataforma / datos | ETL programado: Mintsoft, Bigin, EasyPost; scheduler en `services/etl/scheduler`. |

**Inbound y Outbound** usan por defecto **`mintsoft_*_analytics`** en PostgreSQL (requieren ETL previo). Modo **API** sigue disponible en sidebar. **Inventory online** guarda snapshots y validaciones en `inventory_*`.
