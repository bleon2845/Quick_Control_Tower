-- Operational Overview: tiempos derivados y prioridad.
ALTER TABLE mintsoft_orders_new
    ADD COLUMN IF NOT EXISTS "WAITINGTIME" TEXT;

ALTER TABLE mintsoft_orders_new
    ADD COLUMN IF NOT EXISTS "PICKINGTIME" TEXT;

ALTER TABLE mintsoft_orders_new
    ADD COLUMN IF NOT EXISTS "PACKINGTIME" TEXT;

ALTER TABLE mintsoft_orders_new
    ADD COLUMN IF NOT EXISTS "PRIORITY" TEXT;
