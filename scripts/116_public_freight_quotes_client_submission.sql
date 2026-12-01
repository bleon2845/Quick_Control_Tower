-- Client quotes from the public form have no cost, no sale, and status Quoted.
-- Purpose: allow that shape without weakening internal Drayage price rules.
-- Risk: replaces public_freight_quotes_price_confirmed_chk. Existing rows stay client_submitted = false.
-- Reverse: drop the column and restore the previous check from script 100.

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS client_submitted BOOLEAN NOT NULL DEFAULT FALSE;

COMMENT ON COLUMN public_freight_quotes.client_submitted IS
    'True when the quote was entered on the public client form, without cost, sale, or a chosen status.';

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
