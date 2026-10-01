-- Public freight quote requests (no login).
-- Target database: usa_operation.
-- Re-running this script is safe: tables are created if missing, and newly seen
-- Primus lanes are inserted without turning disabled locations back on.
-- Enabled locations come from distinct shipper and consignee lanes in primus_shipments.
-- Set public_quote_locations.enabled = false to hide a state/city/ZIP from the form.

CREATE SEQUENCE IF NOT EXISTS public_freight_quote_number_seq;

CREATE TABLE IF NOT EXISTS public_quote_locations (
    id          BIGSERIAL PRIMARY KEY,
    state_code  TEXT NOT NULL,
    state_name  TEXT NOT NULL,
    city        TEXT NOT NULL,
    zip_code    TEXT NOT NULL,
    enabled     BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT public_quote_locations_lane_key UNIQUE (state_code, city, zip_code)
);

CREATE INDEX IF NOT EXISTS idx_public_quote_locations_state
    ON public_quote_locations (enabled, state_code);

CREATE INDEX IF NOT EXISTS idx_public_quote_locations_city
    ON public_quote_locations (enabled, state_code, city);

CREATE TABLE IF NOT EXISTS public_freight_quotes (
    id                      BIGSERIAL PRIMARY KEY,
    quote_number            TEXT NOT NULL UNIQUE,
    issued_at               TIMESTAMPTZ NOT NULL,
    valid_until             TIMESTAMPTZ NOT NULL,
    client_company_name     TEXT NOT NULL,
    client_email            TEXT NOT NULL,
    client_phone            TEXT NOT NULL,
    executive_name          TEXT NOT NULL,
    executive_email         TEXT NOT NULL,
    executive_phone         TEXT NOT NULL,
    origin_state            TEXT NOT NULL,
    origin_city             TEXT NOT NULL,
    origin_zip              TEXT NOT NULL,
    destination_state       TEXT NOT NULL,
    destination_city        TEXT NOT NULL,
    destination_zip         TEXT NOT NULL,
    service_type            TEXT NOT NULL,
    equipment_type          TEXT NOT NULL,
    commodity               TEXT NOT NULL,
    weight_lb               NUMERIC(12, 2) NOT NULL,
    length_in               NUMERIC(10, 2),
    width_in                NUMERIC(10, 2),
    height_in               NUMERIC(10, 2),
    packaging_type          TEXT NOT NULL,
    packaging_quantity      INTEGER NOT NULL,
    special_requirements    TEXT,
    source_ip               TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT public_freight_quotes_service_chk CHECK (
        service_type IN ('FTL', 'LTL', 'Intermodal', 'Drayage', 'PTL')
    ),
    CONSTRAINT public_freight_quotes_equipment_chk CHECK (
        equipment_type IN (
            'Dry Van 53''', 'Reefer', 'Flatbed', 'Step Deck', 'Lowboy', 'RGN',
            'Sprinter Van', 'Box Truck', 'Conestoga'
        )
    ),
    CONSTRAINT public_freight_quotes_commodity_chk CHECK (
        commodity IN ('General Cargo', 'Hazmat', 'Reefer', 'Product')
    ),
    CONSTRAINT public_freight_quotes_packaging_chk CHECK (
        packaging_type IN ('Pallet', 'Boxes', 'Skids', 'Drums', 'Crates')
    ),
    CONSTRAINT public_freight_quotes_weight_chk CHECK (weight_lb > 0),
    CONSTRAINT public_freight_quotes_quantity_chk CHECK (packaging_quantity > 0),
    CONSTRAINT public_freight_quotes_validity_chk CHECK (valid_until > issued_at),
    CONSTRAINT public_freight_quotes_dimensions_chk CHECK (
        (
            equipment_type IN ('Dry Van 53''', 'Flatbed', 'Step Deck')
            AND length_in IS NOT NULL
            AND width_in IS NOT NULL
            AND height_in IS NOT NULL
            AND length_in > 0
            AND width_in > 0
            AND height_in > 0
        )
        OR (
            equipment_type NOT IN ('Dry Van 53''', 'Flatbed', 'Step Deck')
            AND (
                (length_in IS NULL AND width_in IS NULL AND height_in IS NULL)
                OR (
                    length_in IS NOT NULL
                    AND width_in IS NOT NULL
                    AND height_in IS NOT NULL
                    AND length_in > 0
                    AND width_in > 0
                    AND height_in > 0
                )
            )
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_public_freight_quotes_created_at
    ON public_freight_quotes (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_public_freight_quotes_client_email
    ON public_freight_quotes (client_email);

INSERT INTO public_quote_locations (state_code, state_name, city, zip_code)
SELECT
    locations.state_code,
    COALESCE(names.state_name, locations.state_code) AS state_name,
    locations.city,
    locations.zip_code
FROM (
    SELECT DISTINCT
        UPPER(TRIM(state_code)) AS state_code,
        INITCAP(LOWER(TRIM(city))) AS city,
        UPPER(TRIM(zip_code)) AS zip_code
    FROM (
        SELECT shipper_state AS state_code, shipper_city AS city, shipper_zipcode AS zip_code
        FROM primus_shipments
        UNION
        SELECT consignee_state, consignee_city, consignee_zipcode
        FROM primus_shipments
    ) AS raw
    WHERE UPPER(TRIM(state_code)) ~ '^[A-Z]{2}$'
      AND TRIM(COALESCE(city, '')) <> ''
      AND TRIM(COALESCE(zip_code, '')) <> ''
      AND char_length(TRIM(zip_code)) BETWEEN 3 AND 12
) AS locations
LEFT JOIN (
    VALUES
        ('AL', 'Alabama'),
        ('AK', 'Alaska'),
        ('AZ', 'Arizona'),
        ('AR', 'Arkansas'),
        ('CA', 'California'),
        ('CO', 'Colorado'),
        ('CT', 'Connecticut'),
        ('DE', 'Delaware'),
        ('DC', 'District of Columbia'),
        ('FL', 'Florida'),
        ('GA', 'Georgia'),
        ('HI', 'Hawaii'),
        ('ID', 'Idaho'),
        ('IL', 'Illinois'),
        ('IN', 'Indiana'),
        ('IA', 'Iowa'),
        ('KS', 'Kansas'),
        ('KY', 'Kentucky'),
        ('LA', 'Louisiana'),
        ('ME', 'Maine'),
        ('MD', 'Maryland'),
        ('MA', 'Massachusetts'),
        ('MI', 'Michigan'),
        ('MN', 'Minnesota'),
        ('MS', 'Mississippi'),
        ('MO', 'Missouri'),
        ('MT', 'Montana'),
        ('NE', 'Nebraska'),
        ('NV', 'Nevada'),
        ('NH', 'New Hampshire'),
        ('NJ', 'New Jersey'),
        ('NM', 'New Mexico'),
        ('NY', 'New York'),
        ('NC', 'North Carolina'),
        ('ND', 'North Dakota'),
        ('OH', 'Ohio'),
        ('OK', 'Oklahoma'),
        ('OR', 'Oregon'),
        ('PA', 'Pennsylvania'),
        ('RI', 'Rhode Island'),
        ('SC', 'South Carolina'),
        ('SD', 'South Dakota'),
        ('TN', 'Tennessee'),
        ('TX', 'Texas'),
        ('UT', 'Utah'),
        ('VT', 'Vermont'),
        ('VA', 'Virginia'),
        ('WA', 'Washington'),
        ('WV', 'West Virginia'),
        ('WI', 'Wisconsin'),
        ('WY', 'Wyoming'),
        ('AB', 'Alberta'),
        ('BC', 'British Columbia'),
        ('MB', 'Manitoba'),
        ('NB', 'New Brunswick'),
        ('NL', 'Newfoundland and Labrador'),
        ('NS', 'Nova Scotia'),
        ('NT', 'Northwest Territories'),
        ('NU', 'Nunavut'),
        ('ON', 'Ontario'),
        ('PE', 'Prince Edward Island'),
        ('QC', 'Quebec'),
        ('QE', 'Quebec'),
        ('SK', 'Saskatchewan'),
        ('YT', 'Yukon'),
        ('DF', 'Ciudad de Mexico')
) AS names(state_code, state_name)
    ON names.state_code = locations.state_code
ON CONFLICT (state_code, city, zip_code) DO NOTHING;
