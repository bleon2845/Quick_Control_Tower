-- Invite codes for first-time password setup, and password_setup audit events.
-- Re-runnable without DO $$ blocks (bootstrap splitter cannot parse dollar-quotes).

ALTER TABLE app_auth_codes DROP CONSTRAINT IF EXISTS app_auth_codes_purpose_check;
ALTER TABLE app_auth_codes
    ADD CONSTRAINT app_auth_codes_purpose_check
    CHECK (purpose IN ('login_2fa', 'password_reset', 'invite'));

ALTER TABLE app_login_log DROP CONSTRAINT IF EXISTS app_login_log_event_type_check;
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
