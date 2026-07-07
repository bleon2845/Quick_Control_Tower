-- Operational Overview: snapshot Mintsoft Order/List (OrderDate últimos N días).
CREATE TABLE IF NOT EXISTS mintsoft_orders_new (
    id BIGSERIAL PRIMARY KEY,
    sync_run_id UUID NOT NULL,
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

    row_payload JSONB NOT NULL,
    downloaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_new_run
    ON mintsoft_orders_new (sync_run_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_new_client_id
    ON mintsoft_orders_new (client_id);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_new_order_date
    ON mintsoft_orders_new (order_date);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_new_order_status
    ON mintsoft_orders_new (order_status_name);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_new_order_number
    ON mintsoft_orders_new (order_number);
