CREATE TABLE IF NOT EXISTS quickbooks_commercial_ytd (
    bdm TEXT NOT NULL,
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (bdm, year, month)
);

CREATE INDEX IF NOT EXISTS idx_quickbooks_commercial_ytd_year_month
    ON quickbooks_commercial_ytd (year, month);
