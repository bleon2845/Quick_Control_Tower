ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS client_submitted BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS price_confirmed BOOLEAN;

UPDATE public_freight_quotes
SET quote_status = 'Working On The Price',
    price_confirmed = FALSE
WHERE service_type = 'Drayage'
  AND sale_amount IS NULL
  AND price_confirmed IS NULL
  AND client_submitted IS NOT TRUE;

UPDATE public_freight_quotes
SET price_confirmed = TRUE
WHERE service_type = 'Drayage'
  AND price_confirmed IS NULL
  AND client_submitted IS NOT TRUE;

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
            client_submitted IS TRUE
            AND quote_status = 'Quoted'
            AND sale_amount IS NULL
            AND cost_amount IS NULL
            AND price_confirmed IS NULL
        )
        OR (
            client_submitted IS NOT TRUE
            AND service_type <> 'Drayage'
            AND price_confirmed IS NULL
            AND quote_status IS DISTINCT FROM 'Working On The Price'
        )
        OR (
            client_submitted IS NOT TRUE
            AND service_type = 'Drayage'
            AND price_confirmed IS TRUE
            AND sale_amount > 0
            AND quote_status IS DISTINCT FROM 'Working On The Price'
        )
        OR (
            client_submitted IS NOT TRUE
            AND service_type = 'Drayage'
            AND price_confirmed IS FALSE
            AND sale_amount IS NULL
            AND quote_status = 'Working On The Price'
        )
    );
