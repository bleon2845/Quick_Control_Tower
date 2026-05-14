-- Historial de cambios de Stage por deal (mismo zoho_id puede repetirse).
CREATE TABLE IF NOT EXISTS bigin_deal_stage_history (
    id                   bigserial PRIMARY KEY,
    zoho_id              text        NOT NULL,
    stage                text,
    stage_modified_time  timestamptz,
    recorded_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_stage_hist_zoho
    ON bigin_deal_stage_history (zoho_id);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_stage_hist_recorded
    ON bigin_deal_stage_history (recorded_at DESC);
