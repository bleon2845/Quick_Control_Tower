-- Dataset analítico Inbound (post-transformación, listo para KPIs Streamlit).
CREATE TABLE IF NOT EXISTS mintsoft_asn_analytics (
    client_id               integer NOT NULL,
    asn_id                  integer NOT NULL,
    asn_item_id             integer NOT NULL DEFAULT 0,

    client_shortname        text,
    po_reference            text,
    asn_status              text,
    booked_in_date          timestamptz,
    estimated_delivery      timestamptz,
    estimated_time_to_dock  timestamptz,
    type                    text,
    on_time                 text,
    days_process            numeric,
    sku                     text,
    quantity_expected       numeric,
    quantity_booked         numeric,
    quantity_received       numeric,
    received_pct            numeric,

    analytics_row           jsonb NOT NULL,
    refreshed_at            timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (client_id, asn_id, asn_item_id)
);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_analytics_booked_in
    ON mintsoft_asn_analytics (booked_in_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_analytics_client
    ON mintsoft_asn_analytics (client_shortname);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_analytics_type
    ON mintsoft_asn_analytics (type);
