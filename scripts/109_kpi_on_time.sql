-- Customer KPI On Time justifications (Outbound + Inbound). PK: stream + order.
CREATE TABLE IF NOT EXISTS kpi_on_time_novedad (
    stream TEXT NOT NULL,
    order_number TEXT NOT NULL,
    customer TEXT NOT NULL DEFAULT '',
    report_date DATE,
    order_date DATE,
    event_date DATE,
    resolution_date DATE,
    issue_type TEXT NOT NULL DEFAULT '',
    responsible TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT '',
    comments TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'excel',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_by TEXT NOT NULL DEFAULT '',
    updated_by TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (stream, order_number),
    CONSTRAINT kpi_on_time_novedad_stream_chk CHECK (stream IN ('outbound', 'inbound')),
    CONSTRAINT kpi_on_time_novedad_source_chk CHECK (source IN ('excel', 'manual'))
);

CREATE INDEX IF NOT EXISTS idx_kpi_on_time_novedad_customer
    ON kpi_on_time_novedad (stream, customer);

CREATE INDEX IF NOT EXISTS idx_kpi_on_time_novedad_report_date
    ON kpi_on_time_novedad (report_date DESC);

CREATE INDEX IF NOT EXISTS idx_kpi_on_time_novedad_updated_at
    ON kpi_on_time_novedad (updated_at DESC);
