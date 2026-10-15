-- Manual catalog of Mintsoft GET /api/Warehouse/{id}/Location/ALL.
-- Not scheduled. Refresh runs from the Storage page.

CREATE TABLE IF NOT EXISTS warehouse_location (
    warehouse_id integer NOT NULL,
    mintsoft_id integer NOT NULL,
    name text NOT NULL,
    location_name text,
    simple_location_name text,
    location_type_id integer,
    pick_sequence integer,
    last_updated timestamptz,
    last_updated_by text,
    captured_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (warehouse_id, mintsoft_id)
);

CREATE INDEX IF NOT EXISTS idx_warehouse_location_name
    ON warehouse_location (warehouse_id, name);
