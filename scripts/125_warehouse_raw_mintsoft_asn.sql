-- Propósito: tabla raw del payload Mintsoft ASN (última versión por ASN, sin historial).
-- Riesgo: bajo. Tabla nueva en raw. No toca public.mintsoft_asn_list.
-- Reversa: DROP TABLE IF EXISTS raw.mintsoft_asn;

CREATE TABLE IF NOT EXISTS raw.mintsoft_asn (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source TEXT NOT NULL DEFAULT 'mintsoft',
    external_id TEXT NOT NULL,
    client_id INTEGER,
    payload JSONB NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_raw_mintsoft_asn_source_external UNIQUE (source, external_id)
);

COMMENT ON TABLE raw.mintsoft_asn IS
    'Última versión del ASN Mintsoft (JSON API). Upsert por (source, external_id).';
