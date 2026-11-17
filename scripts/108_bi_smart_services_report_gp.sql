-- GP for QuickApp services: Precio Total - Ganancias (stored at ETL time).
ALTER TABLE bi_smart_services_report_all
    ADD COLUMN IF NOT EXISTS gp_usd double precision NULL;

ALTER TABLE bi_smart_services_report_all
    ADD COLUMN IF NOT EXISTS gp_pct double precision NULL;
