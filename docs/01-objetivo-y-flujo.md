# Objetivo general y flujo de negocio

## Qué hace el sistema

**Quick Control Tower** es una plataforma web interna (Streamlit) orientada a:

- **Analítica operativa y comercial:** dashboards de KPIs para procesos *inbound* (ASN/recepciones) y *outbound* (órdenes / despachos), con métricas de puntualidad, tiempos de proceso y volúmenes.
- **Datos comerciales CRM (Zoho Bigin):** consulta de *deals* y sincronización opcional hacia PostgreSQL para reporting estable.
- **Tarifas / envíos (EasyPost):** maestra de lanes, cotización inmediata y corridas semanales persistidas en PostgreSQL.
- **Inventario por pistoleo:** validación ubicación → SKU contra un archivo maestro; modo offline (solo sesión) u online (PostgreSQL).
- **Automatización de datos:** ETL Mintsoft (ASN/órdenes), Bigin, EasyPost; dashboards leen tablas analíticas por defecto.

La arquitectura actual prioriza **velocidad de entrega en Streamlit** con lógica de negocio en módulos Python reutilizables (`services/`), dejando preparado el camino hacia un backend desacoplado y más frontends (ver `README.md` raíz).

## Flujo principal de negocio (alto nivel)

1. **Configuración:** credenciales y URLs vía `.streamlit/secrets.toml` y/o variables de entorno (Bigin, PostgreSQL, API WMS, EasyPost, etc.).
2. **Ingesta:**
   - **On-demand en Streamlit:** subida de archivos, pistoleo Inventory, consulta Bigin live, KPIs desde PostgreSQL o API.
   - **Jobs ETL (CLI):** Bigin (`sync_bigin_*`), Mintsoft (`sync_mintsoft_*`), EasyPost semanal (`sync_easypost_weekly_rates`).
3. **Transformación y reglas:** pipelines inbound/outbound, `columns`, `filters`, `asn_analysis` / `out_analysis`; Inventory usa `inventory_lookup` para match de escaneos.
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
| Analista / operaciones | Dashboards Inbound/Outbound (PostgreSQL por defecto), filtros por cliente/fecha. |
| Operador almacén | Página Inventory: pistoleo y capturas; opcional persistencia en BD. |
| Comercial | Commercial KPIs (API Bigin) o reporting sobre tablas `bigin_*`. |
| Plataforma / datos | ETL programado: Mintsoft, Bigin, EasyPost; scheduler en `services/etl/scheduler`. |

**Inbound y Outbound** usan por defecto **`mintsoft_*_analytics`** en PostgreSQL (requieren ETL previo). Modo **API** sigue disponible en sidebar. **Inventory online** guarda snapshots y validaciones en `inventory_*`.
