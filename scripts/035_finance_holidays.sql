CREATE TABLE IF NOT EXISTS finance_holidays (
    holiday_date DATE PRIMARY KEY,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_finance_holidays_year
    ON finance_holidays (EXTRACT(YEAR FROM holiday_date));
