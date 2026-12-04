-- Propósito: esquema yms (sitios, muelles, citas, bitácoras y contador de números).
-- Riesgo: bajo. Solo objetos nuevos en el esquema yms. No toca public ni tablas legadas.
-- Reversa:
--   DROP TRIGGER IF EXISTS trg_appointment_schedule_change_immutable ON yms.appointment_schedule_change;
--   DROP TRIGGER IF EXISTS trg_appointment_status_log_immutable ON yms.appointment_status_log;
--   DROP FUNCTION IF EXISTS yms.forbid_log_mutation();
--   DROP TABLE IF EXISTS yms.appointment_schedule_change;
--   DROP TABLE IF EXISTS yms.appointment_status_log;
--   DROP TABLE IF EXISTS yms.appointment_reference;
--   DROP TABLE IF EXISTS yms.appointment;
--   DROP TABLE IF EXISTS yms.appointment_number_counter;
--   DROP TABLE IF EXISTS yms.client_contact;
--   DROP TABLE IF EXISTS yms.client;
--   DROP TABLE IF EXISTS yms.reason_code;
--   DROP TABLE IF EXISTS yms.operating_window;
--   DROP TABLE IF EXISTS yms.dock;
--   DROP TABLE IF EXISTS yms.site;
--   DROP SCHEMA IF EXISTS yms;

SET LOCAL lock_timeout = '5s';

CREATE SCHEMA IF NOT EXISTS yms;

CREATE TABLE IF NOT EXISTS yms.site (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    timezone TEXT NOT NULL DEFAULT 'America/New_York',
    mode TEXT NOT NULL,
    late_tolerance_minutes INT NOT NULL DEFAULT 15,
    no_show_after_minutes INT NOT NULL DEFAULT 30,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by TEXT,
    updated_by TEXT,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT ux_site_code UNIQUE (code),
    CONSTRAINT ck_site_mode CHECK (mode IN ('mintsoft_wms', 'crossdock')),
    CONSTRAINT ck_site_late_tolerance CHECK (late_tolerance_minutes >= 0),
    CONSTRAINT ck_site_no_show_after CHECK (no_show_after_minutes >= 0)
);

CREATE TABLE IF NOT EXISTS yms.dock (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id BIGINT NOT NULL REFERENCES yms.site (id),
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    direction TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    out_of_service_note TEXT,
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_dock_site_code UNIQUE (site_id, code),
    CONSTRAINT ux_dock_site_id UNIQUE (site_id, id),
    CONSTRAINT ck_dock_direction CHECK (direction IN ('inbound', 'outbound', 'both'))
);

CREATE INDEX IF NOT EXISTS ix_dock_site_id ON yms.dock (site_id);

CREATE TABLE IF NOT EXISTS yms.operating_window (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id BIGINT NOT NULL REFERENCES yms.site (id),
    weekday SMALLINT NOT NULL,
    opens_at TIME NOT NULL,
    closes_at TIME NOT NULL,
    CONSTRAINT ux_operating_window_site_weekday UNIQUE (site_id, weekday),
    CONSTRAINT ck_operating_window_weekday CHECK (weekday BETWEEN 0 AND 6),
    CONSTRAINT ck_operating_window_hours CHECK (opens_at < closes_at)
);

CREATE TABLE IF NOT EXISTS yms.reason_code (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    action TEXT NOT NULL,
    code TEXT NOT NULL,
    label_en TEXT NOT NULL,
    label_es TEXT NOT NULL,
    sort_order INT NOT NULL DEFAULT 100,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT ux_reason_code_action_code UNIQUE (action, code),
    CONSTRAINT ck_reason_code_action CHECK (
        action IN ('reject', 'reschedule', 'cancel', 'mark_no_show', 'revert')
    )
);

INSERT INTO yms.reason_code (action, code, label_en, label_es, sort_order)
VALUES
    ('reject', 'capacity_full', 'Capacity full', 'Capacidad completa', 10),
    ('reject', 'missing_documents', 'Missing documents', 'Documentos faltantes', 20),
    ('reject', 'duplicate_request', 'Duplicate request', 'Solicitud duplicada', 30),
    ('reject', 'other', 'Other', 'Otro', 90),
    ('cancel', 'client_request', 'Client request', 'Solicitud del cliente', 10),
    ('cancel', 'carrier_issue', 'Carrier issue', 'Problema del transportista', 20),
    ('cancel', 'duplicate', 'Duplicate', 'Duplicado', 30),
    ('cancel', 'other', 'Other', 'Otro', 90),
    ('reschedule', 'client_request', 'Client request', 'Solicitud del cliente', 10),
    ('reschedule', 'carrier_delay', 'Carrier delay', 'Retraso del transportista', 20),
    ('reschedule', 'dock_unavailable', 'Dock unavailable', 'Muelle no disponible', 30),
    ('reschedule', 'other', 'Other', 'Otro', 90),
    ('mark_no_show', 'no_arrival', 'No arrival', 'No llegó', 10),
    ('mark_no_show', 'other', 'Other', 'Otro', 90),
    ('revert', 'user_error', 'User error', 'Error de usuario', 10),
    ('revert', 'other', 'Other', 'Otro', 90)
