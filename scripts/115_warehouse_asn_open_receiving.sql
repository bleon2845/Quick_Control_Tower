-- 115_warehouse_asn_open_receiving.sql
-- Propósito: quitar del ASN abierto los campos que no se usan en Receiving.
--   El payload de raw conserva el origen. La vista deja de exponerlos.
-- Riesgo: bajo. Solo borra columnas de staging.asn_open_line.
-- Reversa: volver a agregar las columnas en staging.asn_open_line y recrear warehouse.asn_open.

DROP VIEW IF EXISTS warehouse.asn_open;

ALTER TABLE staging.asn_open_line
    DROP COLUMN IF EXISTS item_updated_by,
    DROP COLUMN IF EXISTS item_updated_at,
    DROP COLUMN IF EXISTS source_line_id,
    DROP COLUMN IF EXISTS item_comments,
    DROP COLUMN IF EXISTS item_complete,
    DROP COLUMN IF EXISTS hours_logged,
    DROP COLUMN IF EXISTS shipped,
    DROP COLUMN IF EXISTS status_text_colour,
    DROP COLUMN IF EXISTS status_colour,
    DROP COLUMN IF EXISTS asn_status_id;

CREATE VIEW warehouse.asn_open AS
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
    status_id,
    status_updated_at,
    status_updated_by,
    warehouse_id,
    mintsoft_client_id,
    source_updated_at,
    source_updated_by,
    product_id,
    quantity_booked,
    on_order,
    sscc_number,
    ean,
    upc,
    product_name,
    has_serial_number,
    has_expiry_date,
    has_batch_number,
    product_image_url
FROM staging.asn_open_line;

COMMENT ON VIEW warehouse.asn_open IS
    'ASN abiertos que expone el módulo warehouse.';
