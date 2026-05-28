"""Columnas de entrada y configuración EasyPost."""

from __future__ import annotations

INPUT_COLUMNS: tuple[str, ...] = (
    "FROM_ZIP",
    "FROM_LAT",
    "FROM_LNG",
    "FROM_CITY",
    "FROM_STATE_ID",
    "FROM_STATE_NAME",
    "FROM_COUNTY_FIPS",
    "FROM_COUNTY_NAME",
    "TO_ZIP",
    "TO_LAT",
    "TO_LNG",
    "TO_CITY",
    "TO_STATE_ID",
    "TO_STATE_NAME",
    "TO_COUNTY_FIPS",
    "TO_COUNTY_NAME",
    "LENGHT",
    "WIDTH",
    "HEIGHT",
    "WEIGHT",
)

EASYPOST_URL = "https://api.easypost.com/v2/shipments"
CARRIER_ACCOUNTS_URL = "https://api.easypost.com/v2/carrier_accounts"
FEDEX_CARRIER_ID = "ca_86ff67209e564e4abad277722842ce3f"

RUN_TYPE_WEEKLY = "weekly"
RUN_TYPE_IMMEDIATE = "immediate"

# Mapeo columna Excel -> columna PostgreSQL (easypost_rates / easypost_rate_quotes)
COLUMN_TO_DB: dict[str, str] = {
    "FROM_ZIP": "from_zip",
    "FROM_LAT": "from_lat",
    "FROM_LNG": "from_lng",
    "FROM_CITY": "from_city",
    "FROM_STATE_ID": "from_state_id",
    "FROM_STATE_NAME": "from_state_name",
    "FROM_COUNTY_FIPS": "from_county_fips",
    "FROM_COUNTY_NAME": "from_county_name",
    "TO_ZIP": "to_zip",
    "TO_LAT": "to_lat",
    "TO_LNG": "to_lng",
    "TO_CITY": "to_city",
    "TO_STATE_ID": "to_state_id",
    "TO_STATE_NAME": "to_state_name",
    "TO_COUNTY_FIPS": "to_county_fips",
    "TO_COUNTY_NAME": "to_county_name",
    "LENGHT": "lenght",
    "WIDTH": "width",
    "HEIGHT": "height",
    "WEIGHT": "weight",
}

DB_TO_COLUMN: dict[str, str] = {v: k for k, v in COLUMN_TO_DB.items()}
