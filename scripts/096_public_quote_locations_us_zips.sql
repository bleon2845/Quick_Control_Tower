CREATE TABLE IF NOT EXISTS public_quote_catalog_meta (
    catalog_name TEXT PRIMARY KEY,
    loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_public_quote_locations_zip
    ON public_quote_locations (enabled, state_code, zip_code);
