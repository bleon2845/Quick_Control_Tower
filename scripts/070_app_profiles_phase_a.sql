-- Phase A RBAC: Corporate = Admin | Analyst; Client = read-only KPI viewer.
-- Deprecates company_viewer as assignable role (migrates users to company_analyst).

INSERT INTO app_profiles (name, display_name_es, display_name_en, permissions, user_type_scope) VALUES
(
    'company_admin',
    'Administrador',
    'Administrator',
    '["dashboards","reports","integrations","api","users","settings"]'::jsonb,
    'company'
),
(
    'company_analyst',
    'Analista',
    'Analyst',
    '["dashboards","reports","integrations"]'::jsonb,
    'company'
),
(
    'client_viewer',
    'Cliente',
    'Client',
    '["dashboards"]'::jsonb,
    'client'
)
ON CONFLICT (name) DO UPDATE SET
    display_name_es = EXCLUDED.display_name_es,
    display_name_en = EXCLUDED.display_name_en,
    permissions = EXCLUDED.permissions,
    user_type_scope = EXCLUDED.user_type_scope;

-- Keep row for FK safety but mark as legacy (not assignable in app code).
INSERT INTO app_profiles (name, display_name_es, display_name_en, permissions, user_type_scope) VALUES
(
    'company_viewer',
    'Visualizador (legacy)',
    'Viewer (legacy)',
    '["dashboards"]'::jsonb,
    'company'
)
ON CONFLICT (name) DO UPDATE SET
    display_name_es = EXCLUDED.display_name_es,
    display_name_en = EXCLUDED.display_name_en,
    permissions = EXCLUDED.permissions,
    user_type_scope = EXCLUDED.user_type_scope;

-- Migrate legacy viewers to Analyst (Phase A interim: full corporate modules except Settings).
UPDATE app_users
SET profile_id = (SELECT id FROM app_profiles WHERE name = 'company_analyst'),
    updated_at = now()
WHERE profile_id = (SELECT id FROM app_profiles WHERE name = 'company_viewer');

-- Ensure company users without profile get Analyst (not legacy viewer).
UPDATE app_users
SET profile_id = (SELECT id FROM app_profiles WHERE name = 'company_analyst'),
    updated_at = now()
WHERE user_type = 'company' AND profile_id IS NULL;

UPDATE app_users
SET profile_id = (SELECT id FROM app_profiles WHERE name = 'client_viewer'),
    updated_at = now()
WHERE user_type = 'client' AND profile_id IS NULL;
