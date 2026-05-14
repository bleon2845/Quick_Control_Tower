# Arquitectura

## Vista de capas

```mermaid
flowchart TB
    subgraph presentation [Presentación]
        ST[Streamlit Home.py + pages]
        UI[utils/ui.py formatters]
    end
    subgraph application [Aplicación / dominio]
        LOADER[services/loader.py]
        COL[services/columns.py]
        FIL[services/filters.py]
        ASN_A[services/asn_analysis.py]
        OUT_A[services/out_analysis.py]
    end
    subgraph integration [Integración]
        API_B[services/api/bigin_*.py]
        API_W[services/api/orders_list.py asn_list.py]
        BASE[services/api/base_api.py]
    end
    subgraph etl [ETL]
        SYNC_D[services/etl/sync_bigin_deals.py]
        SYNC_A[services/etl/sync_bigin_activities.py]
        BOOT[services/etl/schema_bootstrap.py]
    end
    subgraph data [Datos]
        PG[(PostgreSQL)]
    end
    subgraph config [Config]
        SEC[services/secrets_env.py]
        CFG[services/config.py bigin_config.py]
        DBE[services/database.py]
    end
    ST --> LOADER
    ST --> API_B
    ST --> API_W
    ST --> COL
    ST --> FIL
    ST --> ASN_A
    ST --> OUT_A
    ST --> UI
    API_W --> BASE
    API_W --> CFG
    API_B --> CFG
    API_B --> SEC
    SYNC_D --> DBE
    SYNC_A --> DBE
    SYNC_D --> BOOT
    SYNC_A --> BOOT
    BOOT --> PG
    DBE --> PG
    CFG --> SEC
```

## Cómo se conectan los componentes

### APIs externas

| API | Módulo | Autenticación | Uso principal |
|-----|--------|---------------|---------------|
| Zoho Bigin v2 | `services/api/bigin_*.py` | OAuth refresh (`bigin_auth.py`) + `bigin_config.py` | Deals en UI; ETL deals/activities |
| WMS / interna (órdenes) | `services/api/orders_list.py` | `ms-apikey` + `BASE_URL` (`services/config.py`, `.env`) | Outbound KPIs |
| WMS / interna (ASN) | `services/api/asn_list.py` | Igual | Inbound KPIs |
| EasyPost | `pages/Rates_EasyPost.py` (clave en secrets) | API key propia de EasyPost | Tarifas |

### PostgreSQL

- **Motor SQLAlchemy:** `services/database.py` crea `engine` a partir de `DATABASE_URL` (**falla al importar** si no está definida: diseño estricto para jobs que usan BD).
- **Escritura:** solo los ETL `sync_bigin_deals` y `sync_bigin_activities` (y DDL vía `schema_bootstrap`).
- **Lectura en app:** en la versión actual del repo, las páginas Streamlit **no** importan `database.py` de forma habitual; el consumo de PG está pensado para reporting futuro o herramientas externas.

### Streamlit

- **Entrada:** `Home.py` (landing) y `pages/*.py` (multipágina estándar de Streamlit).
- **Estilos y layout compartidos:** `utils/ui.py`.
- **Formato numérico:** `utils/formatters.py`.

### Scripts ETL

| Script | Entrada | Salida |
|--------|---------|--------|
| `services/etl/sync_bigin_deals.py` | Bigin API Pipelines | `bigin_deal`, `bigin_sync_deals_run` |
| `services/etl/sync_bigin_activities.py` | Bigin Calls/Tasks/Events | `bigin_activity`, `bigin_sync_activities_run` |
| `services/etl/schema_bootstrap.py` | SQL en `scripts/*.sql` | DDL idempotente |

### Scripts utilitarios

| Script | Propósito |
|--------|-----------|
| `scripts/check_database.py` | Verificar conectividad PostgreSQL (`SELECT 1`) |
| `generate_refresh_token.py` | Intercambio one-shot de código OAuth por tokens (variables de entorno) |

### Servicios (`services/`)

- **`api/`:** clientes HTTP y lógica de extracción por sistema origen.
- **`etl/`:** orquestación batch hacia PostgreSQL.
- **`constants/`:** mapas de renombrado (ej. ASN).
- **Raíz `services/`:** transformaciones, análisis, filtros, carga CSV, configuración Bigin genérica.

### Módulos raíz

| Ruta | Rol |
|------|-----|
| `core/config.py` | Rutas base del proyecto y assets |
| `analysis.py` | Script local de ejemplo (lectura Excel); no integrado en la app |
| `utils/` | UI y formateo compartido con Streamlit |

## Dependencias entre paquetes (importación)

- `pages/*` → `services/*`, `utils/*` (nunca al revés).
- `services/etl/*` → `services/api/*`, `services/database.py`, `services/secrets_env.py`.
- `services/api/bigin_*` → `services/bigin_config.py`, `services/api/bigin_auth.py`.
- `services/api/orders_list.py` y `asn_list.py` → `services/api/base_api.py`, `services/config.py` (**.env obligatorio** para `BASE_URL` y `API_KEY`).

## Riesgos arquitectónicos

1. **`services/database.py`:** importación falla sin `DATABASE_URL`; no importar en páginas Streamlit que deban arrancar sin BD.
2. **`services/config.py`:** falla al importar sin `.env` con `BASE_URL` y `API_KEY`; páginas Inbound/Outbound requieren ese archivo.
3. **Bigin:** límites de tasa en OAuth mitigados con caché de token en `bigin_auth.py`; la API de registros sigue sujeta a límites de Zoho.
