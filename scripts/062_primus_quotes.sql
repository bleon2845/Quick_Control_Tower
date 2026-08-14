-- Primus API Cost Quotes (GET /api/v1/database/costquote). ETL ultimos 3 dias.
CREATE TABLE IF NOT EXISTS primus_quotes (
    cost_quote_id           bigint PRIMARY KEY,
    customer_quote_id       bigint,
    quote_number            text,
    quote_date              date,
    total                   numeric,
    origin_zipcode          text,
    destination_zipcode     text,
    total_pieces            text,
    total_weight            numeric,
    uom                     text,
    vendor_name             text,
    vendor_scac             text,
    vendor_service_level    text,
    vendor_rate_type        text,
    vendor_transit_days     text,
    quote_url               text,
    date_from               date,
    date_to                 date,
    payload                 jsonb NOT NULL,
    synced_at               timestamptz NOT NULL DEFAULT now(),
    db_updated_at           timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_primus_quotes_quote_date
    ON primus_quotes (quote_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_primus_quotes_quote_number
    ON primus_quotes (quote_number);

CREATE INDEX IF NOT EXISTS idx_primus_quotes_vendor_scac
    ON primus_quotes (vendor_scac);
