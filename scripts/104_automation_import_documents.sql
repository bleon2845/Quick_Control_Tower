-- Documentos de importación desde Outlook: correos procesados y resultado por ASN.
-- Requiere 093_automation_container_size.sql y 103_automation_container_details.sql.
-- Aplicar a mano. Se puede volver a ejecutar.

-- Estados de la ejecución por lote del buzón.
ALTER TABLE automation_run DROP CONSTRAINT IF EXISTS automation_run_status_check;
ALTER TABLE automation_run
    ADD CONSTRAINT automation_run_status_check
    CHECK (status IN ('accepted', 'needs_review', 'duplicate', 'error', 'processed', 'failed'));

-- Un registro por correo. Los fallidos se reintentan en la siguiente ejecución.
CREATE TABLE IF NOT EXISTS automation_import_mail (
    id                   bigserial PRIMARY KEY,
    internet_message_id  text NOT NULL,
    graph_message_id     text NOT NULL,
    mailbox              text NOT NULL,
    subject              text NOT NULL,
    sender               text,
    received_at          timestamptz,
    asn_numbers          text[] NOT NULL DEFAULT '{}',
    documents            text[] NOT NULL DEFAULT '{}',
    status               text NOT NULL,
    failed_step          text,
    error_message        text,
    attempts             integer NOT NULL DEFAULT 1,
    input_tokens         integer NOT NULL DEFAULT 0,
    output_tokens        integer NOT NULL DEFAULT 0,
    estimated_cost_usd   numeric(12, 6),
    first_attempt_at     timestamptz NOT NULL DEFAULT now(),
    last_attempt_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT automation_import_mail_message_key UNIQUE (internet_message_id),
    CONSTRAINT automation_import_mail_status_check
        CHECK (status IN ('processed', 'needs_review', 'failed')),
    CONSTRAINT automation_import_mail_step_check
        CHECK (failed_step IS NULL OR failed_step IN (
            'asn_extraction', 'asn_validation', 'document_selection',
            'extraction', 'asn_assignment', 'save'
        ))
);

CREATE INDEX IF NOT EXISTS idx_automation_import_mail_received
    ON automation_import_mail (received_at DESC);

CREATE INDEX IF NOT EXISTS idx_automation_import_mail_status
    ON automation_import_mail (status, last_attempt_at DESC);

-- Resultado por ASN: el ASN es la primera columna y la clave (validación de facturación).
CREATE TABLE IF NOT EXISTS automation_import_asn (
    asn_number         text PRIMARY KEY,
    mintsoft_asn_ids   integer[] NOT NULL DEFAULT '{}',
    client_short_name  text,
    mail_id            bigint NOT NULL REFERENCES automation_import_mail (id) ON DELETE CASCADE,
    document_sha256    text REFERENCES automation_container_size (source_sha256),
    document_name      text,
    match_rule         text,
    review_status      text NOT NULL,
    review_reason      text,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT automation_import_asn_review_check
        CHECK (review_status IN ('accepted', 'needs_review'))
);

CREATE INDEX IF NOT EXISTS idx_automation_import_asn_mail
    ON automation_import_asn (mail_id);

CREATE INDEX IF NOT EXISTS idx_automation_import_asn_review
    ON automation_import_asn (updated_at DESC)
    WHERE review_status = 'needs_review';

-- Vista para consultar y exportar: ASN primero, luego los datos del BL y del correo.
CREATE OR REPLACE VIEW v_automation_import_asn AS
SELECT
    a.asn_number,
    a.mintsoft_asn_ids,
    a.client_short_name,
    c.container_size,
    c.origin_port,
    c.origin_city,
    c.origin_country,
    c.destination_port,
    c.destination_city,
    c.destination_country,
    c.package_count,
    c.package_type,
    a.review_status,
    a.review_reason,
    a.document_name,
    a.match_rule,
    c.confidence,
    m.subject      AS mail_subject,
    m.sender       AS mail_sender,
    m.received_at  AS mail_received_at,
    a.mail_id,
    a.created_at,
    a.updated_at
FROM automation_import_asn a
JOIN automation_import_mail m ON m.id = a.mail_id
LEFT JOIN automation_container_size c ON c.source_sha256 = a.document_sha256;
