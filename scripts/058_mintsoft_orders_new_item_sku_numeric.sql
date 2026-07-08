-- ITEM_SKU pasa a NUMERIC (cuenta de SKUs por orden, no código SKU).
ALTER TABLE mintsoft_orders_new
    ALTER COLUMN "ITEM_SKU" TYPE NUMERIC(18, 4)
    USING (
        CASE
            WHEN "ITEM_SKU" IS NULL OR TRIM("ITEM_SKU"::text) = '' THEN NULL
            WHEN TRIM("ITEM_SKU"::text) ~ '^[0-9]+(\.[0-9]+)?$' THEN TRIM("ITEM_SKU"::text)::numeric
            ELSE 1
        END
    );
