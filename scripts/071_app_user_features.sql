-- Phase B: page/feature catalog and per-user Analyst access (read/write flags).

CREATE TABLE IF NOT EXISTS app_feature_catalog (
    id              serial PRIMARY KEY,
    page_key        varchar(50) NOT NULL,
    feature_key     varchar(50) NOT NULL,
    label_es        varchar(120) NOT NULL,
    label_en        varchar(120) NOT NULL,
    href            varchar(200) NOT NULL,
    sort_order      integer NOT NULL DEFAULT 100,
    allow_write     boolean NOT NULL DEFAULT false,
    admin_only      boolean NOT NULL DEFAULT false,
    is_active       boolean NOT NULL DEFAULT true,
    UNIQUE (page_key, feature_key)
);

CREATE INDEX IF NOT EXISTS idx_app_feature_catalog_page
    ON app_feature_catalog (page_key, sort_order);

CREATE TABLE IF NOT EXISTS app_user_feature_access (
    id              serial PRIMARY KEY,
    user_id         integer NOT NULL REFERENCES app_users (id) ON DELETE CASCADE,
    page_key        varchar(50) NOT NULL,
    feature_key     varchar(50) NOT NULL,
    can_read        boolean NOT NULL DEFAULT true,
    can_write       boolean NOT NULL DEFAULT false,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, page_key, feature_key)
);

CREATE INDEX IF NOT EXISTS idx_app_user_feature_access_user
    ON app_user_feature_access (user_id);

INSERT INTO app_feature_catalog
    (page_key, feature_key, label_es, label_en, href, sort_order, allow_write, admin_only)
VALUES
    ('customer_kpi', 'inbound', 'Inbound', 'Inbound', '/platform/customer-kpi/inbound', 10, false, false),
    ('customer_kpi', 'outbound', 'Outbound', 'Outbound', '/platform/customer-kpi/outbound', 20, false, false),
    ('customer_kpi', 'settings', 'Settings KPI', 'KPI Settings', '/platform/customer-kpi/settings', 30, true, true),
    ('finances', 'dashboard', 'Dashboard', 'Dashboard', '/platform/finances/dashboard', 10, false, false),
    ('finances', 'billing', 'Billing', 'Billing', '/platform/finances/billing', 20, false, false),
    ('finances', 'settings', 'Settings', 'Settings', '/platform/finances/settings', 30, true, false),
    ('finances', 'status_automations', 'Status Automations', 'Status Automations', '/platform/finances/settings/status-automations', 40, true, true),
    ('finances', 'customers', 'Customers', 'Customers', '/platform/finances/settings/customers', 50, true, true),
    ('commercial', 'dashboard', 'Dashboard', 'Dashboard', '/platform/commercial', 10, false, false),
    ('warehouse', 'overview', 'Operational Overview', 'Operational Overview', '/platform/operational-overview', 10, false, false),
    ('warehouse', 'storage', 'Storage', 'Storage', '/platform/warehouse/storage', 20, false, false),
    ('brokerage', 'dashboard', 'Dashboard', 'Dashboard', '/platform/brokerage/dashboard', 10, false, false),
    ('brokerage', 'quotes', 'Create Quote', 'Create Quote', '/platform/brokerage/quotes', 20, true, false),
    ('brokerage', 'settings', 'Settings', 'Settings', '/platform/brokerage/settings', 30, true, false),
    ('rates', 'rates', 'Rates EasyPost', 'Rates EasyPost', '/platform/rates', 10, true, false),
    ('settings', 'users', 'Users', 'Users', '/platform/settings/users', 10, true, true),
    ('settings', 'etl_status', 'ETL Status', 'ETL Status', '/platform/settings/etl-status', 20, false, true)
ON CONFLICT (page_key, feature_key) DO UPDATE SET
    label_es = EXCLUDED.label_es,
    label_en = EXCLUDED.label_en,
    href = EXCLUDED.href,
    sort_order = EXCLUDED.sort_order,
    allow_write = EXCLUDED.allow_write,
    admin_only = EXCLUDED.admin_only,
    is_active = TRUE;
