-- Brokerage dashboard columns on primus_shipments_analytics.
ALTER TABLE primus_shipments_analytics
    ADD COLUMN IF NOT EXISTS etapa text,
    ADD COLUMN IF NOT EXISTS linea text,
    ADD COLUMN IF NOT EXISTS third_party_name text,
    ADD COLUMN IF NOT EXISTS lane text,
    ADD COLUMN IF NOT EXISTS bill_to_amount numeric,
    ADD COLUMN IF NOT EXISTS cost_amount numeric,
    ADD COLUMN IF NOT EXISTS cost_source text;

CREATE INDEX IF NOT EXISTS idx_primus_shipments_analytics_etapa
    ON primus_shipments_analytics (etapa);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_analytics_linea
    ON primus_shipments_analytics (linea);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_analytics_third_party
    ON primus_shipments_analytics (third_party_name);

CREATE INDEX IF NOT EXISTS idx_primus_shipments_analytics_user_name
    ON primus_shipments_analytics (user_name);
