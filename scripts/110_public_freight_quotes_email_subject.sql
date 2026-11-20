-- Optional email subject captured on the quote form and shown in the quote list.
-- Target database: usa_operation.

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS email_subject TEXT;

COMMENT ON COLUMN public_freight_quotes.email_subject IS
    'Optional subject of the quote notification. Blank when the preparer leaves it empty.';
