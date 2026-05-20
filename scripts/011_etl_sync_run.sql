-- Log unificado de ejecuciones ETL (todos los pipelines).
CREATE TABLE IF NOT EXISTS etl_sync_run (
    id              bigserial PRIMARY KEY,
    pipeline        text NOT NULL,
    batch_id        uuid,
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz,
    status          text NOT NULL DEFAULT 'running',
    rows_upserted   integer NOT NULL DEFAULT 0,
    error_message   text,
    triggered_by    text
);

CREATE INDEX IF NOT EXISTS idx_etl_sync_run_started
    ON etl_sync_run (started_at DESC);

CREATE INDEX IF NOT EXISTS idx_etl_sync_run_pipeline_started
    ON etl_sync_run (pipeline, started_at DESC);

CREATE INDEX IF NOT EXISTS idx_etl_sync_run_errors
    ON etl_sync_run (started_at DESC)
    WHERE status = 'error';
