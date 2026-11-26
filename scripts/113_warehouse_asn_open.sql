-- 113_warehouse_asn_open.sql
-- Propósito: guardar la extracción de ASN abiertos de Mintsoft.
--   raw conserva el payload. staging guarda la línea limpia.
--   warehouse.asn_open es la vista que lee el módulo.
-- Riesgo: bajo. Tablas nuevas. No toca public.mintsoft_asn_list ni public.mintsoft_asn_analytics.
-- Reversa:
--   DROP VIEW IF EXISTS warehouse.asn_open;
--   DROP TABLE IF EXISTS staging.asn_open_line;
--   DROP TABLE IF EXISTS raw.asn_open_extract;

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS warehouse;

CREATE TABLE IF NOT EXISTS raw.asn_open_extract (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    client_id INTEGER NOT NULL,
    asn_id BIGINT NOT NULL,
    asn_item_id BIGINT NOT NULL,
    payload JSONB NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_asn_open_extract_source_external UNIQUE (source, external_id)
);

CREATE INDEX IF NOT EXISTS ix_asn_open_extract_client
    ON raw.asn_open_extract (client_id);

COMMENT ON TABLE raw.asn_open_extract IS
    'Copia fiel del ASN abierto devuelto por Mintsoft. Una fila por línea.';

CREATE TABLE IF NOT EXISTS staging.asn_open_line (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_id INTEGER NOT NULL,
    asn_id BIGINT NOT NULL,
    asn_item_id BIGINT NOT NULL,
    status_name TEXT NOT NULL,
    po_reference TEXT,
    sku TEXT,
    quantity_expected NUMERIC(14, 2),
    quantity_received NUMERIC(14, 2),
    expected_delivery_at TIMESTAMPTZ,
    extracted_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_asn_open_line_natural UNIQUE (client_id, asn_id, asn_item_id),
    CONSTRAINT ck_asn_open_line_status CHECK (
        regexp_replace(upper(status_name), '[^A-Z0-9]', '', 'g') <> ''
        AND regexp_replace(upper(status_name), '[^A-Z0-9]', '', 'g') NOT IN (
            'BOOKEDIN',
            'BOOKEDINPARTIAL',
            'PARTIALLYBOOKED',
            'CANCELLED',
            'CANCELED',
            'COMPLETE',
            'COMPLETED'
        )
    )
);

CREATE INDEX IF NOT EXISTS ix_asn_open_line_client
    ON staging.asn_open_line (client_id);

COMMENT ON TABLE staging.asn_open_line IS
    'Líneas de ASN abiertos, normalizadas. El módulo no lee raw.';

CREATE OR REPLACE VIEW warehouse.asn_open AS
SELECT
    id,
    client_id,
    asn_id,
    asn_item_id,
    status_name,
    po_reference,
    sku,
    quantity_expected,
    quantity_received,
    expected_delivery_at,
    extracted_at,
    created_at,
    updated_at
FROM staging.asn_open_line;

COMMENT ON VIEW warehouse.asn_open IS
    'ASN abiertos que expone el módulo warehouse.';
