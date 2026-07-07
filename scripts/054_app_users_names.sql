-- Display names for application users (admin user management UI).

ALTER TABLE app_users ADD COLUMN IF NOT EXISTS first_name text;
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS last_name text;

CREATE INDEX IF NOT EXISTS idx_app_users_profile_id
    ON app_users (profile_id)
    WHERE profile_id IS NOT NULL;
