-- Operational Overview: order count per client + status at each ETL cut.
-- Feeds the "Hour by hour" view (status evolution, Picked queue per hour).
-- Run once: psql $DATABASE_URL -f scripts/102_operational_overview_snapshot_status.sql
-- (also auto-applied by services.operational_overview_snapshot).

CREATE TABLE IF NOT EXISTS operational_overview_snapshot_status (
    snapshot_run_id BIGINT NOT NULL REFERENCES operational_overview_snapshot_run(id) ON DELETE CASCADE,
    client_shortname TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL,
    order_count     INT NOT NULL DEFAULT 0,
    PRIMARY KEY (snapshot_run_id, client_shortname, status)
);

CREATE INDEX IF NOT EXISTS idx_operational_overview_snapshot_status_run
    ON operational_overview_snapshot_status (snapshot_run_id);
