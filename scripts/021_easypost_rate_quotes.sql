-- Corridas de cotización (semanal programada o inmediata desde la página).
CREATE TABLE IF NOT EXISTS easypost_rate_quote_run (
    id               BIGSERIAL PRIMARY KEY,
    run_type         TEXT NOT NULL,
    carrier_filter   TEXT,
    status           TEXT NOT NULL DEFAULT 'running',
    input_row_count  INTEGER,
    quote_row_count  INTEGER,
    error_message    TEXT,
    started_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at     TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_easypost_quote_run_started
    ON easypost_rate_quote_run (started_at DESC);

CREATE INDEX IF NOT EXISTS idx_easypost_quote_run_type
    ON easypost_rate_quote_run (run_type, started_at DESC);

-- Resultados por servicio/tarifa (una fila por rate devuelto por EasyPost).
CREATE TABLE IF NOT EXISTS easypost_rate_quotes (
    id                  BIGSERIAL PRIMARY KEY,
    run_id              BIGINT NOT NULL REFERENCES easypost_rate_quote_run (id) ON DELETE CASCADE,
    master_rate_id      BIGINT REFERENCES easypost_rates (id) ON DELETE SET NULL,
    row_order           INTEGER,

    from_zip            TEXT,
    from_lat            DOUBLE PRECISION,
    from_lng            DOUBLE PRECISION,
    from_city           TEXT,
    from_state_id       TEXT,
    from_state_name     TEXT,
    from_county_fips    TEXT,
    from_county_name    TEXT,

    to_zip              TEXT,
    to_lat              DOUBLE PRECISION,
    to_lng              DOUBLE PRECISION,
    to_city             TEXT,
    to_state_id         TEXT,
    to_state_name       TEXT,
    to_county_fips      TEXT,
    to_county_name      TEXT,

    lenght              DOUBLE PRECISION,
    width               DOUBLE PRECISION,
    height              DOUBLE PRECISION,
    weight              DOUBLE PRECISION,

    status              TEXT,
    message             TEXT,
    carrier             TEXT,
    service             TEXT,
    rate                NUMERIC(12, 4),
    currency            TEXT,
    delivery_days       INTEGER,
    delivery_date       TEXT,
    billing_type        TEXT,
    carrier_account_id  TEXT,
    shipment_id         TEXT,
    weight_oz_sent      DOUBLE PRECISION,

    quoted_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_easypost_rate_quotes_run
    ON easypost_rate_quotes (run_id);
