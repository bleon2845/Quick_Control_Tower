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
| [architecture/overview.md](architecture/overview.md) | Capas técnicas: Next.js, FastAPI, `services/`, ETL |
| [architecture/c4/README.md](architecture/c4/README.md) | **Modelo C4** (Context → Containers → Components → Code) |

## Reference

| Documento | Contenido |
|-----------|-----------|
| [reference/database.md](reference/database.md) | Tablas, PK, columnas, diccionario |
| [reference/etl-bigin.md](reference/etl-bigin.md) | Pipelines Bigin → PostgreSQL |
| [reference/platform-web.md](reference/platform-web.md) | Rutas Next.js, módulos, autenticación |
| [reference/external-apis.md](reference/external-apis.md) | Bigin, Mintsoft, EasyPost, secrets, `.env` |
| [reference/python-modules.md](reference/python-modules.md) | Ficha por archivo Python en `services/` |
| [reference/internal-relationships.md](reference/internal-relationships.md) | Trazas UI → API → servicio → tabla |

## Operations

| Documento | Contenido |
|-----------|-----------|
| [operations/critical-rules.md](operations/critical-rules.md) | Upsert, congelación, errores, retries |
| [operations/maintenance.md](operations/maintenance.md) | Cambios de API, BD, nuevos módulos, despliegue |

## Diagrams

| Documento | Contenido |
|-----------|-----------|
| [diagrams/mermaid.md](diagrams/mermaid.md) | Flujos ETL, sync, OAuth |

## Modules (guías detalladas)

| Módulo | Documento | Ruta UI |
|--------|-----------|---------|
| Inbound | [modules/inbound.md](modules/inbound.md) | `/platform/customer-kpi/inbound` |
| Outbound | [modules/outbound.md](modules/outbound.md) | `/platform/customer-kpi/outbound` |
| Finances | [modules/finance.md](modules/finance.md) · [lógica de negocio](modules/finance-business.md) | `/platform/finances` |
| Commercial | [modules/commercial.md](modules/commercial.md) | `/platform/commercial` |
| Rates EasyPost | [modules/rates.md](modules/rates.md) | `/platform/rates` |

Índice de módulos: [modules/README.md](modules/README.md).

## Platform (patrones transversales)

| Documento | Contenido |
|-----------|-----------|
| [platform/kpi-performance-phases.md](platform/kpi-performance-phases.md) | Roadmap rendimiento KPI Inbound/Outbound |
| [platform/kpi-enterprise-phase1.md](platform/kpi-enterprise-phase1.md) | MV, ECharts, tabs, ChartCard |
| [platform/kpi-enterprise-phase2.md](platform/kpi-enterprise-phase2.md) | Skeletons, SWR, refresh zona, PNG |
| [platform/dashboard-snapshots.md](platform/dashboard-snapshots.md) | Capa de snapshots JSON en PostgreSQL |
| [platform/enterprise-module-standards.md](platform/enterprise-module-standards.md) | Estándar para nuevos módulos Next.js + FastAPI |

---

## Alcance rápido por área

| Área | Tablas principales | Docs clave |
|------|-------------------|------------|
| Inbound KPIs | `mintsoft_asn_analytics` | [inbound](modules/inbound.md), [database](reference/database.md) |
| Outbound KPIs | `mintsoft_orders_analytics` | [outbound](modules/outbound.md), [database](reference/database.md) |
| Finances | `quickbooks`, `primus`, analytics | [finance](modules/finance.md), [finance-business](modules/finance-business.md) |
| Commercial | `bigin_deal_analytics` | [commercial](modules/commercial.md) |
| Rates | `easypost_rates`, `easypost_rate_quotes` | [rates](modules/rates.md), [database](reference/database.md) |

Para **tablas y flujos**, usar en conjunto [database](reference/database.md) + [platform-web](reference/platform-web.md) + [internal-relationships](reference/internal-relationships.md).
