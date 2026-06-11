CREATE TABLE IF NOT EXISTS primus_analytics (
    mode TEXT NOT NULL,
    current_status TEXT NOT NULL,
    columna_resumen TEXT NOT NULL,
    billto_amount NUMERIC(18, 2) NOT NULL DEFAULT 0,
    row_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (mode, current_status, columna_resumen)
);

CREATE INDEX IF NOT EXISTS idx_primus_analytics_mode ON primus_analytics (mode);
CREATE INDEX IF NOT EXISTS idx_primus_analytics_columna_resumen ON primus_analytics (columna_resumen);
