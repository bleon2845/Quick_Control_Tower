# APIs externas y configuración

## Resumen por integración

| Sistema | Configuración | Módulos |
|---------|---------------|---------|
| Zoho Bigin | `BIGIN_*` o `[bigin]` en `secrets.toml`; opcional `ZOHO_ACCOUNTS_BASE` en `generate_refresh_token.py` | `bigin_config.py`, `bigin_auth.py`, `api/bigin_*.py` |
| WMS / API interna | `.env`: `BASE_URL`, `API_KEY` (carga `python-dotenv` en `services/config.py`) | `api/base_api.py`, `orders_list.py`, `asn_list.py` |
| PostgreSQL | `DATABASE_URL` | `secrets_env.py`, `database.py`, ETL, `check_database.py` |
| EasyPost | Clave en secrets (`EASYPOST_API_KEY` o sección en `secrets.toml`) | `easypost_rates_service`, `Rates_EasyPost.py` |
| Inventory (online) | `DATABASE_URL` | `inventory_db.py` — no API externa |

## `services/secrets_env.py`

- `get_config_value(env_key, default=None, toml_section_key=None)`: prioridad `os.environ` → clave plana en `secrets.toml` → sección anidada opcional.
- `require_config(...)`: igual pero lanza si falta.
- `get_database_url()`: alias de `get_config_value("DATABASE_URL")`.

## `services/bigin_config.py`

Expone `BIGIN_CLIENT_ID`, `BIGIN_CLIENT_SECRET`, `BIGIN_REFRESH_TOKEN`, `BIGIN_BASE_URL` resolviendo desde env o `[bigin]` en TOML.

## `services/config.py` (WMS)

- Carga `.env` con `load_dotenv()`.
- Exige `BASE_URL` y `API_KEY`; si faltan → `ValueError` al importar.

## `services/api/base_api.py`

- Clase `BaseApiService`: `GET` JSON con cabecera `ms-apikey`, timeouts, errores tipados (`TimeoutError`, `ConnectionError`, `ValueError`).

## `services/api/utils.py`

- Utilidades para aplanar dicts anidados y normalizar nombres de columnas en respuestas de API.

## OAuth Bigin (utilidad)

- `generate_refresh_token.py`: flujo **authorization_code** puntual; requiere `BIGIN_OAUTH_CODE` en env. No forma parte del runtime Streamlit.

## Manejo de errores en APIs

- **Bigin auth:** excepción si la respuesta OAuth no contiene `access_token`.
- **BaseApiService:** propaga fallos HTTP y JSON inválido.
- **ASN/Orders:** errores por cliente suelen **imprimirse** y `continue` (no detiene todo el lote).

## Ejemplos de ejecución

```bash
# Streamlit
streamlit run Home.py

# ETL
python -m services.etl.sync_bigin_deals
python -m services.etl.sync_bigin_activities
python -m services.etl.sync_mintsoft_clients
python -m services.etl.sync_mintsoft_asn
python -m services.etl.sync_mintsoft_orders
python -m services.etl.sync_easypost_weekly_rates

# Verificar BD
python scripts/check_database.py
```

### Variables opcionales orders ETL

| Variable | Default | Uso |
|----------|---------|-----|
| `ETL_ORDERS_USE_DATE_FILTER` | `false` | `true` = ``SinceDate``/``ToDate`` (3 meses); por defecto igual Outbound |
| `ETL_ORDERS_MONTHS_BACK` | `3` | Solo si ``ETL_ORDERS_USE_DATE_FILTER=true`` |
| `ETL_ORDERS_MAX_PAGES` | `10` | Igual que Outbound (`MAX_PAGES_PER_CLIENT`) |
| (clientes) | `mintsoft_client` `active='Y'` | Por defecto todos los activos en BD |
| `ETL_ORDERS_CLIENT_IDS` | — | p. ej. `42,52` (solo pruebas) |
| `ETL_ORDERS_USE_OUTBOUND_CLIENTS` | — | `true` = solo `[42, 52]` como la página KPI |
| `ETL_ORDERS_UPSERT_CHUNK` | `250` | Tamaño lote upsert (JSONB grande; commit por chunk) |
| `ETL_ORDERS_UPSERT_RETRIES` | `3` | Reintentos por chunk si PostgreSQL cierra la conexión |
| `ETL_ORDERS_ANALYTICS_REFRESH_ALL` | `false` | `true` = recalcula **todo** ``mintsoft_orders_analytics``; por defecto solo pedidos **no** DESPATCHED/CANCELLED |

Por defecto misma llamada que Outbound (sin fechas, 10 páginas); clientes desde ``active='Y'``. Upsert actualiza existentes sin borrar historial. El refresh de analytics deja intactas las filas terminales ya calculadas (salvo backfill con ``ETL_ORDERS_ANALYTICS_REFRESH_ALL``).
