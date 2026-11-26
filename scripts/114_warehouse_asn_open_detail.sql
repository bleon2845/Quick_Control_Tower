-- 114_warehouse_asn_open_detail.sql
-- Propósito: conservar el detalle completo del ASN abierto.
--   Cabecera, línea, valores, asignaciones y series.
-- Riesgo: bajo. Agrega columnas y tablas. No toca los ASN cerrados.
-- Reversa:
--   DROP VIEW IF EXISTS warehouse.asn_open_allocation_pool;
--   DROP VIEW IF EXISTS warehouse.asn_open_allocation_serial;
--   DROP VIEW IF EXISTS warehouse.asn_open_item_allocation;
--   DROP VIEW IF EXISTS warehouse.asn_open_item_name_value;
--   DROP TABLE IF EXISTS staging.asn_open_allocation_pool;
--   DROP TABLE IF EXISTS staging.asn_open_allocation_serial;
--   DROP TABLE IF EXISTS staging.asn_open_item_allocation;
--   DROP TABLE IF EXISTS staging.asn_open_item_name_value;
--   ALTER TABLE staging.asn_open_line
--     DROP COLUMN IF EXISTS client_short_name,
--     DROP COLUMN IF EXISTS supplier,
--     DROP COLUMN IF EXISTS product_supplier_id,
--     DROP COLUMN IF EXISTS product_supplier,
--     DROP COLUMN IF EXISTS estimated_time_to_dock_at,
--     DROP COLUMN IF EXISTS warehouse_booked_at,
--     DROP COLUMN IF EXISTS booked_in_at,
--     DROP COLUMN IF EXISTS comments,
--     DROP COLUMN IF EXISTS goods_in_type,
--     DROP COLUMN IF EXISTS quantity,
--     DROP COLUMN IF EXISTS status_colour,
--     DROP COLUMN IF EXISTS status_text_colour,
--     DROP COLUMN IF EXISTS status_id,
--     DROP COLUMN IF EXISTS status_updated_at,
--     DROP COLUMN IF EXISTS status_updated_by,
--     DROP COLUMN IF EXISTS asn_status_id,
--     DROP COLUMN IF EXISTS shipped,
--     DROP COLUMN IF EXISTS hours_logged,
--     DROP COLUMN IF EXISTS warehouse_id,
--     DROP COLUMN IF EXISTS mintsoft_client_id,
--     DROP COLUMN IF EXISTS source_updated_at,
--     DROP COLUMN IF EXISTS source_updated_by,
--     DROP COLUMN IF EXISTS product_id,
--     DROP COLUMN IF EXISTS quantity_booked,
--     DROP COLUMN IF EXISTS on_order,
--     DROP COLUMN IF EXISTS sscc_number,
--     DROP COLUMN IF EXISTS item_complete,
--     DROP COLUMN IF EXISTS item_comments,
--     DROP COLUMN IF EXISTS source_line_id,
--     DROP COLUMN IF EXISTS ean,
--     DROP COLUMN IF EXISTS upc,
--     DROP COLUMN IF EXISTS product_name,
--     DROP COLUMN IF EXISTS has_serial_number,
--     DROP COLUMN IF EXISTS has_expiry_date,
--     DROP COLUMN IF EXISTS has_batch_number,
--     DROP COLUMN IF EXISTS product_image_url,
--     DROP COLUMN IF EXISTS item_updated_at,
--     DROP COLUMN IF EXISTS item_updated_by;

