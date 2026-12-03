-- Propósito: tabla raw del payload Mintsoft Order (última versión por orden, sin historial).
-- Riesgo: bajo. Tabla nueva en raw. No toca public.mintsoft_orders_*.
-- Reversa: DROP TABLE IF EXISTS raw.mintsoft_order;
-- Requiere el esquema raw (script 124).

CREATE TABLE IF NOT EXISTS raw.mintsoft_order (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source TEXT NOT NULL DEFAULT 'mintsoft',
    external_id TEXT NOT NULL,
    client_id INTEGER,
    payload JSONB NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_raw_mintsoft_order_source_external UNIQUE (source, external_id)
);

COMMENT ON TABLE raw.mintsoft_order IS
    'Última versión de la orden Mintsoft (JSON API). Upsert por (source, external_id).';
