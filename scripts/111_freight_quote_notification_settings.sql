-- Per-service quote notification: optional message and extra recipients.
-- Target database: usa_operation.

CREATE TABLE IF NOT EXISTS freight_quote_notification_settings (
    service_type TEXT PRIMARY KEY,
    message TEXT,
    recipients TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_by TEXT
);

COMMENT ON TABLE freight_quote_notification_settings IS
    'Transport settings for the quote email of each service line.';
