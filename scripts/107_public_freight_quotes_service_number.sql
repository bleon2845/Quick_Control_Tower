-- Service number required when quote status is Won (Primus BOL / QuickApp ID).
-- Target database: usa_operation.

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS service_number TEXT;

COMMENT ON COLUMN public_freight_quotes.service_number IS
    'Primus BOL or QuickApp service ID used to validate Won quotes against ETL shipments/services.';
