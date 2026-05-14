-- Columna de línea de negocio normalizada + índices para matrices comerciales en Streamlit.
ALTER TABLE bigin_deal_analytics ADD COLUMN IF NOT EXISTS business_line_normalized text;

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_owner ON bigin_deal_analytics (owner_name);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_bline ON bigin_deal_analytics (business_line_normalized);

CREATE INDEX IF NOT EXISTS idx_bigin_deal_analytics_created ON bigin_deal_analytics (created_time);
