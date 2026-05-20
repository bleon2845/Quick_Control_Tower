-- Índices (después de 013 para que existan todas las columnas en tablas migradas).
CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_list_api_last_seen
    ON mintsoft_asn_list (api_last_seen_at DESC);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_list_booked_in
    ON mintsoft_asn_list (booked_in_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_list_client_booked
    ON mintsoft_asn_list (client_id, booked_in_date DESC NULLS LAST);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_list_po_reference
    ON mintsoft_asn_list (po_reference);

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_list_item_sku
    ON mintsoft_asn_list (item_sku);
