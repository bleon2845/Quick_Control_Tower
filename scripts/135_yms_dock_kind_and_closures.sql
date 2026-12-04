-- Propósito: kind de muelle (dock|ramp) y cierres por festivo/manual en yms.site_closure.
-- Riesgo: bajo. Solo ADD COLUMN con default y tabla nueva. No toca citas ni datos de negocio.
-- Reversa:
--   DROP TABLE IF EXISTS yms.site_closure;
--   ALTER TABLE yms.dock DROP CONSTRAINT IF EXISTS ck_dock_kind;
--   ALTER TABLE yms.dock DROP COLUMN IF EXISTS kind;

SET LOCAL lock_timeout = '5s';

ALTER TABLE yms.dock
    ADD COLUMN IF NOT EXISTS kind TEXT NOT NULL DEFAULT 'dock';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'ck_dock_kind'
          AND conrelid = 'yms.dock'::regclass
    ) THEN
        ALTER TABLE yms.dock
            ADD CONSTRAINT ck_dock_kind CHECK (kind IN ('dock', 'ramp'));
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS yms.site_closure (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id BIGINT NOT NULL REFERENCES yms.site (id),
    closed_on DATE NOT NULL,
    reason TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by TEXT,
    CONSTRAINT ux_site_closure_site_day UNIQUE (site_id, closed_on),
    CONSTRAINT ck_site_closure_source CHECK (source IN ('us_holiday', 'manual'))
);

CREATE INDEX IF NOT EXISTS ix_site_closure_site_day
    ON yms.site_closure (site_id, closed_on);
