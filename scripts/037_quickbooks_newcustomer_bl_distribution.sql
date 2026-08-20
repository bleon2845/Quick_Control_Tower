CREATE TABLE IF NOT EXISTS quickbooks_newcustomer_bl_distribution (
    name_customer TEXT NOT NULL,
    bdm TEXT NOT NULL,
    assigned_bdm TEXT NOT NULL DEFAULT '',
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    business_line_count INT NOT NULL CHECK (business_line_count >= 1),
    business_lines TEXT NOT NULL DEFAULT '',
    new_customer_amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (name_customer, bdm, year, month)
);

ALTER TABLE quickbooks_newcustomer_bl_distribution
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_qb_newcustomer_bl_dist_year_month
    ON quickbooks_newcustomer_bl_distribution (year, month);

CREATE INDEX IF NOT EXISTS idx_qb_newcustomer_bl_dist_bdm
    ON quickbooks_newcustomer_bl_distribution (bdm, year, month);

CREATE INDEX IF NOT EXISTS idx_qb_newcustomer_bl_dist_bl_count
    ON quickbooks_newcustomer_bl_distribution (business_line_count);
