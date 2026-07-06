# Diagramas (Mermaid)

## Flujo ETL Bigin → PostgreSQL

```mermaid
flowchart TD
    subgraph extract [Extract]
        API[Bigin REST API]
        DF[DataFrame pandas]
    end
    subgraph transform [Transform]
        TR[transform_deals / transform_activities]
    end
    subgraph load [Load]
        BOOT[schema_bootstrap + ALTER promoted]
        UPSERT[INSERT ON CONFLICT]
        LOG[sync_*_run tables]
    end
    API --> DF
    DF --> TR
    TR --> BOOT
    BOOT --> UPSERT
    UPSERT --> PG[(PostgreSQL)]
    UPSERT --> LOG
```

## Sincronización API (deals, simplificado)

```mermaid
sequenceDiagram
    participant J as sync_bigin_deals
    participant A as bigin_auth
    participant Z as Zoho Bigin
    participant DB as PostgreSQL
    J->>A: get_bigin_access_token
    A->>Z: POST oauth token si cache expiró
    Z-->>A: access_token
    J->>Z: GET Pipelines + fields
    Z-->>J: JSON data
    J->>DB: upsert por zoho_id
```

## Actualización de tablas (upsert deals)

```mermaid
flowchart TD
    R[Fila API] --> INS{¿Existe zoho_id?}
    INS -->|No| I[INSERT]
    INS -->|Sí| T{¿stage en lista congelada?}
    T -->|No| U[UPDATE columnas]
    T -->|Sí| S[SKIP SET fila intacta]
```

## Flujo KPI outbound (Next.js)

```mermaid
flowchart LR
    U[Usuario] --> P[/platform/customer-kpi/outbound]
    P --> O[orders_list.get_orders_dataframes]
    O --> B[BaseApiService GET]
    B --> W[WMS API]
    W --> B
    B --> P
    P --> T[out_analysis métricas]
    P --> PL[Plotly / download]
```

## Autenticación Bigin

```mermaid
flowchart TD
    subgraph jobs [ETL / API client]
        G[get_bigin_access_token]
    end
    subgraph cache [Memoria proceso]
        T[token + expiración]
    end
    subgraph zoho [Zoho Accounts]
        O[POST refresh_token]
    end
    G --> T
    T -->|miss| O
    O --> T
```

## Jobs automáticos

No hay scheduler dentro del repo: los jobs son **comandos CLI** pensados para Task Scheduler, cron, Airflow, GitHub Actions, etc.

```mermaid
flowchart LR
    SCH[Scheduler OS/CI] --> CLI[python -m services.etl.sync_*]
    CLI --> PG[(PostgreSQL)]
```
