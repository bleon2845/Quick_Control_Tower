CREATE TABLE IF NOT EXISTS quickbooks_newcustomer_by_bdm (
    name_customer TEXT NOT NULL,
    bdm TEXT NOT NULL,
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (name_customer, bdm, year, month)
);

CREATE INDEX IF NOT EXISTS idx_quickbooks_newcustomer_by_bdm_year_month
    ON quickbooks_newcustomer_by_bdm (year, month);

CREATE INDEX IF NOT EXISTS idx_quickbooks_newcustomer_by_bdm_bdm
    ON quickbooks_newcustomer_by_bdm (bdm, year, month);
