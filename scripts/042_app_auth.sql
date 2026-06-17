-- Application users (company staff and external client portal users).
-- Users are created manually in the database; there is no self-registration UI.

CREATE TABLE IF NOT EXISTS app_users (
    id                  serial PRIMARY KEY,
    email               text NOT NULL UNIQUE,
    password_hash       text NOT NULL,
    user_type           text NOT NULL CHECK (user_type IN ('company', 'client')),
    client_shortname    text,
    is_active           boolean NOT NULL DEFAULT true,
    failed_login_count  integer NOT NULL DEFAULT 0,
    locked_until        timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    last_login_at       timestamptz,
    CONSTRAINT app_users_client_shortname_required
        CHECK (
            (user_type = 'company' AND client_shortname IS NULL)
            OR (user_type = 'client' AND client_shortname IS NOT NULL AND btrim(client_shortname) <> '')
        )
);

CREATE INDEX IF NOT EXISTS idx_app_users_email_lower
    ON app_users (lower(email));

CREATE INDEX IF NOT EXISTS idx_app_users_type
    ON app_users (user_type);

CREATE INDEX IF NOT EXISTS idx_app_users_client_shortname
    ON app_users (client_shortname)
    WHERE user_type = 'client';

-- One-time codes for login 2FA and password recovery.
CREATE TABLE IF NOT EXISTS app_auth_codes (
    id              serial PRIMARY KEY,
    user_id         integer NOT NULL REFERENCES app_users (id) ON DELETE CASCADE,
    code_hash       text NOT NULL,
    purpose         text NOT NULL CHECK (purpose IN ('login_2fa', 'password_reset')),
    expires_at      timestamptz NOT NULL,
    used_at         timestamptz,
    attempt_count   integer NOT NULL DEFAULT 0,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_app_auth_codes_user_purpose
    ON app_auth_codes (user_id, purpose, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_app_auth_codes_expires
    ON app_auth_codes (expires_at)
    WHERE used_at IS NULL;
