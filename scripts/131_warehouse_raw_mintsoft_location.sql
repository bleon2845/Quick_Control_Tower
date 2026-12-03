-- Propósito: tabla raw del payload Mintsoft Location (última versión por ubicación).
-- Riesgo: bajo. Tabla nueva en raw. No toca public.warehouse_location.
-- Reversa: DROP TABLE IF EXISTS raw.mintsoft_location;
-- Requiere el esquema raw (script 124).

CREATE TABLE IF NOT EXISTS raw.mintsoft_location (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source TEXT NOT NULL DEFAULT 'mintsoft',
    external_id TEXT NOT NULL,
    warehouse_id INTEGER,
    payload JSONB NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_raw_mintsoft_location_source_external UNIQUE (source, external_id)
);

COMMENT ON TABLE raw.mintsoft_location IS
    'Última versión de la ubicación Mintsoft (JSON API). Upsert por (source, external_id).';
