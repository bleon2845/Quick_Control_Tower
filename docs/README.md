# Quick Control Tower — Documentación técnica

Índice de la documentación para desarrolladores. Leer en el orden sugerido la primera vez; luego usar como referencia.

| Documento | Contenido |
|-----------|------------|
| [01-objetivo-y-flujo.md](01-objetivo-y-flujo.md) | Qué hace el sistema, flujo de negocio principal |
| [02-arquitectura.md](02-arquitectura.md) | Cómo se conectan APIs, PostgreSQL, Streamlit, ETL, servicios |
| [03-base-de-datos.md](03-base-de-datos.md) | Tablas, PK, columnas, reglas, diccionario |
| [04-etl-bigin-y-actividades.md](04-etl-bigin-y-actividades.md) | Pipelines Bigin → PostgreSQL, congelación, columnas promovidas |
| [05-streamlit.md](05-streamlit.md) | Páginas, entrada/salida, dependencias de UI |
| [06-apis-externas-y-config.md](06-apis-externas-y-config.md) | Bigin, WMS/Orders, ASN, EasyPost, secrets, `.env` |
| [07-referencia-modulos-python.md](07-referencia-modulos-python.md) | Inventario y ficha por archivo Python |
| [08-diagramas-mermaid.md](08-diagramas-mermaid.md) | Flujos ETL, sync, Streamlit, OAuth |
| [09-reglas-criticas-y-tablas-comportamiento.md](09-reglas-criticas-y-tablas-comportamiento.md) | Upsert, congelación, errores, retries |
| [10-mantenimiento.md](10-mantenimiento.md) | Cambios de API, BD, nuevas páginas, despliegue |
| [11-relaciones-internas.md](11-relaciones-internas.md) | Llamadas página→servicio, ETL→tablas, cadenas API |

**Raíz del repositorio:** asumir comandos ejecutados desde el directorio del proyecto (`Quick_Control_Tower`).
