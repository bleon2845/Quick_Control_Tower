CREATE TABLE IF NOT EXISTS finance_closed_month (
    year INT NOT NULL,
    month INT NOT NULL,
    closed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    closed_by TEXT,
    PRIMARY KEY (year, month),
    CONSTRAINT finance_closed_month_month_chk CHECK (month BETWEEN 1 AND 12)
);
