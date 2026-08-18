-- Primus open vs closed partition (lastStatusInternal).
-- Closed are not pursued on daily sync; open drives API bookDateFrom = MIN(book_date).

CREATE TABLE IF NOT EXISTS primus_shipments_open (
    bol_id                  bigint PRIMARY KEY,
    bol_number              text,
    shipment_mode           text,
    last_status_internal    text,
    last_status_external    text,
    bill_to_amount          numeric(18, 2),
    book_date               timestamptz,
    user_name               text,
    third_party_name        text,
    payload                 jsonb NOT NULL,
    synced_at               timestamptz NOT NULL DEFAULT now(),
    db_updated_at           timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_open_book_date
    ON primus_shipments_open (book_date ASC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_open_status
    ON primus_shipments_open (last_status_internal);

CREATE TABLE IF NOT EXISTS primus_shipments_closed (
    bol_id                  bigint PRIMARY KEY,
    bol_number              text,
    shipment_mode           text,
    closed_status           text NOT NULL,
    last_status_internal    text,
    last_status_external    text,
    bill_to_amount          numeric(18, 2),
    book_date               timestamptz,
    user_name               text,
    third_party_name        text,
    payload                 jsonb NOT NULL,
    closed_at               timestamptz NOT NULL DEFAULT now(),
    synced_at               timestamptz NOT NULL DEFAULT now(),
    db_updated_at           timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_closed_status
    ON primus_shipments_closed (closed_status);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_closed_book_date
    ON primus_shipments_closed (book_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_closed_closed_at
    ON primus_shipments_closed (closed_at DESC);
