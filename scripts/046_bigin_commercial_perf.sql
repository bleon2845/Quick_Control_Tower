-- Performance indexes for Commercial KPIs API (calendar filters + stage/owner aggregations).
-- Safe to run multiple times (IF NOT EXISTS).

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_created_time
    ON bigin_deal_analytics (created_time DESC);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_created_stage
    ON bigin_deal_analytics (created_time DESC, stage);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_created_owner
    ON bigin_deal_analytics (created_time DESC, owner_name);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_owner_name
    ON bigin_deal_analytics (owner_name);
