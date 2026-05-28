-- Base maestra de lanes/paquetes para cotización EasyPost (carga desde Excel/CSV).
CREATE TABLE IF NOT EXISTS easypost_rates (
    id              BIGSERIAL PRIMARY KEY,
    row_order       INTEGER NOT NULL,

    from_zip        TEXT,
    from_lat        DOUBLE PRECISION,
    from_lng        DOUBLE PRECISION,
    from_city       TEXT,
    from_state_id   TEXT,
    from_state_name TEXT,
    from_county_fips TEXT,
    from_county_name TEXT,

    to_zip          TEXT,
    to_lat          DOUBLE PRECISION,
    to_lng          DOUBLE PRECISION,
    to_city         TEXT,
    to_state_id     TEXT,
    to_state_name   TEXT,
    to_county_fips  TEXT,
    to_county_name  TEXT,

    lenght          DOUBLE PRECISION,
    width           DOUBLE PRECISION,
    height          DOUBLE PRECISION,
    weight          DOUBLE PRECISION,

    db_loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_easypost_rates_row_order
    ON easypost_rates (row_order);

CREATE INDEX IF NOT EXISTS idx_easypost_rates_loaded
    ON easypost_rates (db_loaded_at DESC);
