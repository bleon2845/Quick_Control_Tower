"""Configuración Primus REST API (ShipPrimus)."""

from services.secrets_env import get_config_value, require_config

_DEFAULT_PRIMUS_BASE_URL = "https://restapi.shipprimus.com"

PRIMUS_USER = require_config(
    "PRIMUS_USER",
    toml_section_key=("primus", "user"),
)
PRIMUS_PASSWORD = require_config(
    "PRIMUS_PASSWORD",
    toml_section_key=("primus", "password"),
)
PRIMUS_BASE_URL = (
    get_config_value(
        "PRIMUS_BASE_URL",
        default=_DEFAULT_PRIMUS_BASE_URL,
        toml_section_key=("primus", "base_url"),
    )
    or _DEFAULT_PRIMUS_BASE_URL
).rstrip("/")

# Ventana rolling del ETL Primus diario (quotes + shipments): ultimos N dias inclusive.
PRIMUS_SYNC_LOOKBACK_DAYS = int(
    get_config_value(
        "PRIMUS_SYNC_LOOKBACK_DAYS",
        default="3",
        toml_section_key=("primus", "sync_lookback_days"),
    )
    or "3"
)

# Bootstrap del sync de abiertos cuando ``primus_shipments_open`` está vacía.
PRIMUS_OPEN_SYNC_FALLBACK_DAYS = int(
    get_config_value(
        "PRIMUS_OPEN_SYNC_FALLBACK_DAYS",
        default="90",
        toml_section_key=("primus", "open_sync_fallback_days"),
    )
    or "90"
)

# Año por defecto del backfill YTD (None = año calendario actual).
_PRIMUS_BACKFILL_YEAR_RAW = get_config_value(
    "PRIMUS_BACKFILL_YEAR",
    default="",
    toml_section_key=("primus", "backfill_year"),
)
PRIMUS_BACKFILL_YEAR = (
    int(_PRIMUS_BACKFILL_YEAR_RAW) if (_PRIMUS_BACKFILL_YEAR_RAW or "").strip() else None
)
