-- NameValues por orden (para pipeline analytics Outbound).
CREATE TABLE IF NOT EXISTS mintsoft_orders_namevalues_list (
    client_id           integer NOT NULL,
    order_id            integer NOT NULL,
    namevalues_payload  jsonb NOT NULL,
    api_last_seen_at    timestamptz NOT NULL DEFAULT now(),
    db_updated_at       timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (client_id, order_id)
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_namevalues_client
    ON mintsoft_orders_namevalues_list (client_id);
