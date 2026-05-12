-- Quick Control Tower — esquema Bigin (deals + corrida de sync)
-- Aplicar con: psql "$DATABASE_URL" -f scripts/sql/001_bigin_deals.sql
-- o pegar en pgAdmin Query Tool.

CREATE TABLE IF NOT EXISTS bigin_deals (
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

CREATE INDEX IF NOT EXISTS idx_bigin_deals_stage
    ON bigin_deals (stage);

CREATE INDEX IF NOT EXISTS idx_bigin_deals_closing_date
    ON bigin_deals (closing_date);

CREATE INDEX IF NOT EXISTS idx_bigin_deals_pipeline
    ON bigin_deals (pipeline);

CREATE INDEX IF NOT EXISTS idx_bigin_deals_owner_name
    ON bigin_deals (owner_name);

CREATE INDEX IF NOT EXISTS idx_bigin_deals_created_time
    ON bigin_deals (created_time DESC);