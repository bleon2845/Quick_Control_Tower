-- Profiles, dashboard catalog, and client dashboard assignments.
-- Extends app_users (042) for RBAC and multi-tenant KPI access.

CREATE TABLE IF NOT EXISTS app_profiles (
    id                  serial PRIMARY KEY,
    name                varchar(50) UNIQUE NOT NULL,
    display_name_es     varchar(100) NOT NULL,
    display_name_en     varchar(100) NOT NULL,
    permissions         jsonb NOT NULL DEFAULT '[]'::jsonb,
    user_type_scope     text NOT NULL DEFAULT 'any'
        CHECK (user_type_scope IN ('company', 'client', 'any')),
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app_dashboards (
    id                  serial PRIMARY KEY,
    dashboard_key       varchar(100) UNIQUE NOT NULL,
    name_es             varchar(200) NOT NULL,
    name_en             varchar(200) NOT NULL,
    description_es      text,
    description_en      text,
    module_key          varchar(50) NOT NULL DEFAULT 'dashboards',
    is_active           boolean NOT NULL DEFAULT true,
    created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS app_client_dashboards (
    id                  serial PRIMARY KEY,
    client_shortname    text NOT NULL,
    dashboard_id        integer NOT NULL REFERENCES app_dashboards (id) ON DELETE CASCADE,
    created_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (client_shortname, dashboard_id)
);

CREATE INDEX IF NOT EXISTS idx_app_client_dashboards_shortname
    ON app_client_dashboards (client_shortname);

ALTER TABLE app_users
    ADD COLUMN IF NOT EXISTS profile_id integer REFERENCES app_profiles (id);

INSERT INTO app_profiles (name, display_name_es, display_name_en, permissions, user_type_scope) VALUES
(
    'company_admin',
    'Administrador Quick',
    'Quick Administrator',
    '["dashboards","reports","integrations","api","users","settings"]'::jsonb,
    'company'
),
(
    'company_analyst',
    'Analista Quick',
    'Quick Analyst',
    '["dashboards","reports","integrations"]'::jsonb,
    'company'
),
(
    'company_viewer',
    'Visualizador Quick',
    'Quick Viewer',
    '["dashboards"]'::jsonb,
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

INSERT INTO app_dashboards (dashboard_key, name_es, name_en, description_es, description_en, module_key) VALUES
(
    'inbound-kpis',
    'Inbound Client KPIs',
    'Inbound Client KPIs',
    'Desempeño on-time de ASN y analítica de volumen por cliente',
    'ASN on-time performance and volume analytics by client',
    'dashboards'
),
(
    'outbound-kpis',
    'Outbound Client KPIs',
    'Outbound Client KPIs',
    'KPIs de cumplimiento de órdenes y tendencias históricas',
    'Order fulfillment KPIs and historical trends',
    'dashboards'
),
(
    'mintsoft-orders',
    'Pedidos Mintsoft',
    'Mintsoft Orders',
    'Análisis de pedidos y fulfillment por cliente',
    'Order and fulfillment analytics by client',
    'dashboards'
),
(
    'mintsoft-asn',
    'ASN Mintsoft',
    'Mintsoft ASN',
    'Recepciones y avisos de envío de almacén',
    'Warehouse receipts and advance shipping notices',
    'dashboards'
),
(
    'primus-shipments',
    'Envíos Primus',
    'Primus Shipments',
    'Seguimiento y analítica de transporte',
    'Transportation tracking and analytics',
    'dashboards'
),
(
    'quickbooks-finance',
    'Finanzas QuickBooks',
    'QuickBooks Finance',
    'Indicadores financieros y comerciales',
    'Financial and commercial indicators',
    'dashboards'
),
(
    'bigin-crm',
    'Pipeline Bigin CRM',
    'Bigin CRM Pipeline',
    'Oportunidades y embudo comercial',
    'Opportunities and sales pipeline',
    'reports'
)
ON CONFLICT (dashboard_key) DO UPDATE SET
    name_es = EXCLUDED.name_es,
    name_en = EXCLUDED.name_en,
    description_es = EXCLUDED.description_es,
    description_en = EXCLUDED.description_en,
    module_key = EXCLUDED.module_key;

INSERT INTO app_client_dashboards (client_shortname, dashboard_id)
SELECT 'LANDERS', id FROM app_dashboards WHERE dashboard_key = 'inbound-kpis'
ON CONFLICT DO NOTHING;

INSERT INTO app_client_dashboards (client_shortname, dashboard_id)
SELECT 'LANDERS', id FROM app_dashboards WHERE dashboard_key = 'outbound-kpis'
ON CONFLICT DO NOTHING;

INSERT INTO app_client_dashboards (client_shortname, dashboard_id)
SELECT 'AJW', id FROM app_dashboards WHERE dashboard_key = 'mintsoft-orders'
ON CONFLICT DO NOTHING;

INSERT INTO app_client_dashboards (client_shortname, dashboard_id)
SELECT 'AJW', id FROM app_dashboards WHERE dashboard_key = 'mintsoft-asn'
ON CONFLICT DO NOTHING;

UPDATE app_users
SET profile_id = (SELECT id FROM app_profiles WHERE name = 'company_admin')
WHERE user_type = 'company' AND profile_id IS NULL;

UPDATE app_users
SET profile_id = (SELECT id FROM app_profiles WHERE name = 'client_viewer')
WHERE user_type = 'client' AND profile_id IS NULL;
