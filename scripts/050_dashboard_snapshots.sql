-- Dashboard snapshot tables for fast Next.js reads (Finance, Inbound, Outbound).
-- Run once: psql $DATABASE_URL -f scripts/050_dashboard_snapshots.sql

CREATE TABLE IF NOT EXISTS dashboard_snapshot (
    id            BIGSERIAL PRIMARY KEY,
    module        TEXT NOT NULL CHECK (module IN ('finance', 'inbound', 'outbound')),
    snapshot_key  TEXT NOT NULL,
    section       TEXT NOT NULL CHECK (section IN ('summary', 'charts', 'tables_meta', 'meta')),
    period_year   INT,
    period_month  INT,
    filter_json   JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload       JSONB NOT NULL,
    built_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    source_token  TEXT NOT NULL DEFAULT '',
    UNIQUE (module, snapshot_key, section)
);

CREATE INDEX IF NOT EXISTS idx_dashboard_snapshot_module_key
    ON dashboard_snapshot (module, snapshot_key);

CREATE INDEX IF NOT EXISTS idx_dashboard_snapshot_module_built
    ON dashboard_snapshot (module, built_at DESC);

CREATE TABLE IF NOT EXISTS dashboard_snapshot_run (
    id           BIGSERIAL PRIMARY KEY,
    module       TEXT NOT NULL,
    started_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at  TIMESTAMPTZ,
    status       TEXT NOT NULL DEFAULT 'running',
    steps_json   JSONB,
    error        TEXT
);

CREATE INDEX IF NOT EXISTS idx_dashboard_snapshot_run_module_started
    ON dashboard_snapshot_run (module, started_at DESC);
