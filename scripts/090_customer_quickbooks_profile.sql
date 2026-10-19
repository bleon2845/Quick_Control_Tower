-- Perfil comercial del catalogo (maestra: perfil, industria, pais, idioma, region).
ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS customer_profile TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS industry TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS origin_country TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS customer_language TEXT NOT NULL DEFAULT '';

ALTER TABLE IF EXISTS customer_quickbooks
    ADD COLUMN IF NOT EXISTS region TEXT NOT NULL DEFAULT '';
