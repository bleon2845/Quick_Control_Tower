-- Propósito: crear los esquemas de capas de datos (raw → staging → analytics)
--   según target-architecture.md §8.2. Piloto Warehouse ASN.
-- Riesgo: bajo. Solo CREATE SCHEMA IF NOT EXISTS; no toca tablas.
-- Reversa:
--   DROP SCHEMA IF EXISTS raw CASCADE;
--   DROP SCHEMA IF EXISTS staging CASCADE;
--   DROP SCHEMA IF EXISTS analytics CASCADE;
--   (solo si están vacíos o se acepta perder el contenido de capas)

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS analytics;

COMMENT ON SCHEMA raw IS 'Copia fiel de fuentes externas (payload JSONB).';
COMMENT ON SCHEMA staging IS 'Datos limpios y normalizados.';
COMMENT ON SCHEMA analytics IS 'Marts y tablas listas para dashboards.';
