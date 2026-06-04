CREATE TABLE IF NOT EXISTS budget (
    id BIGSERIAL PRIMARY KEY,
    bl TEXT NOT NULL,
    budget NUMERIC(18, 2) NOT NULL,
    month INT NOT NULL CHECK (month >= 1 AND month <= 12),
    year INT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (bl, year, month)
);

CREATE INDEX IF NOT EXISTS idx_budget_year_month ON budget (year, month);
