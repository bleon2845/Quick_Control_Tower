-- Dataset analítico Outbound (post-transformación, listo para KPIs Streamlit).
CREATE TABLE IF NOT EXISTS mintsoft_orders_analytics (
    client_id                   integer NOT NULL,
    order_id                    integer NOT NULL,
    order_item_id               integer NOT NULL DEFAULT 0,

    client_shortname            text,
    order_number                text,
    order_status_name           text,
    order_date                  timestamptz,
    despatch_date               timestamptz,
    required_despatch_date      timestamptz,
    picking_finish_time         timestamptz,
    channel_name                text,
    item_sku                    text,
    item_quantity               numeric,
    ontime                      text,
    cutoff_time_compliance      text,
    processcomplete_days        numeric,
    timestartpicking_days       numeric,
    totaltimepicking_days       numeric,
    timestage_days              numeric,

    analytics_row               jsonb NOT NULL,
    refreshed_at                timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (client_id, order_id, order_item_id)
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_analytics_despatch
    ON mintsoft_orders_analytics (despatch_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_analytics_client
    ON mintsoft_orders_analytics (client_shortname);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_analytics_status
    ON mintsoft_orders_analytics (order_status_name);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_analytics_ontime
    ON mintsoft_orders_analytics (ontime);
