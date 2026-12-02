-- Propósito: renombrar source_created_at → fecha_solicitud e índice,
--   igual que services/etl/schema_bootstrap.py::_migrate_bi_smart_fecha_solicitud.
-- Riesgo: bajo. Solo afecta bi_smart_services_report_all si aún tiene el nombre viejo.
-- Reversa:
--   ALTER TABLE bi_smart_services_report_all RENAME COLUMN fecha_solicitud TO source_created_at;
--   (solo si se hizo el rename)

DO $$
BEGIN
    IF to_regclass('public.bi_smart_services_report_all') IS NULL THEN
        RETURN;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'bi_smart_services_report_all'
          AND column_name = 'source_created_at'
    )
    AND NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'bi_smart_services_report_all'
          AND column_name = 'fecha_solicitud'
    ) THEN
        ALTER TABLE bi_smart_services_report_all
            RENAME COLUMN source_created_at TO fecha_solicitud;
    END IF;

    DROP INDEX IF EXISTS idx_bi_smart_services_report_all_created_at;

    -- Igual que el código: el índice solo se crea si la columna existe.
    IF EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'bi_smart_services_report_all'
          AND column_name = 'fecha_solicitud'
    ) THEN
        CREATE INDEX IF NOT EXISTS idx_bi_smart_services_report_all_fecha_solicitud
            ON bi_smart_services_report_all (fecha_solicitud DESC NULLS LAST);
    END IF;
END
$$;
