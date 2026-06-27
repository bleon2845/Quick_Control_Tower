-- Authentication audit log: who signed in, when, and from where.
-- Complements app_users.last_login_at with full event history.

CREATE TABLE IF NOT EXISTS app_login_log (
    id              serial PRIMARY KEY,
    user_id         integer REFERENCES app_users (id) ON DELETE SET NULL,
    email           text NOT NULL,
    event_type      text NOT NULL CHECK (
        event_type IN (
            'login_success',
            'login_failed_password',
            'login_failed_2fa',
            'logout',
            'password_reset',
            'session_refresh'
        )
    ),
    ip_address      inet,
    user_agent      text,
    metadata        jsonb,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_app_login_log_user_created
    ON app_login_log (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_app_login_log_created
    ON app_login_log (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_app_login_log_email_created
    ON app_login_log (lower(email), created_at DESC);

CREATE INDEX IF NOT EXISTS idx_app_login_log_event_type
    ON app_login_log (event_type, created_at DESC);

-- Recent successful logins per user (admin reporting).
CREATE INDEX IF NOT EXISTS idx_app_login_log_success
    ON app_login_log (user_id, created_at DESC)
    WHERE event_type = 'login_success';
