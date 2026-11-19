-- Phase B follow-up: grant every active catalog feature to existing company Analysts
-- so current users keep full module access; admins can revoke later from Users UI.
-- company_admin keeps full_access via profile (no rows needed).

INSERT INTO app_user_feature_access (user_id, page_key, feature_key, can_read, can_write)
SELECT
    u.id,
    c.page_key,
    c.feature_key,
    TRUE,
    c.allow_write
FROM app_users u
JOIN app_profiles p ON p.id = u.profile_id
CROSS JOIN app_feature_catalog c
WHERE u.user_type = 'company'
  AND p.name = 'company_analyst'
  AND u.is_active = TRUE
  AND c.is_active = TRUE
ON CONFLICT (user_id, page_key, feature_key) DO UPDATE SET
    can_read = TRUE,
    can_write = EXCLUDED.can_write;
