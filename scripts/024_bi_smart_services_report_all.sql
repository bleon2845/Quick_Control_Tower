CREATE TABLE IF NOT EXISTS bi_smart_services_report_all (
    id BIGSERIAL PRIMARY KEY,
    fecha_solicitud timestamptz NULL,
    services_lines_name text NULL,
    estado text NULL,
    invoicing_status text NULL,
    row_payload jsonb NOT NULL,
    synced_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_bi_smart_services_report_all_line
    ON bi_smart_services_report_all (services_lines_name);
