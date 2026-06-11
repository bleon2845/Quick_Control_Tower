CREATE TABLE IF NOT EXISTS quotes_consolidated (
    id BIGSERIAL PRIMARY KEY,
    business_line TEXT NOT NULL,
    year INT NOT NULL CHECK (year >= 2000),
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    month_label TEXT NOT NULL DEFAULT '',
    quote_date DATE,
    email_subject TEXT NOT NULL DEFAULT '',
    customer TEXT NOT NULL DEFAULT '',
    bdm TEXT NOT NULL DEFAULT '',
    origin TEXT NOT NULL DEFAULT '',
    destination TEXT NOT NULL DEFAULT '',
    type_of_vehicle TEXT,
    quote_or_id TEXT,
    rate NUMERIC(18, 2) NOT NULL DEFAULT 0,
    cost NUMERIC(18, 2) NOT NULL DEFAULT 0,
    profit NUMERIC(18, 2) NOT NULL DEFAULT 0,
    profit_pct NUMERIC(9, 4),
    status TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '',
    comments TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_quotes_consolidated_year_month
    ON quotes_consolidated (year, month);

CREATE INDEX IF NOT EXISTS idx_quotes_consolidated_bl_year_month
    ON quotes_consolidated (business_line, year, month);

CREATE INDEX IF NOT EXISTS idx_quotes_consolidated_customer
    ON quotes_consolidated (customer, year, month);

CREATE INDEX IF NOT EXISTS idx_quotes_consolidated_bdm
    ON quotes_consolidated (bdm, year, month);
