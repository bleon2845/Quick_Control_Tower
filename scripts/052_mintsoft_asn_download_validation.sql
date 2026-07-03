-- Snapshot plano de descarga ASN Mintsoft (diagnóstico filtros API / estado / fechas).
CREATE TABLE IF NOT EXISTS mintsoft_asn_download_validation (
    id BIGSERIAL PRIMARY KEY,
    validation_run_id UUID NOT NULL,
    api_client_seq INT NOT NULL,
    client_id INT NOT NULL,
    asn_id BIGINT NOT NULL,
    asn_item_id INT NOT NULL DEFAULT 0,
    po_reference TEXT,
    asn_status_id INT,
    asn_status_name TEXT,
    booked_in_date TIMESTAMPTZ,
    estimated_delivery TIMESTAMPTZ,
    estimated_time_to_dock TIMESTAMPTZ,
    warehouse_booked_date TIMESTAMPTZ,
    last_updated TIMESTAMPTZ,
    goods_in_type TEXT,
    shipped BOOLEAN,
    item_complete BOOLEAN,
    mintsoft_clientid INT,
    client_short_name TEXT,
    requested_client_id INT,
    warehouse_id INT,
    warehouse_name TEXT,
    supplier TEXT,
    item_sku TEXT,
    item_name TEXT,
    quantity_expected NUMERIC(18, 4),
    quantity_booked NUMERIC(18, 4),
    quantity_received NUMERIC(18, 4),
    downloaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_dl_val_run
    ON mintsoft_asn_download_validation (validation_run_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_dl_val_client_seq
    ON mintsoft_asn_download_validation (api_client_seq);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_dl_val_client_id
    ON mintsoft_asn_download_validation (client_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_dl_val_asn_id
    ON mintsoft_asn_download_validation (asn_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_dl_val_asn_status
    ON mintsoft_asn_download_validation (asn_status_name);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_dl_val_booked_in
    ON mintsoft_asn_download_validation (booked_in_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_dl_val_po_reference
    ON mintsoft_asn_download_validation (po_reference);
