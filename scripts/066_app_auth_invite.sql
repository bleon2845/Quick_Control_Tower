-- Invite codes for first-time password setup, and password_setup audit events.
-- Re-runnable: drops existing purpose / event_type CHECKs before recreating them.

DO $$
DECLARE
    r record;
BEGIN
    FOR r IN
        SELECT con.conname
        FROM pg_constraint con
        JOIN pg_class rel ON rel.oid = con.conrelid
        WHERE rel.relname = 'app_auth_codes'
          AND con.contype = 'c'
          AND pg_get_constraintdef(con.oid) ILIKE '%purpose%'
    LOOP
        EXECUTE format('ALTER TABLE app_auth_codes DROP CONSTRAINT IF EXISTS %I', r.conname);
    END LOOP;
END $$;

ALTER TABLE app_auth_codes
    ADD CONSTRAINT app_auth_codes_purpose_check
    CHECK (purpose IN ('login_2fa', 'password_reset', 'invite'));

DO $$
DECLARE
    r record;
BEGIN
    FOR r IN
        SELECT con.conname
        FROM pg_constraint con
        JOIN pg_class rel ON rel.oid = con.conrelid
        WHERE rel.relname = 'app_login_log'
          AND con.contype = 'c'
          AND pg_get_constraintdef(con.oid) ILIKE '%event_type%'
    LOOP
        EXECUTE format('ALTER TABLE app_login_log DROP CONSTRAINT IF EXISTS %I', r.conname);
    END LOOP;
END $$;

ALTER TABLE app_login_log
    ADD CONSTRAINT app_login_log_event_type_check
    CHECK (
        event_type IN (
            'login_success',
            'login_failed_password',
            'login_failed_2fa',
            'logout',
            'password_reset',
            'password_setup',
            'session_refresh'
        )
    );
