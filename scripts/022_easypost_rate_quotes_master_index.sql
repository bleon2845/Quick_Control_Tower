-- Acelera desvincular cotizaciones al reemplazar la base maestra.
CREATE INDEX IF NOT EXISTS idx_easypost_rate_quotes_master_rate_id
    ON easypost_rate_quotes (master_rate_id)
    WHERE master_rate_id IS NOT NULL;
