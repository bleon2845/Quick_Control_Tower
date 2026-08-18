-- Historial append-only de extracciones Primus Shipments (API).
-- Sirve para validar payload/campos antes de proyectar a Finances.
-- Brokerage operativo sigue en primus_shipments / primus_shipments_analytics (upsert).

CREATE TABLE IF NOT EXISTS primus_api_extract (
    id                      bigserial PRIMARY KEY,
    extract_batch_id        text NOT NULL,
    bol_id                  bigint,
    bol_number              text,
    shipment_mode           text,
    last_status_internal    text,
    last_status_external    text,
    bill_to_amount          numeric(18, 2),
    invoice_amount          numeric(18, 2),
    customer_quote_amount   numeric(18, 2),
    vendor_cost             numeric(18, 2),
    book_date               timestamptz,
    book_date_from          date,
    book_date_to            date,
    user_name               text,
    third_party_name        text,
    payload                 jsonb NOT NULL,
    extracted_at            timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_primus_api_extract_batch
    ON primus_api_extract (extract_batch_id);

CREATE INDEX IF NOT EXISTS idx_primus_api_extract_bol
    ON primus_api_extract (bol_id);

CREATE INDEX IF NOT EXISTS idx_primus_api_extract_book_date
    ON primus_api_extract (book_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_primus_api_extract_extracted_at
    ON primus_api_extract (extracted_at DESC);
