# Objetivo general y flujo de negocio

## Qué hace el sistema

**Quick Control Tower** es una plataforma web interna (Streamlit) orientada a:

- **Analítica operativa y comercial:** dashboards de KPIs para procesos *inbound* (ASN/recepciones) y *outbound* (órdenes / despachos), con métricas de puntualidad, tiempos de proceso y volúmenes.
- **Datos comerciales CRM (Zoho Bigin):** consulta de *deals* y sincronización opcional hacia PostgreSQL para reporting estable.
- **Tarifas / envíos (EasyPost):** página dedicada a flujos de cotización cuando está configurada.
- **Automatización de datos:** carga de CSV/Excel, normalización de columnas, validación y unión con APIs externas.

La arquitectura actual prioriza **velocidad de entrega en Streamlit** con lógica de negocio en módulos Python reutilizables (`services/`), dejando preparado el camino hacia un backend desacoplado y más frontends (ver `README.md` raíz).

## Flujo principal de negocio (alto nivel)

1. **Configuración:** credenciales y URLs vía `.streamlit/secrets.toml` y/o variables de entorno (Bigin, PostgreSQL, API WMS, EasyPost, etc.).
2. **Ingesta:**
   - **On-demand en Streamlit:** el usuario sube archivos o pulsa “consultar”; las páginas llaman a `services.api.*` y/o `services.loader`.
   - **Jobs ETL (línea de comandos):** `python -m services.etl.sync_bigin_deals` y `python -m services.etl.sync_bigin_activities` extraen de Bigin y escriben en PostgreSQL.
3. **Transformación y reglas:** `services/transform`, `services/columns`, `services/filters`, `services/asn_analysis`, `services/out_analysis` aplican reglas de columnas, filtros y cálculos de KPIs.
4. **Presentación:** `pages/*.py` + `utils/ui.py` renderizan tablas, gráficos (Plotly) y descargas CSV/Excel.

```mermaid
flowchart LR
    subgraph config [Configuración]
        SEC[secrets.toml / env]
    end
    subgraph ingest [Ingesta]
        UI[Streamlit páginas]
        ETL[ETL Bigin CLI]
    end
    subgraph transform [Transformación]
        SVC[services: columns filters analysis]
    end
    subgraph persist [Persistencia opcional]
        PG[(PostgreSQL)]
    end
    SEC --> UI
    SEC --> ETL
    UI --> SVC
    ETL --> PG
    SVC --> UI
    PG --> UI
```

## Actores y datos

| Actor | Rol |
|-------|-----|
| Analista / operaciones | Usa dashboards Inbound/Outbound, sube plantillas, filtra por cliente/fecha. |
| Comercial | Usa página Bigin Deals o consume datos ya volcados en BD. |
| Plataforma / datos | Programa ETL Bigin contra PostgreSQL para reporting centralizado. |

El flujo **no** obliga a usar PostgreSQL para las páginas KPI de órdenes/ASN: esas rutas viven en memoria (DataFrames) salvo que en el futuro se lean tablas materializadas desde la BD.
