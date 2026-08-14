-- Primus API Bookings / Shipments (GET /api/v1/book). ETL ultimos 3 dias.
CREATE TABLE IF NOT EXISTS primus_shipments (
    bol_id                  bigint PRIMARY KEY,
    bol_number              text,
    bol_prefix              text,
    bol_document_url        text,
    shipment_mode           text,
    book_date               timestamptz,
    total_weight            numeric,
    total_pieces            numeric,
    uom                     text,
    shipper_name            text,
    shipper_city            text,
    shipper_state           text,
    shipper_zipcode         text,
    consignee_name          text,
    consignee_city          text,
    consignee_state         text,
    consignee_zipcode       text,
    vendor_name             text,
    vendor_scac             text,
    vendor_pro              text,
    vendor_cost             numeric,
    vendor_quote_number     text,
    last_status_internal    text,
    last_status_external    text,
    user_name               text,
    created_from            text,
    category                text,
    invoiced                boolean,
    cost_quote_id           bigint,
    customer_quote_number   text,
    book_date_from          date,
    book_date_to            date,
    payload                 jsonb NOT NULL,
    synced_at               timestamptz NOT NULL DEFAULT now(),
    db_updated_at           timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_book_date
    ON primus_shipments (book_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_bol_number
    ON primus_shipments (bol_number);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_vendor_scac
    ON primus_shipments (vendor_scac);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_shipment_mode
    ON primus_shipments (shipment_mode);
