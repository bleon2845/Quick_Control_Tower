-- Quick Control Tower — tabla de deals Bigin (KPI + JSONB)
-- Ejecutar contra la MISMA base que DATABASE_URL (ej. pgAdmin conectado a RDS usa esa BD).
--   psql "postgresql://..." -f scripts/001_bigin_deals.sql
-- Si creaste por error la tabla bigin_deals (plural), en esa BD puedes:
--   ALTER TABLE bigin_deals RENAME TO bigin_deal;
--   y renombrar índices manualmente, o DROP bigin_deals y volver a ejecutar este script.

CREATE TABLE IF NOT EXISTS bigin_deal (
    zoho_id                  text PRIMARY KEY,

    owner_name               text,
    modified_time            timestamptz,
    description              text,
    created_time             timestamptz,
    amount                   numeric(18, 2),
    stage_modified_time      timestamptz,
    probability              numeric(7, 4),
    sub_pipeline             text,
    closing_date             date,
    contact_name             text,
    last_activity_time       timestamptz,
    pipeline                 text,
    modified_by              text,
    deal_name                text,
    stage                    text,
    account_name             text,

    payload                  jsonb NOT NULL DEFAULT '{}'::jsonb,

    db_updated_at            timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_stage
    ON bigin_deal (stage);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_closing_date
    ON bigin_deal (closing_date);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_pipeline
    ON bigin_deal (pipeline);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_owner_name
    ON bigin_deal (owner_name);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_created_time
    ON bigin_deal (created_time DESC);
