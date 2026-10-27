ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS price_confirmed BOOLEAN;

UPDATE public_freight_quotes
SET quote_status = 'Working On The Price',
    price_confirmed = FALSE
WHERE service_type = 'Drayage'
  AND sale_amount IS NULL
  AND price_confirmed IS NULL;

UPDATE public_freight_quotes
SET price_confirmed = TRUE
WHERE service_type = 'Drayage'
  AND price_confirmed IS NULL;

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_status_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_status_chk
    CHECK (
        quote_status IS NULL
        OR quote_status IN (
            'Quoted',
            'Awaiting a Response',
            'Pending Review',
            'Won',
            'Lost',
            'Cancelled',
            'Working On The Price'
        )
    );

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_price_confirmed_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_price_confirmed_chk
    CHECK (
        (
            service_type <> 'Drayage'
            AND price_confirmed IS NULL
            AND quote_status IS DISTINCT FROM 'Working On The Price'
        )
        OR (
            service_type = 'Drayage'
            AND price_confirmed IS TRUE
            AND sale_amount > 0
            AND quote_status IS DISTINCT FROM 'Working On The Price'
        )
        OR (
            service_type = 'Drayage'
            AND price_confirmed IS FALSE
            AND sale_amount IS NULL
            AND quote_status = 'Working On The Price'
        )
    );
