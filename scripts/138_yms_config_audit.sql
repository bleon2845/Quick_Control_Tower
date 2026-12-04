-- Propósito: auditoría de cambios de configuración YMS; updated_by en dock y operating_window.
-- Riesgo: bajo. ADD COLUMN con NULL y tabla append-only nueva. No altera citas.
-- Reversa:
--   DROP TRIGGER IF EXISTS trg_config_change_log_immutable ON yms.config_change_log;
--   DROP TABLE IF EXISTS yms.config_change_log;
--   ALTER TABLE yms.operating_window DROP COLUMN IF EXISTS updated_by;
--   ALTER TABLE yms.operating_window DROP COLUMN IF EXISTS updated_at;
--   ALTER TABLE yms.dock DROP COLUMN IF EXISTS updated_by;

SET LOCAL lock_timeout = '5s';

ALTER TABLE yms.dock
    ADD COLUMN IF NOT EXISTS updated_by TEXT;

ALTER TABLE yms.operating_window
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();

ALTER TABLE yms.operating_window
    ADD COLUMN IF NOT EXISTS updated_by TEXT;

CREATE TABLE IF NOT EXISTS yms.config_change_log (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id BIGINT NOT NULL REFERENCES yms.site (id),
    section TEXT NOT NULL,
    previous_value JSONB NOT NULL,
    new_value JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_config_change_section CHECK (
        section IN ('weekly_hours', 'tolerances', 'closures', 'docks')
    )
);

CREATE INDEX IF NOT EXISTS ix_config_change_log_site_section
    ON yms.config_change_log (site_id, section, occurred_at DESC, id DESC);

DROP TRIGGER IF EXISTS trg_config_change_log_immutable ON yms.config_change_log;
CREATE TRIGGER trg_config_change_log_immutable
    BEFORE UPDATE OR DELETE ON yms.config_change_log
    FOR EACH ROW
    EXECUTE FUNCTION yms.forbid_log_mutation();
