CREATE TABLE IF NOT EXISTS quickbooks_customer_bl_analytics (
    name_customer TEXT NOT NULL,
    bdm TEXT NOT NULL DEFAULT '',
    assigned_bdm TEXT NOT NULL DEFAULT '',
    business_line TEXT NOT NULL DEFAULT '',
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (name_customer, bdm, business_line, year, month)
);

ALTER TABLE quickbooks_customer_bl_analytics
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_quickbooks_customer_bl_analytics_year_month
    ON quickbooks_customer_bl_analytics (year, month);
