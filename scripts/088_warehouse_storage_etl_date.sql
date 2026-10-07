-- Daily Storage snapshot history keyed by ETL date (Colombia).

ALTER TABLE warehouse_storage_location
    ADD COLUMN IF NOT EXISTS etl_date date;

UPDATE warehouse_storage_location
SET etl_date = COALESCE(
    etl_date,
    ((captured_at AT TIME ZONE 'UTC') AT TIME ZONE 'America/Bogota')::date,
    CURRENT_DATE
)
WHERE etl_date IS NULL;

CREATE INDEX IF NOT EXISTS idx_warehouse_storage_etl_date
    ON warehouse_storage_location (etl_date, client_shortname);
