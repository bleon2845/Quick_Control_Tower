-- Inbound monthly KPI: archive (frozen) + recent (rolling refresh).
-- Replaces full REFRESH of mv_inbound_monthly_* for incremental ETL updates.

CREATE TABLE IF NOT EXISTS inbound_monthly_kpi_archive (
    client_shortname    text NOT NULL,
    month_start         date NOT NULL,
    type                text NOT NULL DEFAULT '',
    quantity_expected   numeric NOT NULL DEFAULT 0,
    quantity_received   numeric NOT NULL DEFAULT 0,
    frozen_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (client_shortname, month_start, type)
);

CREATE INDEX IF NOT EXISTS idx_inbound_monthly_kpi_archive_month
    ON inbound_monthly_kpi_archive (month_start DESC);

CREATE TABLE IF NOT EXISTS inbound_monthly_kpi_recent (
    client_shortname    text NOT NULL,
    month_start         date NOT NULL,
    type                text NOT NULL DEFAULT '',
    quantity_expected   numeric NOT NULL DEFAULT 0,
    quantity_received   numeric NOT NULL DEFAULT 0,
    refreshed_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (client_shortname, month_start, type)
);

CREATE INDEX IF NOT EXISTS idx_inbound_monthly_kpi_recent_month
    ON inbound_monthly_kpi_recent (month_start DESC);

CREATE TABLE IF NOT EXISTS inbound_monthly_ontime_archive (
    client_shortname    text NOT NULL,
    month_start         date NOT NULL,
    type                text NOT NULL DEFAULT '',
    total_orders        bigint NOT NULL DEFAULT 0,
    on_time_orders      bigint NOT NULL DEFAULT 0,
    late_orders         bigint NOT NULL DEFAULT 0,
    frozen_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (client_shortname, month_start, type)
);

CREATE INDEX IF NOT EXISTS idx_inbound_monthly_ontime_archive_month
    ON inbound_monthly_ontime_archive (month_start DESC);

CREATE TABLE IF NOT EXISTS inbound_monthly_ontime_recent (
    client_shortname    text NOT NULL,
    month_start         date NOT NULL,
    type                text NOT NULL DEFAULT '',
    total_orders        bigint NOT NULL DEFAULT 0,
    on_time_orders      bigint NOT NULL DEFAULT 0,
    late_orders         bigint NOT NULL DEFAULT 0,
    refreshed_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (client_shortname, month_start, type)
);

CREATE INDEX IF NOT EXISTS idx_inbound_monthly_ontime_recent_month
    ON inbound_monthly_ontime_recent (month_start DESC);
