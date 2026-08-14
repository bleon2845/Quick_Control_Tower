-- Primus shipments analytics (transform desde primus_shipments + payload JSONB).
CREATE TABLE IF NOT EXISTS primus_shipments_analytics (
    bol_id                      bigint PRIMARY KEY,

    bol_number                  text,
    bol_document_url            text,
    shipment_mode               text,
    total_weight                numeric,
    total_pieces                numeric,
    uom                         text,
    shipper_name                text,
    shipper_city                text,
    shipper_state               text,
    consignee_name              text,
    consignee_city              text,
    consignee_state             text,
    vendor_name                 text,
    vendor_cost                   numeric,
    user_name                   text,
    created_from                text,
    category                    text,

    status                      text,

    pickup_type                 text,
    pickup_time_from            text,
    pickup_time_to              text,
    pickup_appointment_date     text,

    delivery_time_from          text,
    delivery_time_to            text,
    delivery_appointment_date   text,

    track_book_date             timestamptz,
    dispatch_date               timestamptz,
    pickup_date_actual          timestamptz,
    delivery_date_actual        timestamptz,
    track_last_status_external  text,
    track_last_status_internal  text,
    pickup_date_estimated       date,
    delivery_date_estimated     date,

    gp_actual                   numeric,
    invoiced                    boolean,
    gp_estimated                numeric,
    cost_quote_id               bigint,
    invoice_paid                boolean,
    invoice_amount              numeric,
    cost_quote_amount           numeric,
    cost_quote_number           bigint,
    customer_quote_id           bigint,
    profit_usd_actual           numeric,
    profit_usd_estimated        numeric,
    customer_quote_amount       numeric,
    customer_quote_number       text,

    book_date_from              date,
    book_date_to                date,
    db_updated_at               timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_analytics_status
    ON primus_shipments_analytics (status);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_analytics_track_book_date
    ON primus_shipments_analytics (track_book_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_analytics_delivery_date_estimated
    ON primus_shipments_analytics (delivery_date_estimated DESC NULLS LAST);
