ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_customer_quickbooks_assigned_bdm
    ON customer_quickbooks (assigned_bdm);

ALTER TABLE IF EXISTS quickbooks_customer_analytics
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS quickbooks_customer_bl_analytics
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS quickbooks_newcustomer_by_bdm
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS quickbooks_newcustomer_bl_distribution
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS quickbooks_customer_inactive_bl_snapshot
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT NOT NULL DEFAULT '';
