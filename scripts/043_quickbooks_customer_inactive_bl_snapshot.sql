CREATE TABLE IF NOT EXISTS quickbooks_customer_inactive_bl_snapshot (
    name_customer TEXT NOT NULL,
    bdm TEXT NOT NULL,
    assigned_bdm TEXT NOT NULL DEFAULT '',
    business_line TEXT NOT NULL,
    analysis_year INT NOT NULL,
    analysis_month INT NOT NULL,
    prior_month_amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (name_customer, bdm, business_line)
);

ALTER TABLE quickbooks_customer_inactive_bl_snapshot
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

ALTER TABLE quickbooks_customer_inactive_bl_snapshot
    ADD COLUMN IF NOT EXISTS prior_month_amount NUMERIC(18, 2) NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS idx_quickbooks_customer_inactive_bl_analysis
    ON quickbooks_customer_inactive_bl_snapshot (analysis_year, analysis_month);
