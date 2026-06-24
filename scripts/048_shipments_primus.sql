CREATE TABLE IF NOT EXISTS shipments_primus (
    bol_number TEXT PRIMARY KEY,
    row_data JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_shipments_primus_created_at
    ON shipments_primus (created_at DESC);
