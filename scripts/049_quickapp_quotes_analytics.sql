CREATE TABLE IF NOT EXISTS quickapp_quotes_analytics (
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    bl TEXT NOT NULL,
    quotation_status TEXT NOT NULL,
    quote_count INT NOT NULL DEFAULT 0,
    quotation_total_invoice_value NUMERIC(18, 2) NOT NULL DEFAULT 0,
    quotation_total_payment_value NUMERIC(18, 2) NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (year, month, bl, quotation_status)
);

CREATE INDEX IF NOT EXISTS idx_quickapp_quotes_analytics_year_month
    ON quickapp_quotes_analytics (year, month);

CREATE INDEX IF NOT EXISTS idx_quickapp_quotes_analytics_bl
    ON quickapp_quotes_analytics (bl);

CREATE INDEX IF NOT EXISTS idx_quickapp_quotes_analytics_quotation_status
    ON quickapp_quotes_analytics (quotation_status);
