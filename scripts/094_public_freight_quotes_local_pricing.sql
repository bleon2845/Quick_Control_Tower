ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_service_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_service_chk
    CHECK (service_type IN ('FTL', 'LTL', 'Local', 'Intermodal', 'Drayage', 'PTL'));

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_equipment_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_equipment_chk
    CHECK (
        (
            service_type = 'Local'
            AND equipment_type IN ('Flatbed', 'Trailer', 'Truck 26', 'Van')
        )
        OR (
            service_type = 'Drayage'
            AND equipment_type IN (
                'Container 20''', 'Container 40''', 'HC', 'Flat Rack', 'OGG'
            )
        )
        OR (
            service_type NOT IN ('Local', 'Drayage')
            AND equipment_type IN (
                'Dry Van 53''', 'Reefer', 'Flatbed', 'Step Deck', 'Lowboy', 'RGN',
                'Sprinter Van', 'Box Truck', 'Conestoga'
            )
        )
    );

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS rate_type TEXT;

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_rate_type_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_rate_type_chk
    CHECK (
        (
            service_type = 'Local'
            AND rate_type IN ('Dedicated / Distribution', 'LTL', 'Airport Transfer', 'FTL')
        )
        OR (
            service_type <> 'Local'
            AND rate_type IS NULL
        )
    );

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS cost_amount NUMERIC(12, 2);

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS sale_amount NUMERIC(12, 2);

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_cost_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_cost_chk
    CHECK (cost_amount IS NULL OR (cost_amount > 0 AND cost_amount <= 99999999.99));

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_sale_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_sale_chk
    CHECK (sale_amount IS NULL OR (sale_amount > 0 AND sale_amount <= 99999999.99));
