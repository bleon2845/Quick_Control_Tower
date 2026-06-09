CREATE TABLE IF NOT EXISTS quickbooks (
    id BIGSERIAL PRIMARY KEY,
    num TEXT NOT NULL,
    date DATE,
    transaction_type TEXT,
    name TEXT,
    memo_description TEXT,
    account TEXT,
    split TEXT,
    amount NUMERIC(18, 2),
    balance NUMERIC(18, 2),
    entity TEXT NOT NULL,
    business_line TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_quickbooks_entity ON quickbooks (entity);
CREATE INDEX IF NOT EXISTS idx_quickbooks_business_line ON quickbooks (business_line);
CREATE INDEX IF NOT EXISTS idx_quickbooks_date ON quickbooks (date);
CREATE INDEX IF NOT EXISTS idx_quickbooks_date_entity ON quickbooks (date, entity);
CREATE INDEX IF NOT EXISTS idx_quickbooks_num ON quickbooks (num);

CREATE TABLE IF NOT EXISTS primus (
    bol_number TEXT PRIMARY KEY,
    row_data JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_primus_created_at ON primus (created_at DESC);

CREATE TABLE IF NOT EXISTS finance_snapshot_meta (
    source TEXT PRIMARY KEY,
    row_count INTEGER NOT NULL DEFAULT 0,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
