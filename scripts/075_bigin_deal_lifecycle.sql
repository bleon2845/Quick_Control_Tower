-- Lifecycle consolidado por deal: duración en cada probabilidad y tiempo a cierre.
-- Cambios de estado día a día siguen en ``bigin_deal_probability_history`` (eventos).
-- Esta tabla resume por ``zoho_id`` las métricas de duración para Commercial KPIs.
CREATE TABLE IF NOT EXISTS bigin_deal_lifecycle (
    zoho_id                     text PRIMARY KEY,
    deal_name                   text,
    owner_name                  text,
    account_name                text,
    stage                       text,
    amount                      numeric(18, 2),
    current_probability_pct     numeric(7, 2),
    created_time                timestamptz,
    closed_time                 timestamptz,
    is_closed_won               boolean NOT NULL DEFAULT false,
    is_closed_lost              boolean NOT NULL DEFAULT false,
    days_at_50                  numeric(18, 6),
    days_at_75                  numeric(18, 6),
    days_at_90                  numeric(18, 6),
    days_created_to_close       numeric(18, 6),
    last_event_at               timestamptz,
    db_refreshed_at             timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_lifecycle_stage
    ON bigin_deal_lifecycle (stage);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_lifecycle_created
    ON bigin_deal_lifecycle (created_time DESC);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_lifecycle_closed
    ON bigin_deal_lifecycle (closed_time DESC NULLS LAST);
