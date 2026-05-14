-- Tabla de analítica derivada de bigin_deal + historial de etapas (consumo Streamlit).
-- Timeline variable en JSON. Métricas agregadas en columnas fijas.
CREATE TABLE IF NOT EXISTS bigin_deal_analytics (
    zoho_id                         text PRIMARY KEY,

    deal_name                       text,
    owner_name                      text,
    amount                          numeric(18, 2),
    probability                     numeric(7, 4),
    closing_date                    date,
    contact_name                    text,
    last_activity_time              timestamptz,
    account_name                    text,
    description                     text,
    created_time                    timestamptz,
    modified_time                   timestamptz,
    stage                           text,
    stage_modified_time             timestamptz,

    stage_timeline_json             jsonb       NOT NULL DEFAULT '[]'::jsonb,
    days_between_stages_json      jsonb       NOT NULL DEFAULT '[]'::jsonb,
    avg_days_between_stages         numeric(18, 6),
    total_days_first_to_last_stage  numeric(18, 6),
    num_transitions                 integer     NOT NULL DEFAULT 0,
    timeline_truncated              boolean     NOT NULL DEFAULT false,

    db_refreshed_at                  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_stage
    ON bigin_deal_analytics (stage);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_modified
    ON bigin_deal_analytics (modified_time DESC);
