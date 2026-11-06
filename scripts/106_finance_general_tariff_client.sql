-- Tarifario por cliente. Las filas que aún no tenían cliente se copian a Keramer, Landers y Salonin.

ALTER TABLE finance_general_tariff_item
    ADD COLUMN IF NOT EXISTS client_name text;

INSERT INTO finance_general_tariff_item (client_name, service, item_name, fee, sort_order)
SELECT clients.client_name, item.service, item.item_name, item.fee, item.sort_order
FROM finance_general_tariff_item AS item
CROSS JOIN (VALUES ('Keramer'), ('Landers'), ('Salonin')) AS clients(client_name)
WHERE item.client_name IS NULL;

DELETE FROM finance_general_tariff_item
WHERE client_name IS NULL;

ALTER TABLE finance_general_tariff_item
    ALTER COLUMN client_name SET NOT NULL;

CREATE INDEX IF NOT EXISTS ix_finance_general_tariff_item_client
    ON finance_general_tariff_item (client_name, sort_order);
