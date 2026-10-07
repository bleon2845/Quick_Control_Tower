-- Tarifario de liquidación warehouse (Client / Service / Item / Fee).

CREATE TABLE IF NOT EXISTS warehouse_tariff (
    client_key TEXT NOT NULL,
    service_key TEXT NOT NULL,
    item_key TEXT NOT NULL,
    client TEXT NOT NULL,
    service TEXT NOT NULL,
    item TEXT NOT NULL,
    fee NUMERIC(18, 4) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (client_key, service_key, item_key)
);

CREATE INDEX IF NOT EXISTS idx_warehouse_tariff_client
    ON warehouse_tariff (client_key);
