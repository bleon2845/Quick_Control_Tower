-- Historial de probabilidad / cierre de deals Bigin (Commercial BUSINESS PROSPECTING).
CREATE TABLE IF NOT EXISTS bigin_deal_probability_history (
    id                          bigserial PRIMARY KEY,
    zoho_id                     text        NOT NULL,
    probability_pct             numeric(7, 2),
    previous_probability_pct    numeric(7, 2),
    stage                       text,
    event_type                  text        NOT NULL,
    -- set | change | closed_won | closed_lost
    recorded_at                 timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_prob_hist_zoho
    ON bigin_deal_probability_history (zoho_id);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_prob_hist_recorded
    ON bigin_deal_probability_history (recorded_at DESC);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_prob_hist_event
    ON bigin_deal_probability_history (event_type, recorded_at DESC);
