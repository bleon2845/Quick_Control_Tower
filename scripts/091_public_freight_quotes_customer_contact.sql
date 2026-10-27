-- Public quotes: one customer contact, optional phone, catalog BDM, optional dimensions.
-- Target database: usa_operation. Safe to re-run.

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS assigned_bdm TEXT;

ALTER TABLE public_freight_quotes
    ADD COLUMN IF NOT EXISTS customer_not_in_catalog BOOLEAN NOT NULL DEFAULT FALSE;

ALTER TABLE public_freight_quotes
    ALTER COLUMN client_phone DROP NOT NULL;

ALTER TABLE public_freight_quotes
    ALTER COLUMN executive_name DROP NOT NULL;

ALTER TABLE public_freight_quotes
    ALTER COLUMN executive_email DROP NOT NULL;

ALTER TABLE public_freight_quotes
    ALTER COLUMN executive_phone DROP NOT NULL;

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_commodity_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_commodity_chk
    CHECK (
        commodity IS NULL
        OR commodity IN ('General Cargo', 'Bonded', 'Hazmat', 'Hazmat Reefer', 'Reefer', 'Product')
        OR commodity ~ '^(General Cargo|Bonded|Hazmat|Reefer|Overweight|Residential|Pre-pull|Tri-axle)(, (General Cargo|Bonded|Hazmat|Reefer|Overweight|Residential|Pre-pull|Tri-axle))*$'
    );

ALTER TABLE public_freight_quotes DROP CONSTRAINT IF EXISTS public_freight_quotes_dimensions_chk;

ALTER TABLE public_freight_quotes
    ADD CONSTRAINT public_freight_quotes_dimensions_chk
    CHECK (
        (
            length_in IS NULL
            AND width_in IS NULL
            AND height_in IS NULL
        )
        OR (
            length_in IS NOT NULL
            AND width_in IS NOT NULL
            AND height_in IS NOT NULL
            AND length_in > 0
            AND width_in > 0
            AND height_in > 0
        )
    );
