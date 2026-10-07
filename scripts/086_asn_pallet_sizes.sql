-- PalletSizes / qty_pallets on ASN analytics (Mintsoft Product/List).
-- Drops the Part Master File table; catalog is not stored.

ALTER TABLE mintsoft_asn_analytics
    ADD COLUMN IF NOT EXISTS product_id integer,
    ADD COLUMN IF NOT EXISTS pallet_sizes text,
    ADD COLUMN IF NOT EXISTS qty_pallets numeric;

CREATE INDEX IF NOT EXISTS idx_mintsoft_asn_analytics_product_id
    ON mintsoft_asn_analytics (product_id);

DROP TABLE IF EXISTS warehouse_part_master;