ALTER TABLE staging.asn_open_line
    ADD COLUMN IF NOT EXISTS client_short_name TEXT,
    ADD COLUMN IF NOT EXISTS supplier TEXT,
    ADD COLUMN IF NOT EXISTS product_supplier_id BIGINT,
    ADD COLUMN IF NOT EXISTS product_supplier TEXT,
    ADD COLUMN IF NOT EXISTS estimated_time_to_dock_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS warehouse_booked_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS booked_in_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS comments TEXT,
    ADD COLUMN IF NOT EXISTS goods_in_type TEXT,
    ADD COLUMN IF NOT EXISTS quantity NUMERIC(14, 2),
    ADD COLUMN IF NOT EXISTS status_colour TEXT,
    ADD COLUMN IF NOT EXISTS status_text_colour TEXT,
    ADD COLUMN IF NOT EXISTS status_id BIGINT,
    ADD COLUMN IF NOT EXISTS status_updated_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS status_updated_by TEXT,
    ADD COLUMN IF NOT EXISTS asn_status_id BIGINT,
    ADD COLUMN IF NOT EXISTS shipped BOOLEAN,
    ADD COLUMN IF NOT EXISTS hours_logged NUMERIC(12, 2),
    ADD COLUMN IF NOT EXISTS warehouse_id BIGINT,
    ADD COLUMN IF NOT EXISTS mintsoft_client_id BIGINT,
    ADD COLUMN IF NOT EXISTS source_updated_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS source_updated_by TEXT,
    ADD COLUMN IF NOT EXISTS product_id BIGINT,
    ADD COLUMN IF NOT EXISTS quantity_booked NUMERIC(14, 2),
    ADD COLUMN IF NOT EXISTS on_order NUMERIC(14, 2),
    ADD COLUMN IF NOT EXISTS sscc_number TEXT,
    ADD COLUMN IF NOT EXISTS item_complete BOOLEAN,
    ADD COLUMN IF NOT EXISTS item_comments TEXT,
    ADD COLUMN IF NOT EXISTS source_line_id TEXT,
    ADD COLUMN IF NOT EXISTS ean TEXT,
    ADD COLUMN IF NOT EXISTS upc TEXT,
    ADD COLUMN IF NOT EXISTS product_name TEXT,
    ADD COLUMN IF NOT EXISTS has_serial_number BOOLEAN,
    ADD COLUMN IF NOT EXISTS has_expiry_date BOOLEAN,
    ADD COLUMN IF NOT EXISTS has_batch_number BOOLEAN,
    ADD COLUMN IF NOT EXISTS product_image_url TEXT,
    ADD COLUMN IF NOT EXISTS item_updated_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS item_updated_by TEXT;

