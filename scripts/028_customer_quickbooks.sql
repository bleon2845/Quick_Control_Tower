CREATE TABLE IF NOT EXISTS customer_quickbooks (
    name_customer TEXT PRIMARY KEY,
    bdm TEXT NOT NULL,
    assigned_bdm TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE customer_quickbooks
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_customer_quickbooks_bdm ON customer_quickbooks (bdm);
CREATE INDEX IF NOT EXISTS idx_customer_quickbooks_assigned_bdm
    ON customer_quickbooks (assigned_bdm);
