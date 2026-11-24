# Quick Control Tower — Documentación técnica

Índice maestro. Para onboarding, seguir el orden **Getting started → Architecture → Reference → Modules**.

**Raíz del repositorio:** ejecutar comandos desde `Quick_Control_Tower`.  
**Despliegue / IT:** [DEPLOY.md](../DEPLOY.md).

---

## Getting started

| Documento | Contenido |
|-----------|-----------|
| [getting-started/overview.md](getting-started/overview.md) | Qué hace el sistema, flujo de negocio principal |

## Architecture

| Documento | Contenido |
|-----------|-----------|
| [architecture/target-architecture.md](architecture/target-architecture.md) | **Arquitectura objetivo obligatoria**: módulos, patrones, base de datos, infraestructura y migración |
| [architecture/overview.md](architecture/overview.md) | Capas técnicas actuales: Next.js, FastAPI, `services/`, ETL |
| [architecture/c4/README.md](architecture/c4/README.md) | **Modelo C4** (Context → Containers → Components → Code) |

## Reference

| Documento | Contenido |
|-----------|-----------|
| [reference/database-backend.md](reference/database-backend.md) | Tablas, PK, columnas, diccionario |
| [reference/etl-bigin-backend.md](reference/etl-bigin-backend.md) | Pipelines Bigin → PostgreSQL |
| [reference/platform-web-ui.md](reference/platform-web-ui.md) | Rutas Next.js, módulos, autenticación |
| [reference/external-apis-backend.md](reference/external-apis-backend.md) | Bigin, Mintsoft, EasyPost, secrets, `.env` |
| [reference/python-modules-backend.md](reference/python-modules-backend.md) | Ficha por archivo Python en `services/` |
| [reference/internal-relationships-ui-api-backend.md](reference/internal-relationships-ui-api-backend.md) | Trazas UI → API → servicio → tabla |

## Operations

| Documento | Contenido |
|-----------|-----------|
| [operations/critical-rules-backend.md](operations/critical-rules-backend.md) | Upsert, congelación, errores, retries |
| [operations/maintenance-api-backend.md](operations/maintenance-api-backend.md) | Cambios de API, BD, nuevos módulos, despliegue |
| [modules/ETLScheduler.md](modules/ETLScheduler.md) | Jobs ETL activos/inactivos, horarios UTC vs Colombia |

## Diagrams

| Documento | Contenido |
|-----------|-----------|
| [diagrams/mermaid.md](diagrams/mermaid.md) | Flujos ETL, sync, OAuth |

## Modules (guías detalladas)

| Módulo | Documento | Ruta UI |
|--------|-----------|---------|
| Landing | [modules/Landing.md](modules/Landing.md) | `/` |
| Quotes | [modules/Quotes.md](modules/Quotes.md) | `/quotes` |
| Setup password | [modules/SetupPassword.md](modules/SetupPassword.md) | `/auth/setup-password` |
| Home | [modules/Home.md](modules/Home.md) | `/platform` |
| Inbound | [modules/Inbound.md](modules/Inbound.md) | `/platform/customer-kpi/inbound` |
| Outbound | [modules/Outbound.md](modules/Outbound.md) | `/platform/customer-kpi/outbound` |
| Customer KPI Settings | [modules/CustomerKpiSettings.md](modules/CustomerKpiSettings.md) | `/platform/customer-kpi/settings` |
| Warehouse | [modules/Warehouse.md](modules/Warehouse.md) | `/platform/operational-overview` |
| Finances | [modules/Finances.md](modules/Finances.md) | `/platform/finances/dashboard` |
| Commercial | [modules/Commercial.md](modules/Commercial.md) | `/platform/commercial/dashboard` |
| Transport | [modules/Transport.md](modules/Transport.md) | `/platform/brokerage/dashboard` |
| Rates EasyPost | [modules/RatesEasypost.md](modules/RatesEasypost.md) | `/platform/rates` |
| Users | [modules/Users.md](modules/Users.md) | `/platform/settings/users` |
| ETL Scheduler | [modules/ETLScheduler.md](modules/ETLScheduler.md) | contenedor `scheduler` |

Índice de módulos: [modules/README.md](modules/README.md).

## Platform (patrones transversales)

| Documento | Contenido |
|-----------|-----------|
| [platform/kpi-performance-phases-ui-backend.md](platform/kpi-performance-phases-ui-backend.md) | Roadmap rendimiento KPI Inbound/Outbound |
| [platform/kpi-enterprise-phase1-ui-backend.md](platform/kpi-enterprise-phase1-ui-backend.md) | MV, ECharts, tabs, ChartCard |
| [platform/kpi-enterprise-phase2-ui.md](platform/kpi-enterprise-phase2-ui.md) | Skeletons, SWR, refresh zona, PNG |
| [platform/dashboard-snapshots-api-backend.md](platform/dashboard-snapshots-api-backend.md) | Capa de snapshots JSON en PostgreSQL |
| [platform/enterprise-module-standards-ui-api.md](platform/enterprise-module-standards-ui-api.md) | Estándar para nuevos módulos Next.js + FastAPI |
| [platform/page-ui.md](platform/page-ui.md) | Títulos de sección, charts, alertas, tipografía (reutilizable) |
| [platform/cards-ui.md](platform/cards-ui.md) | KPI / metric cards (tecnología, hover, colores, fuentes) |
| [platform/graphs-ui.md](platform/graphs-ui.md) | Gráficos ECharts (tipos, colores, títulos, PNG) |
| [platform/tables-ui.md](platform/tables-ui.md) | Tablas AG Grid (Finances / Transport) |

---

## Alcance rápido por área

| Área | Tablas principales | Docs clave |
|------|-------------------|------------|
| Inbound KPIs | `mintsoft_asn_analytics` | [inbound](modules/Inbound.md), [database](reference/database-backend.md) |
| Outbound KPIs | `mintsoft_orders_analytics` | [outbound](modules/Outbound.md), [database](reference/database-backend.md) |
| Finances | `quickbooks`, `primus`, analytics | [Finances](modules/Finances.md), [database](reference/database-backend.md) |
| Commercial | `bigin_deal_analytics` | [commercial](modules/Commercial.md) |
| Rates | `easypost_rates`, `easypost_rate_quotes` | [rates](modules/RatesEasypost.md), [database](reference/database-backend.md) |

Para **tablas y flujos**, usar en conjunto [database](reference/database-backend.md) + [platform-web](reference/platform-web-ui.md) + [internal-relationships](reference/internal-relationships-ui-api-backend.md).
