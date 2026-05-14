# Streamlit: páginas y flujo UI

## Configuración multipágina

Streamlit usa `Home.py` en la raíz como entrada principal y `pages/` para rutas adicionales (nombres de archivo definen orden y título en el menú lateral).

## Páginas

| Archivo | Propósito | Servicios principales |
|---------|-------------|------------------------|
| `Home.py` | Landing corporativa, visión general, sin datos externos obligatorios | `utils.ui` (estilos, hero, tarjetas) |
| `pages/Commercial_KPIs.py` | Consulta Bigin deals on-demand, tabla, CSV/Excel | `services.api.bigin_deals.deals_to_dataframe` |
| `pages/Inbound_Client_KPIs.py` | Dashboard inbound: ASN API + upload + KPIs + Plotly | `asn_list`, `transform`, `columns`, `filters`, `asn_analysis`, `loader`, `utils` |
| `pages/Outbound_Client_KPIs.py` | Dashboard outbound: Orders API + upload + KPIs | `orders_list`, `transform`, `columns`, `filters`, `out_analysis`, `loader`, `utils` |
| `pages/Rates_EasyPost.py` | Flujos de tarifas EasyPost | Secrets / API EasyPost (ver archivo) |

## Flujo típico de una página KPI

```mermaid
sequenceDiagram
    participant U as Usuario
    participant P as pages/*.py
    participant API as services/api
    participant S as services analysis columns filters
    U->>P: Filtros / botón consultar
    P->>API: get_*_dataframes
    API-->>P: dict de DataFrames
    P->>S: transform columns filters analysis
    S-->>P: DataFrames enriquecidos
    P->>U: st.dataframe plotly download
```

## Estilos globales

- `utils/ui.py`: `apply_global_styles`, `render_sidebar_brand`, cabeceras de página, componentes reutilizables.
- `utils/formatters.py`: formateo de números para presentación.

## Autenticación Streamlit

No hay módulo de login propio en el repositorio: la app asume entorno controlado. Los **secretos** (`secrets.toml` / env) actúan como credenciales hacia APIs externas, no como sesión de usuario final.

## Riesgos al modificar páginas

- Imports pesados al inicio del archivo: pueden retrasar cold start.
- `services.config` y `services.database` pueden **fallar al importar** si faltan variables; estructurar imports diferidos si se mezcla “página sin BD” con “página con BD”.
