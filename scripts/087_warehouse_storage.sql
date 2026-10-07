-- Monthly snapshot of Mintsoft ProductsInLocationReport for Storage billing.

CREATE TABLE IF NOT EXISTS warehouse_storage_location (
    analysis_year integer NOT NULL,
    analysis_month integer NOT NULL,
    client_id integer,
    client_shortname text NOT NULL,
    warehouse text,
    location text NOT NULL,
    location_type text,
    type text NOT NULL,
    product_in_location_id integer NOT NULL,
    sku text NOT NULL,
    product_name text,
    quantity numeric,
    pallet_sizes text,
    occupancy_pct numeric,
    qty_pallets numeric,
    captured_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (analysis_year, analysis_month, client_id, product_in_location_id)
);

CREATE INDEX IF NOT EXISTS idx_warehouse_storage_month
    ON warehouse_storage_location (analysis_year, analysis_month, client_shortname);

CREATE INDEX IF NOT EXISTS idx_warehouse_storage_sku
    ON warehouse_storage_location (sku);
