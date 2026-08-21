-- Track when a shipment entered its current funnel stage + sync watermarks for "new since last sync".

ALTER TABLE primus_shipments_analytics
    ADD COLUMN IF NOT EXISTS etapa_entered_at timestamptz;

CREATE INDEX IF NOT EXISTS idx_primus_shipments_analytics_etapa_entered_at
    ON primus_shipments_analytics (etapa_entered_at);

CREATE TABLE IF NOT EXISTS primus_brokerage_sync_meta (
    id integer PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    previous_sync_at timestamptz,
    last_sync_at timestamptz
);

INSERT INTO primus_brokerage_sync_meta (id, previous_sync_at, last_sync_at)
VALUES (1, NULL, NULL)
ON CONFLICT (id) DO NOTHING;
