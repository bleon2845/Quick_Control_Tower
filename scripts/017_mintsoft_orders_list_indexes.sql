CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_list_order_number
    ON mintsoft_orders_list (order_number);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_list_status
    ON mintsoft_orders_list (order_status_name);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_list_despatch
    ON mintsoft_orders_list (despatch_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_list_client
    ON mintsoft_orders_list (client_short_name);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_list_api_seen
    ON mintsoft_orders_list (api_last_seen_at DESC);
