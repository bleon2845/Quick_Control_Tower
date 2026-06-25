CREATE TABLE IF NOT EXISTS quickapp_quotes (
    id BIGSERIAL PRIMARY KEY,
    service_line TEXT NOT NULL,
    service_type TEXT NOT NULL,
    bl TEXT,
    quote_date DATE,
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    row_payload JSONB NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_quickapp_quotes_service_line
    ON quickapp_quotes (service_line);

CREATE INDEX IF NOT EXISTS idx_quickapp_quotes_service_type
    ON quickapp_quotes (service_type);

CREATE INDEX IF NOT EXISTS idx_quickapp_quotes_bl
    ON quickapp_quotes (bl);

CREATE INDEX IF NOT EXISTS idx_quickapp_quotes_year_month
    ON quickapp_quotes (year, month);

CREATE INDEX IF NOT EXISTS idx_quickapp_quotes_quote_date
    ON quickapp_quotes (quote_date);
