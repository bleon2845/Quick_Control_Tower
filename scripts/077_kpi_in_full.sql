CREATE TABLE IF NOT EXISTS kpi_in_full_novedad (
    order_number TEXT NOT NULL,
    sku TEXT NOT NULL,
    customer TEXT NOT NULL DEFAULT '',
    report_date DATE,
    order_date DATE,
    resolution_date DATE,
    issue_type TEXT NOT NULL DEFAULT '',
    responsible TEXT NOT NULL DEFAULT '',
    qty NUMERIC(18, 4),
    cost NUMERIC(18, 4),
    status TEXT NOT NULL DEFAULT '',
    comments TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'excel',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_by TEXT NOT NULL DEFAULT '',
    updated_by TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (order_number, sku),
    CONSTRAINT kpi_in_full_novedad_source_chk CHECK (source IN ('excel', 'manual'))
);

CREATE INDEX IF NOT EXISTS idx_kpi_in_full_novedad_customer
    ON kpi_in_full_novedad (customer);

CREATE INDEX IF NOT EXISTS idx_kpi_in_full_novedad_report_date
    ON kpi_in_full_novedad (report_date DESC);

CREATE INDEX IF NOT EXISTS idx_kpi_in_full_novedad_updated_at
    ON kpi_in_full_novedad (updated_at DESC);
