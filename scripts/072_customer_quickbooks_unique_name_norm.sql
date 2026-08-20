CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_quickbooks_name_norm
    ON customer_quickbooks (
        (
            regexp_replace(
                upper(btrim(replace(name_customer, chr(160), ' '))),
                '[^A-Z0-9]+',
                ' ',
                'g'
            )
        )
    );
