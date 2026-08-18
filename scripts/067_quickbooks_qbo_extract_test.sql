-- Tabla de prueba: extracción QuickBooks Online (Profit and Loss).
-- No alimenta el pipeline de Finance / Settings.

CREATE TABLE IF NOT EXISTS quickbooks_qbo_extract_test (
    id BIGSERIAL PRIMARY KEY,
    entity TEXT NOT NULL,
    realm_id TEXT NOT NULL,
    report_name TEXT NOT NULL,
    start_date DATE,
    end_date DATE,
    row_type TEXT,
    account TEXT,
    txn_date DATE,
    transaction_type TEXT,
    num TEXT,
    name TEXT,
    memo_description TEXT,
    split TEXT,
    period_label TEXT,
    amount NUMERIC(18, 2),
    balance NUMERIC(18, 2),
    qbo_txn_id TEXT,
    raw_row JSONB,
    extracted_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_qb_qbo_extract_test_entity_report_period
    ON quickbooks_qbo_extract_test (entity, report_name, start_date, end_date);

CREATE INDEX IF NOT EXISTS idx_qb_qbo_extract_test_extracted_at
    ON quickbooks_qbo_extract_test (extracted_at DESC);
