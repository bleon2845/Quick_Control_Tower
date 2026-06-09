CREATE TABLE IF NOT EXISTS quickbooks_newcustomer_summary_by_bdm (
    bdm TEXT NOT NULL,
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    new_customers_count INT NOT NULL DEFAULT 0,
    amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    customers_pct_mom NUMERIC(10, 2),
    amount_pct_mom NUMERIC(10, 2),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (bdm, year, month)
);

CREATE INDEX IF NOT EXISTS idx_quickbooks_newcustomer_summary_year_month
    ON quickbooks_newcustomer_summary_by_bdm (year, month);
