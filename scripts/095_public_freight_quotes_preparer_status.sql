ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS preparer_email TEXT;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS quote_status TEXT;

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
