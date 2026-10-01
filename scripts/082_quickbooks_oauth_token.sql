-- Refresh tokens QBO rotados por Intuit (fuente de verdad compartida local/prod).
CREATE TABLE IF NOT EXISTS quickbooks_oauth_token (
    company_key     text PRIMARY KEY,
    realm_id        text NOT NULL,
    refresh_token   text NOT NULL,
    updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_quickbooks_oauth_token_realm
    ON quickbooks_oauth_token (realm_id);
