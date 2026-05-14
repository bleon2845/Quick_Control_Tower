CREATE TABLE IF NOT EXISTS bigin_sync_activities_run (
    id              bigserial PRIMARY KEY,
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz,
    status          text NOT NULL DEFAULT 'running',
    rows_upserted   integer NOT NULL DEFAULT 0,
    error_message   text,
    triggered_by    text
);

CREATE INDEX IF NOT EXISTS idx_bigin_sync_activities_run_started
    ON bigin_sync_activities_run (started_at DESC);
