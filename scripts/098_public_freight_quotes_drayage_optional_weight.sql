ALTER TABLE public_freight_quotes
    ALTER COLUMN weight_lb DROP NOT NULL;

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_weight_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_weight_chk
    CHECK (
        (service_type = 'Drayage' AND weight_lb IS NULL)
        OR weight_lb > 0
    );
