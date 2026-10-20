ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS drayage_port_side TEXT;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS edited_at TIMESTAMPTZ;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS edited_by TEXT;

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_drayage_port_side_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_drayage_port_side_chk
    CHECK (
        (
            service_type = 'Drayage'
            AND (drayage_port_side IS NULL OR drayage_port_side IN ('pickup', 'delivery'))
        )
        OR (service_type <> 'Drayage' AND drayage_port_side IS NULL)
    );

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_drayage_location_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_drayage_location_chk
    CHECK (
        service_type <> 'Drayage'
        OR (
            drayage_port_side IS NULL
            AND origin_country IS NOT NULL
            AND origin_location_name IS NOT NULL
            AND origin_address IS NOT NULL
            AND destination_country IS NOT NULL
            AND destination_location_name IS NOT NULL
            AND destination_address IS NOT NULL
        )
        OR (
            drayage_port_side = 'pickup'
            AND origin_country IS NOT NULL
            AND origin_location_name IS NOT NULL
            AND origin_address IS NOT NULL
            AND destination_country IS NOT NULL
            AND destination_address IS NOT NULL
            AND destination_location_name IS NULL
        )
        OR (
            drayage_port_side = 'delivery'
            AND destination_country IS NOT NULL
            AND destination_location_name IS NOT NULL
            AND destination_address IS NOT NULL
            AND origin_country IS NOT NULL
            AND origin_address IS NOT NULL
            AND origin_location_name IS NULL
        )
    );
