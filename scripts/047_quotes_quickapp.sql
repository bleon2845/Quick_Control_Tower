CREATE TABLE IF NOT EXISTS quotes_quickapp (
    id BIGSERIAL PRIMARY KEY,
    service_line TEXT NOT NULL,
    service_type TEXT NOT NULL,
    quote_date DATE,
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    row_payload JSONB NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_quotes_quickapp_service_line
    ON quotes_quickapp (service_line);

CREATE INDEX IF NOT EXISTS idx_quotes_quickapp_service_type
    ON quotes_quickapp (service_type);

CREATE INDEX IF NOT EXISTS idx_quotes_quickapp_year_month
    ON quotes_quickapp (year, month);

CREATE INDEX IF NOT EXISTS idx_quotes_quickapp_quote_date
    ON quotes_quickapp (quote_date);
