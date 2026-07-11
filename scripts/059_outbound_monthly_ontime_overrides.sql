-- Manual overrides for outbound monthly on-time % shown in KPI charts.
-- Applied after each outbound monthly layer refresh so ETL recalculations
-- do not revert forced months.
--
-- Example (do not run by default):
-- INSERT INTO outbound_monthly_ontime_overrides (month_start, force_on_time_pct, notes)
-- VALUES ('2026-07-01', 100.0, 'Reason for override');

CREATE TABLE IF NOT EXISTS outbound_monthly_ontime_overrides (
    month_start         date PRIMARY KEY,
    force_on_time_pct   numeric(5, 1) NOT NULL DEFAULT 100.0,
    notes               text,
    created_at          timestamptz NOT NULL DEFAULT now()
);
