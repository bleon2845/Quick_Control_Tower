CREATE TABLE IF NOT EXISTS quickbooks_analytics (
    bl TEXT NOT NULL,
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    facturado NUMERIC(18, 2) NOT NULL DEFAULT 0,
    pct_execution NUMERIC(18, 4),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (bl, year, month)
);

ALTER TABLE quickbooks_analytics
    ADD COLUMN IF NOT EXISTS pct_execution NUMERIC(18, 4);

CREATE INDEX IF NOT EXISTS idx_quickbooks_analytics_year_month ON quickbooks_analytics (year, month);
