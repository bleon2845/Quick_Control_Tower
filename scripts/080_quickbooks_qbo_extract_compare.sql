-- Comparación de prueba: P&L QBO vs registro cargado (quickbooks).
-- No alimenta Finance / Settings ni Analysis.

CREATE TABLE IF NOT EXISTS quickbooks_qbo_extract_compare (
    id BIGSERIAL PRIMARY KEY,
    period_year INTEGER NOT NULL,
    period_month INTEGER NOT NULL,
    entity TEXT NOT NULL,
    match_status TEXT NOT NULL,
    txn_date DATE,
    num TEXT,
    name TEXT,
    transaction_type TEXT,
    qbo_account TEXT,
    upload_account TEXT,
    qbo_amount NUMERIC(18, 2),
    upload_amount NUMERIC(18, 2),
    amount_delta NUMERIC(18, 2),
    qbo_memo TEXT,
    upload_memo TEXT,
    compared_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_qb_qbo_extract_compare_period_entity
    ON quickbooks_qbo_extract_compare (period_year, period_month, entity, match_status);
