-- Outbound monthly KPI: archive (frozen) + recent (rolling refresh).
-- Replaces full REFRESH of mv_outbound_monthly_* for incremental ETL updates.

CREATE TABLE IF NOT EXISTS outbound_monthly_kpi_archive (
    client_shortname    text NOT NULL,
    month_start         date NOT NULL,
    despatched_orders   bigint NOT NULL DEFAULT 0,
    despatched_units    numeric NOT NULL DEFAULT 0,
    frozen_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (client_shortname, month_start)
);

CREATE INDEX IF NOT EXISTS idx_outbound_monthly_kpi_archive_month
    ON outbound_monthly_kpi_archive (month_start DESC);

CREATE TABLE IF NOT EXISTS outbound_monthly_kpi_recent (
    client_shortname    text NOT NULL,
    month_start         date NOT NULL,
    despatched_orders   bigint NOT NULL DEFAULT 0,
    despatched_units    numeric NOT NULL DEFAULT 0,
    refreshed_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (client_shortname, month_start)
);

CREATE INDEX IF NOT EXISTS idx_outbound_monthly_kpi_recent_month
    ON outbound_monthly_kpi_recent (month_start DESC);

CREATE TABLE IF NOT EXISTS outbound_monthly_ontime_archive (
    client_shortname    text NOT NULL,
    month_start         date NOT NULL,
    total_orders        bigint NOT NULL DEFAULT 0,
    on_time_orders      bigint NOT NULL DEFAULT 0,
    late_orders         bigint NOT NULL DEFAULT 0,
    frozen_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (client_shortname, month_start)
);

CREATE INDEX IF NOT EXISTS idx_outbound_monthly_ontime_archive_month
    ON outbound_monthly_ontime_archive (month_start DESC);

CREATE TABLE IF NOT EXISTS outbound_monthly_ontime_recent (
    client_shortname    text NOT NULL,
    month_start         date NOT NULL,
    total_orders        bigint NOT NULL DEFAULT 0,
    on_time_orders      bigint NOT NULL DEFAULT 0,
    late_orders         bigint NOT NULL DEFAULT 0,
    refreshed_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (client_shortname, month_start)
);

CREATE INDEX IF NOT EXISTS idx_outbound_monthly_ontime_recent_month
    ON outbound_monthly_ontime_recent (month_start DESC);
