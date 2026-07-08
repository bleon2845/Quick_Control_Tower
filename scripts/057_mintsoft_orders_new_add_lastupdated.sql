-- Añade LASTUPDATED si la tabla existe sin esa columna (sin rebuild completo).
ALTER TABLE mintsoft_orders_new
    ADD COLUMN IF NOT EXISTS "LASTUPDATED" TIMESTAMPTZ;
