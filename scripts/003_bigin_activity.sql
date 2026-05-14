-- Quick Control Tower — actividades Bigin (llamadas, tareas, reuniones/eventos, etc.)
-- Misma BD que DATABASE_URL. Ejecutar con psql o vía schema_bootstrap en el ETL.

CREATE TABLE IF NOT EXISTS bigin_activity (
    activity_module          text        NOT NULL,
    zoho_id                  text        NOT NULL,

    subject                  text,
    status                   text,
    owner_name               text,
    priority                 text,
    created_time             timestamptz,
    modified_time            timestamptz,
    start_time               timestamptz,
    end_time                 timestamptz,
    description              text,

    payload                  jsonb       NOT NULL DEFAULT '{}'::jsonb,
    db_updated_at            timestamptz NOT NULL DEFAULT now(),

    PRIMARY KEY (activity_module, zoho_id)
);

CREATE INDEX IF NOT EXISTS idx_bigin_activity_status
    ON bigin_activity (status);

CREATE INDEX IF NOT EXISTS idx_bigin_activity_module
    ON bigin_activity (activity_module);

CREATE INDEX IF NOT EXISTS idx_bigin_activity_created_time
    ON bigin_activity (created_time DESC);

-- Columnas adicionales por módulo Zoho: se crean en runtime con
-- ALTER TABLE ... ADD COLUMN IF NOT EXISTS (lista BIGIN_ACTIVITY_PROMOTED_COLUMNS / defaults en código).

CREATE INDEX IF NOT EXISTS idx_bigin_activity_modified_time
    ON bigin_activity (modified_time DESC);
