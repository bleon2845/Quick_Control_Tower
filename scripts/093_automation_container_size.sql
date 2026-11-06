-- Lectura de PDFs: tamaño de contenedor (20 o 40) y bitácora de la ejecución.
-- Aplicar a mano. Se puede volver a ejecutar.

CREATE TABLE IF NOT EXISTS automation_run (
    id                  bigserial PRIMARY KEY,
    automation          text NOT NULL,
    started_at          timestamptz NOT NULL DEFAULT now(),
    finished_at         timestamptz,
    status              text NOT NULL,
    input_ref           text,
    output_json         jsonb,
    error_message       text,
    duration_ms         integer,
    input_tokens        integer NOT NULL DEFAULT 0,
    output_tokens       integer NOT NULL DEFAULT 0,
    estimated_cost_usd  numeric(12, 6),
    triggered_by        text,
    CONSTRAINT automation_run_status_check
        CHECK (status IN ('accepted', 'needs_review', 'duplicate', 'error'))
);

CREATE INDEX IF NOT EXISTS idx_automation_run_started
    ON automation_run (started_at DESC);

CREATE INDEX IF NOT EXISTS idx_automation_run_automation_started
    ON automation_run (automation, started_at DESC);

CREATE TABLE IF NOT EXISTS automation_container_size (
    id              bigserial PRIMARY KEY,
    run_id          bigint NOT NULL REFERENCES automation_run (id),
    source_sha256   text NOT NULL,
    source_name     text NOT NULL,
    container_size  text,
    confidence      numeric(4, 3) NOT NULL,
    review_status   text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT automation_container_size_sha256_key UNIQUE (source_sha256),
    CONSTRAINT automation_container_size_size_check
        CHECK (container_size IS NULL OR container_size IN ('20', '40')),
    CONSTRAINT automation_container_size_confidence_check
        CHECK (confidence >= 0 AND confidence <= 1),
    CONSTRAINT automation_container_size_review_check
        CHECK (review_status IN ('accepted', 'needs_review'))
);

CREATE INDEX IF NOT EXISTS idx_automation_container_size_review
    ON automation_container_size (created_at DESC)
    WHERE review_status = 'needs_review';