ON CONFLICT (action, code) DO UPDATE SET
    label_en = EXCLUDED.label_en,
    label_es = EXCLUDED.label_es,
    sort_order = EXCLUDED.sort_order,
    is_active = TRUE;

CREATE TABLE IF NOT EXISTS yms.client (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shortname TEXT NOT NULL,
    name TEXT NOT NULL,
    mintsoft_client_id BIGINT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by TEXT,
    updated_by TEXT,
    deleted_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_client_shortname_lower
    ON yms.client (lower(shortname));

CREATE TABLE IF NOT EXISTS yms.client_contact (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_id BIGINT NOT NULL REFERENCES yms.client (id),
    email TEXT NOT NULL,
    name TEXT,
    notify BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_client_contact_email UNIQUE (client_id, email),
    CONSTRAINT ck_client_contact_email_lower CHECK (email = lower(email))
);

CREATE INDEX IF NOT EXISTS ix_client_contact_client_id ON yms.client_contact (client_id);

CREATE TABLE IF NOT EXISTS yms.appointment_number_counter (
    year SMALLINT PRIMARY KEY,
    last_value INT NOT NULL,
    CONSTRAINT ck_appointment_number_counter_value CHECK (last_value >= 0)
);

CREATE TABLE IF NOT EXISTS yms.appointment (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number TEXT NOT NULL,
    site_id BIGINT NOT NULL REFERENCES yms.site (id),
    client_id BIGINT NOT NULL REFERENCES yms.client (id),
    direction TEXT NOT NULL,
    status TEXT NOT NULL,
    start_at TIMESTAMPTZ NOT NULL,
    end_at TIMESTAMPTZ NOT NULL,
    suggested_dock_id BIGINT,
    dock_id BIGINT,
    notify_emails TEXT[] NOT NULL DEFAULT '{}',
    notes TEXT,
    carrier TEXT,
    vehicle_type TEXT,
    container_or_trailer TEXT,
    plate TEXT,
    driver_name TEXT,
    driver_phone TEXT,
    expected_pallets INT,
    expected_cartons INT,
    source TEXT NOT NULL,
    source_ref TEXT,
    arrived_late BOOLEAN NOT NULL DEFAULT FALSE,
    arrived_at TIMESTAMPTZ,
    docked_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    captured_plate TEXT,
    plate_confidence NUMERIC(4, 3),
    reschedule_count INT NOT NULL DEFAULT 0,
    version INT NOT NULL DEFAULT 1,
    last_event_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by TEXT,
    updated_by TEXT,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT ux_appointment_number UNIQUE (number),
    CONSTRAINT ck_appointment_number_format CHECK (number ~ '^APT-[0-9]{2}-[0-9]{5}$'),
    CONSTRAINT ck_appointment_direction CHECK (direction IN ('inbound', 'outbound')),
    CONSTRAINT ck_appointment_status CHECK (
        status IN (
            'requested', 'confirmed', 'arrived', 'at_dock',
            'completed', 'rejected', 'cancelled', 'no_show'
        )
    ),
    CONSTRAINT ck_appointment_slot CHECK (
        end_at > start_at
        AND (EXTRACT(EPOCH FROM (end_at - start_at))::bigint % 900) = 0
        AND (EXTRACT(EPOCH FROM start_at)::bigint % 900) = 0
    ),
    CONSTRAINT ck_appointment_source CHECK (
        source IN ('manual', 'file', 'email_agent', 'client_portal', 'mintsoft')
    ),
    CONSTRAINT ck_appointment_expected_pallets CHECK (
        expected_pallets IS NULL OR expected_pallets >= 0
    ),
    CONSTRAINT ck_appointment_expected_cartons CHECK (
        expected_cartons IS NULL OR expected_cartons >= 0
    ),
    CONSTRAINT ck_appointment_plate_confidence CHECK (
        plate_confidence IS NULL
        OR (plate_confidence >= 0 AND plate_confidence <= 1)
    ),
    CONSTRAINT ck_appointment_reschedule_count CHECK (reschedule_count >= 0),
    CONSTRAINT ck_appointment_version CHECK (version >= 1),
    CONSTRAINT fk_appointment_suggested_dock
        FOREIGN KEY (site_id, suggested_dock_id)
        REFERENCES yms.dock (site_id, id)
        MATCH SIMPLE,
    CONSTRAINT fk_appointment_dock
        FOREIGN KEY (site_id, dock_id)
        REFERENCES yms.dock (site_id, id)
        MATCH SIMPLE
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_appointment_source_ref
    ON yms.appointment (source, source_ref)
    WHERE source_ref IS NOT NULL;

CREATE INDEX IF NOT EXISTS ix_appointment_site_start
    ON yms.appointment (site_id, start_at)
    WHERE deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS ix_appointment_dock_start
    ON yms.appointment (COALESCE(dock_id, suggested_dock_id), start_at)
    WHERE deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS ix_appointment_client_start
    ON yms.appointment (client_id, start_at);

CREATE TABLE IF NOT EXISTS yms.appointment_reference (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id BIGINT NOT NULL REFERENCES yms.appointment (id) ON DELETE RESTRICT,
    ref_type TEXT NOT NULL,
    ref_value TEXT NOT NULL,
    CONSTRAINT ck_appointment_reference_type CHECK (
        ref_type IN ('asn', 'po', 'bl', 'booking', 'container')
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_appointment_reference_value
    ON yms.appointment_reference (appointment_id, ref_type, lower(ref_value));

CREATE INDEX IF NOT EXISTS ix_appointment_reference_value_lower
    ON yms.appointment_reference (lower(ref_value));

CREATE TABLE IF NOT EXISTS yms.appointment_status_log (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id BIGINT NOT NULL REFERENCES yms.appointment (id) ON DELETE RESTRICT,
    from_status TEXT,
    to_status TEXT NOT NULL,
    action TEXT NOT NULL,
    reason_code TEXT,
    comment TEXT,
    occurred_at TIMESTAMPTZ NOT NULL,
    actor_kind TEXT NOT NULL,
    actor_ref TEXT,
    is_revert BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_status_log_from_status CHECK (
        from_status IS NULL
        OR from_status IN (
            'requested', 'confirmed', 'arrived', 'at_dock',
            'completed', 'rejected', 'cancelled', 'no_show'
        )
    ),
    CONSTRAINT ck_status_log_to_status CHECK (
        to_status IN (
            'requested', 'confirmed', 'arrived', 'at_dock',
            'completed', 'rejected', 'cancelled', 'no_show'
        )
    ),
    CONSTRAINT ck_status_log_action CHECK (
        action IN (
            'create', 'confirm', 'reject', 'modify', 'reschedule', 'cancel',
            'mark_no_show', 'check_in', 'dock_in', 'complete', 'revert'
        )
    ),
    CONSTRAINT ck_status_log_actor_kind CHECK (
        actor_kind IN ('user', 'agent', 'system', 'device')
    ),
    CONSTRAINT fk_status_log_reason
        FOREIGN KEY (action, reason_code)
        REFERENCES yms.reason_code (action, code)
);

CREATE INDEX IF NOT EXISTS ix_appointment_status_log_occurred
    ON yms.appointment_status_log (appointment_id, occurred_at, id);

CREATE TABLE IF NOT EXISTS yms.appointment_schedule_change (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    appointment_id BIGINT NOT NULL REFERENCES yms.appointment (id) ON DELETE RESTRICT,
    previous_start TIMESTAMPTZ NOT NULL,
    previous_end TIMESTAMPTZ NOT NULL,
    new_start TIMESTAMPTZ NOT NULL,
    new_end TIMESTAMPTZ NOT NULL,
    previous_suggested_dock_id BIGINT,
    reason_code TEXT NOT NULL,
    comment TEXT,
    occurred_at TIMESTAMPTZ NOT NULL,
    actor_kind TEXT NOT NULL,
    actor_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_schedule_change_actor_kind CHECK (
        actor_kind IN ('user', 'agent', 'system', 'device')
    )
);

CREATE INDEX IF NOT EXISTS ix_appointment_schedule_change_occurred
    ON yms.appointment_schedule_change (appointment_id, occurred_at, id);

CREATE OR REPLACE FUNCTION yms.forbid_log_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'yms log tables are immutable';
END;
$$;

DROP TRIGGER IF EXISTS trg_appointment_status_log_immutable ON yms.appointment_status_log;
CREATE TRIGGER trg_appointment_status_log_immutable
    BEFORE UPDATE OR DELETE ON yms.appointment_status_log
    FOR EACH ROW
    EXECUTE FUNCTION yms.forbid_log_mutation();

DROP TRIGGER IF EXISTS trg_appointment_schedule_change_immutable ON yms.appointment_schedule_change;
CREATE TRIGGER trg_appointment_schedule_change_immutable
    BEFORE UPDATE OR DELETE ON yms.appointment_schedule_change
    FOR EACH ROW
    EXECUTE FUNCTION yms.forbid_log_mutation();
