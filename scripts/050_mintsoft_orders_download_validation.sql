CREATE TABLE IF NOT EXISTS mintsoft_orders_download_validation (
    id BIGSERIAL PRIMARY KEY,
    validation_run_id UUID NOT NULL,
    api_page INT NOT NULL,
    client_id INT NOT NULL,
    order_id BIGINT NOT NULL,
    order_item_id INT NOT NULL DEFAULT 0,
    order_number TEXT,
    order_status_id INT,
    order_status_name TEXT,
    order_date TIMESTAMPTZ,
    despatch_date TIMESTAMPTZ,
    required_despatch_date TIMESTAMPTZ,
    picking_finish_time TIMESTAMPTZ,
    mintsoft_clientid INT,
    client_short_name TEXT,
    requested_client_id INT,
    channel_name TEXT,
    warehouse_id INT,
    external_order_reference TEXT,
    firstname TEXT,
    company_name TEXT,
    postcode TEXT,
    town TEXT,
    item_sku TEXT,
    item_quantity NUMERIC(18, 4),
    item_productid INT,
    courier_service_id INT,
    total_items NUMERIC(18, 4),
    downloaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_dl_val_run
    ON mintsoft_orders_download_validation (validation_run_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_dl_val_api_page
    ON mintsoft_orders_download_validation (api_page);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_dl_val_client_id
    ON mintsoft_orders_download_validation (client_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_dl_val_order_id
    ON mintsoft_orders_download_validation (order_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_dl_val_order_status
    ON mintsoft_orders_download_validation (order_status_name);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_dl_val_order_number
    ON mintsoft_orders_download_validation (order_number);
