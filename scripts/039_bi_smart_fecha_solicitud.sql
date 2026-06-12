-- Renombra source_created_at → fecha_solicitud (Fecha de Solicitud en BI Smart).
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'bi_smart_services_report_all'
          AND column_name = 'source_created_at'
    ) AND NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'bi_smart_services_report_all'
          AND column_name = 'fecha_solicitud'
    ) THEN
        ALTER TABLE bi_smart_services_report_all
            RENAME COLUMN source_created_at TO fecha_solicitud;
    END IF;
END $$;

DROP INDEX IF EXISTS idx_bi_smart_services_report_all_created_at;

CREATE INDEX IF NOT EXISTS idx_bi_smart_services_report_all_fecha_solicitud
    ON bi_smart_services_report_all (fecha_solicitud DESC NULLS LAST);
