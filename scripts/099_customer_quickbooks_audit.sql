-- Auditoría de alta y modificación del catálogo de clientes.
ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT now();

ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS created_by TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS updated_by TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_customer_quickbooks_created_at
    ON customer_quickbooks (created_at DESC);
