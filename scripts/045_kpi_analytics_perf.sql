-- KPI performance: composite indexes + monthly materialized views (Phase 3).
-- Run once against the operational database.

-- Inbound: filter by client + booked-in date (historical KPI column)
CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_analytics_client_booked_in
    ON mintsoft_asn_analytics (client_shortname, booked_in_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_analytics_on_time
    ON mintsoft_asn_analytics (on_time)
    WHERE on_time IS NOT NULL;

-- Outbound: filter by client + despatch date
CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_analytics_client_despatch
    ON mintsoft_orders_analytics (client_shortname, despatch_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_mintsoft_orders_analytics_client_status
    ON mintsoft_orders_analytics (client_shortname, order_status_name);

-- Monthly aggregates for historical chart pre-computation (optional refresh post-ETL)
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_inbound_monthly_kpi AS
SELECT
    client_shortname,
    date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date AS month_start,
    upper(coalesce(type, '')) AS type,
    count(DISTINCT po_reference) AS total_orders,
    sum(coalesce(quantity_expected, 0)) AS quantity_expected,
    sum(coalesce(quantity_received, 0)) AS quantity_received
FROM mintsoft_asn_analytics
WHERE booked_in_date IS NOT NULL
GROUP BY 1, 2, 3;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_inbound_monthly_kpi_pk
    ON mv_inbound_monthly_kpi (client_shortname, month_start, type);

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_outbound_monthly_kpi AS
SELECT
    client_shortname,
    date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date AS month_start,
    count(DISTINCT order_number) FILTER (WHERE order_status_name = 'DESPATCHED') AS despatched_orders,
    sum(coalesce(item_quantity, 0)) FILTER (WHERE order_status_name = 'DESPATCHED') AS despatched_units
FROM mintsoft_orders_analytics
WHERE despatch_date IS NOT NULL
GROUP BY 1, 2;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_outbound_monthly_kpi_pk
    ON mv_outbound_monthly_kpi (client_shortname, month_start);

-- Inbound on-time by month (for historical on-time % chart)
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_inbound_monthly_ontime AS
SELECT
    client_shortname,
    date_trunc('month', booked_in_date AT TIME ZONE 'UTC')::date AS month_start,
    upper(coalesce(type, '')) AS type,
    count(DISTINCT po_reference) AS total_orders,
    count(DISTINCT po_reference) FILTER (WHERE upper(coalesce(on_time, '')) = 'ON TIME') AS on_time_orders,
    count(DISTINCT po_reference) FILTER (WHERE upper(coalesce(on_time, '')) = 'LATE') AS late_orders
FROM mintsoft_asn_analytics
WHERE booked_in_date IS NOT NULL
GROUP BY 1, 2, 3;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_inbound_monthly_ontime_pk
    ON mv_inbound_monthly_ontime (client_shortname, month_start, type);

-- Outbound despatched + on-time by month
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_outbound_monthly_ontime AS
SELECT
    client_shortname,
    date_trunc('month', despatch_date AT TIME ZONE 'UTC')::date AS month_start,
    count(DISTINCT order_number) FILTER (WHERE order_status_name = 'DESPATCHED') AS total_orders,
    count(DISTINCT order_number) FILTER (
        WHERE order_status_name = 'DESPATCHED' AND upper(coalesce(ontime, '')) = 'ON TIME'
    ) AS on_time_orders,
    count(DISTINCT order_number) FILTER (
        WHERE order_status_name = 'DESPATCHED' AND upper(coalesce(ontime, '')) = 'LATE'
    ) AS late_orders
FROM mintsoft_orders_analytics
WHERE despatch_date IS NOT NULL
GROUP BY 1, 2;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_outbound_monthly_ontime_pk
    ON mv_outbound_monthly_ontime (client_shortname, month_start);
