CREATE TABLE IF NOT EXISTS customer_quickbooks (
    name_customer TEXT PRIMARY KEY,
    bdm TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_customer_quickbooks_bdm ON customer_quickbooks (bdm);
