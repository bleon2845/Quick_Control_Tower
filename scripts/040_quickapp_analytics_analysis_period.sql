DROP TABLE IF EXISTS quickapp_analytics;

CREATE TABLE quickapp_analytics (
    analysis_year INTEGER NOT NULL,
    analysis_month INTEGER NOT NULL,
    services_lines_name TEXT NOT NULL,
    tipo_servicio TEXT NOT NULL,
    estado TEXT NOT NULL,
    invoicing_status TEXT NOT NULL,
    precio_total NUMERIC(18, 2) NOT NULL DEFAULT 0,
    row_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (
        analysis_year,
        analysis_month,
        services_lines_name,
        tipo_servicio,
        estado,
        invoicing_status
    )
);

CREATE INDEX IF NOT EXISTS idx_quickapp_analytics_period
    ON quickapp_analytics (analysis_year DESC, analysis_month DESC);

CREATE INDEX IF NOT EXISTS idx_quickapp_analytics_services_lines_name
    ON quickapp_analytics (services_lines_name);
