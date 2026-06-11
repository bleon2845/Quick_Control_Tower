CREATE TABLE IF NOT EXISTS quickapp_analytics (
    services_lines_name TEXT NOT NULL,
    tipo_servicio TEXT NOT NULL,
    estado TEXT NOT NULL,
    invoicing_status TEXT NOT NULL,
    precio_total NUMERIC(18, 2) NOT NULL DEFAULT 0,
    row_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (services_lines_name, tipo_servicio, estado, invoicing_status)
);

CREATE INDEX IF NOT EXISTS idx_quickapp_analytics_services_lines_name
    ON quickapp_analytics (services_lines_name);

CREATE INDEX IF NOT EXISTS idx_quickapp_analytics_tipo_servicio
    ON quickapp_analytics (tipo_servicio);