CREATE TABLE IF NOT EXISTS staging.asn_open_item_name_value (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_id INTEGER NOT NULL,
    asn_id BIGINT NOT NULL,
    asn_item_id BIGINT NOT NULL,
    ordinal INTEGER NOT NULL,
    name_value_id BIGINT,
    name TEXT,
    value TEXT,
    source_updated_at TIMESTAMPTZ,
    source_updated_by TEXT,
    CONSTRAINT ux_asn_open_name_value UNIQUE (client_id, asn_id, asn_item_id, ordinal),
    CONSTRAINT fk_asn_open_name_value_line
        FOREIGN KEY (client_id, asn_id, asn_item_id)
        REFERENCES staging.asn_open_line (client_id, asn_id, asn_item_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_asn_open_name_value_line
    ON staging.asn_open_item_name_value (client_id, asn_id, asn_item_id);

CREATE TABLE IF NOT EXISTS staging.asn_open_item_allocation (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_id INTEGER NOT NULL,
    asn_id BIGINT NOT NULL,
    asn_item_id BIGINT NOT NULL,
    ordinal INTEGER NOT NULL,
    allocation_id BIGINT,
    allocation_asn_item_id BIGINT,
    quantity NUMERIC(14, 2),
    location_id BIGINT,
    expiry_at TIMESTAMPTZ,
    batch_no TEXT,
    serial_no TEXT,
    complete BOOLEAN,
    robot_putaway BOOLEAN,
    storage_item_id BIGINT,
    product_id BIGINT,
    sku TEXT,
    putaway_override_comment TEXT,
    source_updated_at TIMESTAMPTZ,
    source_updated_by TEXT,
    CONSTRAINT ux_asn_open_allocation UNIQUE (client_id, asn_id, asn_item_id, ordinal),
    CONSTRAINT fk_asn_open_allocation_line
        FOREIGN KEY (client_id, asn_id, asn_item_id)
        REFERENCES staging.asn_open_line (client_id, asn_id, asn_item_id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_asn_open_allocation_line
    ON staging.asn_open_item_allocation (client_id, asn_id, asn_item_id);

CREATE TABLE IF NOT EXISTS staging.asn_open_allocation_serial (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_id INTEGER NOT NULL,
    asn_id BIGINT NOT NULL,
    asn_item_id BIGINT NOT NULL,
    allocation_ordinal INTEGER NOT NULL,
    ordinal INTEGER NOT NULL,
    allocation_serial_id BIGINT,
    serial_no TEXT,
    is_unexpected BOOLEAN,
    is_claimed_from_pool BOOLEAN,
    source_updated_at TIMESTAMPTZ,
    source_updated_by TEXT,
    CONSTRAINT ux_asn_open_allocation_serial
        UNIQUE (client_id, asn_id, asn_item_id, allocation_ordinal, ordinal),
    CONSTRAINT fk_asn_open_allocation_serial_line
        FOREIGN KEY (client_id, asn_id, asn_item_id)
        REFERENCES staging.asn_open_line (client_id, asn_id, asn_item_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS staging.asn_open_allocation_pool (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_id INTEGER NOT NULL,
    asn_id BIGINT NOT NULL,
    asn_item_id BIGINT NOT NULL,
    allocation_ordinal INTEGER NOT NULL,
    ordinal INTEGER NOT NULL,
    serial_no TEXT NOT NULL,
    CONSTRAINT ux_asn_open_allocation_pool
        UNIQUE (client_id, asn_id, asn_item_id, allocation_ordinal, ordinal),
    CONSTRAINT fk_asn_open_allocation_pool_line
        FOREIGN KEY (client_id, asn_id, asn_item_id)
        REFERENCES staging.asn_open_line (client_id, asn_id, asn_item_id)
        ON DELETE CASCADE
);

CREATE OR REPLACE VIEW warehouse.asn_open AS
SELECT
    id,
    client_id,
    asn_id,
    asn_item_id,
    status_name,
    po_reference,
    sku,
    quantity_expected,
    quantity_received,
    expected_delivery_at,
    extracted_at,
    created_at,
    updated_at,
    client_short_name,
    supplier,
    product_supplier_id,
    product_supplier,
    estimated_time_to_dock_at,
    warehouse_booked_at,
    booked_in_at,
    comments,
    goods_in_type,
    quantity,
    status_colour,
    status_text_colour,
    status_id,
    status_updated_at,
    status_updated_by,
    asn_status_id,
    shipped,
    hours_logged,
    warehouse_id,
    mintsoft_client_id,
    source_updated_at,
    source_updated_by,
    product_id,
    quantity_booked,
    on_order,
    sscc_number,
    item_complete,
    item_comments,
    source_line_id,
    ean,
    upc,
    product_name,
    has_serial_number,
    has_expiry_date,
    has_batch_number,
    product_image_url,
    item_updated_at,
    item_updated_by
FROM staging.asn_open_line;

CREATE OR REPLACE VIEW warehouse.asn_open_item_name_value AS
SELECT
    id,
    client_id,
    asn_id,
    asn_item_id,
    ordinal,
    name_value_id,
    name,
    value,
    source_updated_at,
    source_updated_by
FROM staging.asn_open_item_name_value;

CREATE OR REPLACE VIEW warehouse.asn_open_item_allocation AS
SELECT
    id,
    client_id,
    asn_id,
    asn_item_id,
    ordinal,
    allocation_id,
    allocation_asn_item_id,
    quantity,
    location_id,
    expiry_at,
    batch_no,
    serial_no,
    complete,
    robot_putaway,
    storage_item_id,
    product_id,
    sku,
    putaway_override_comment,
    source_updated_at,
    source_updated_by
FROM staging.asn_open_item_allocation;

CREATE OR REPLACE VIEW warehouse.asn_open_allocation_serial AS
SELECT
    id,
    client_id,
    asn_id,
    asn_item_id,
    allocation_ordinal,
    ordinal,
    allocation_serial_id,
    serial_no,
    is_unexpected,
    is_claimed_from_pool,
    source_updated_at,
    source_updated_by
FROM staging.asn_open_allocation_serial;

CREATE OR REPLACE VIEW warehouse.asn_open_allocation_pool AS
SELECT
    id,
    client_id,
    asn_id,
    asn_item_id,
    allocation_ordinal,
    ordinal,
    serial_no
FROM staging.asn_open_allocation_pool;
