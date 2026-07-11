-- Operational Overview section snapshots (order counts + order keys per ETL cut).
-- Run once: psql $DATABASE_URL -f scripts/061_operational_overview_snapshots.sql

CREATE TABLE IF NOT EXISTS operational_overview_snapshot_run (
    id              BIGSERIAL PRIMARY KEY,
    captured_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    etl_finished_at TIMESTAMPTZ,
    total_orders    INT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS operational_overview_snapshot_section (
    snapshot_run_id BIGINT NOT NULL REFERENCES operational_overview_snapshot_run(id) ON DELETE CASCADE,
    section_key     TEXT NOT NULL CHECK (section_key IN ('unprocessed', 'in_process', 'finished')),
    order_count     INT NOT NULL DEFAULT 0,
    line_count      INT NOT NULL DEFAULT 0,
    unit_count      NUMERIC NOT NULL DEFAULT 0,
    share_pct       NUMERIC(6, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (snapshot_run_id, section_key)
);

CREATE TABLE IF NOT EXISTS operational_overview_snapshot_order (
    snapshot_run_id BIGINT NOT NULL REFERENCES operational_overview_snapshot_run(id) ON DELETE CASCADE,
    section_key     TEXT NOT NULL CHECK (section_key IN ('unprocessed', 'in_process', 'finished')),
    order_number    TEXT NOT NULL,
    PRIMARY KEY (snapshot_run_id, section_key, order_number)
);

CREATE INDEX IF NOT EXISTS idx_operational_overview_snapshot_run_captured
    ON operational_overview_snapshot_run (captured_at DESC);

CREATE INDEX IF NOT EXISTS idx_operational_overview_snapshot_order_lookup
    ON operational_overview_snapshot_order (snapshot_run_id, section_key);
