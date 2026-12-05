-- Propósito: duración mínima/paso por sitio; tipo de recibo y material; referencias sin booking.
-- Riesgo: medio. ADD COLUMN con default; cambio de CHECK de referencias (falla si hay 'booking').
-- Reversa:
--   ALTER TABLE yms.appointment DROP CONSTRAINT IF EXISTS ck_appointment_material_type;
--   ALTER TABLE yms.appointment DROP CONSTRAINT IF EXISTS ck_appointment_receiving_type;
--   ALTER TABLE yms.appointment DROP COLUMN IF EXISTS material_type;
--   ALTER TABLE yms.appointment DROP COLUMN IF EXISTS receiving_type;
--   ALTER TABLE yms.site DROP CONSTRAINT IF EXISTS ck_site_duration_step;
--   ALTER TABLE yms.site DROP CONSTRAINT IF EXISTS ck_site_min_appointment;
--   ALTER TABLE yms.site DROP COLUMN IF EXISTS duration_step_minutes;
--   ALTER TABLE yms.site DROP COLUMN IF EXISTS min_appointment_minutes;
--   -- restaurar ck_appointment_reference_type con 'booking' solo si se revierten datos

SET LOCAL lock_timeout = '5s';

ALTER TABLE yms.site
    ADD COLUMN IF NOT EXISTS min_appointment_minutes INT NOT NULL DEFAULT 30;

ALTER TABLE yms.site
    ADD COLUMN IF NOT EXISTS duration_step_minutes INT NOT NULL DEFAULT 30;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_site_min_appointment' AND conrelid = 'yms.site'::regclass
    ) THEN
        ALTER TABLE yms.site
            ADD CONSTRAINT ck_site_min_appointment CHECK (
                min_appointment_minutes >= 15
                AND (min_appointment_minutes % 15) = 0
            );
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_site_duration_step' AND conrelid = 'yms.site'::regclass
    ) THEN
        ALTER TABLE yms.site
            ADD CONSTRAINT ck_site_duration_step CHECK (
                duration_step_minutes >= 15
                AND (duration_step_minutes % 15) = 0
            );
    END IF;
END $$;

ALTER TABLE yms.appointment
    ADD COLUMN IF NOT EXISTS receiving_type TEXT NOT NULL DEFAULT 'normal';

ALTER TABLE yms.appointment
    ADD COLUMN IF NOT EXISTS material_type TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_appointment_receiving_type'
          AND conrelid = 'yms.appointment'::regclass
    ) THEN
        ALTER TABLE yms.appointment
            ADD CONSTRAINT ck_appointment_receiving_type CHECK (
                receiving_type IN ('normal', 'return')
            );
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ck_appointment_material_type'
          AND conrelid = 'yms.appointment'::regclass
    ) THEN
        ALTER TABLE yms.appointment
            ADD CONSTRAINT ck_appointment_material_type CHECK (
                material_type IS NULL
                OR material_type IN ('pallets', 'cartons')
            );
    END IF;
END $$;

DO $$
DECLARE
    booking_count BIGINT;
BEGIN
    SELECT count(*) INTO booking_count
    FROM yms.appointment_reference
    WHERE ref_type = 'booking';
    IF booking_count > 0 THEN
        RAISE EXCEPTION
            'yms.appointment_reference still has % row(s) with ref_type=booking; migrate or remove them before applying 140',
            booking_count;
    END IF;

    ALTER TABLE yms.appointment_reference
        DROP CONSTRAINT IF EXISTS ck_appointment_reference_type;

    ALTER TABLE yms.appointment_reference
        ADD CONSTRAINT ck_appointment_reference_type CHECK (
            ref_type IN ('asn', 'po', 'bl', 'container')
        );
END $$;
