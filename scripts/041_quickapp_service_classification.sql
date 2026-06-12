CREATE TABLE IF NOT EXISTS quickapp_service_classification (
    analysis_year INTEGER NOT NULL,
    analysis_month INTEGER NOT NULL,
    service_id TEXT NOT NULL,
    fecha_solicitud TIMESTAMPTZ NULL,
    services_lines_name TEXT NOT NULL,
    tipo_servicio TEXT NOT NULL,
    estado TEXT NOT NULL,
    invoicing_status TEXT NOT NULL,
    precio_total NUMERIC(18, 2) NOT NULL DEFAULT 0,
    budget_compliance_bl TEXT NULL,
    budget_compliance_column TEXT NULL,
    included_in_budget_compliance BOOLEAN NOT NULL DEFAULT false,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (analysis_year, analysis_month, service_id)
);

CREATE INDEX IF NOT EXISTS idx_quickapp_service_classification_period
    ON quickapp_service_classification (analysis_year DESC, analysis_month DESC);

CREATE INDEX IF NOT EXISTS idx_quickapp_service_classification_included
    ON quickapp_service_classification (included_in_budget_compliance);
