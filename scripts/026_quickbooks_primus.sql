CREATE TABLE IF NOT EXISTS quickbooks (
    num TEXT PRIMARY KEY,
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

CREATE TABLE IF NOT EXISTS primus (
    bol_number TEXT PRIMARY KEY,
    row_data JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_primus_created_at ON primus (created_at DESC);
