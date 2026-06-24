-- PalletSizes desde GET /api/Product/List (migración tablas ya creadas).
ALTER TABLE mintsoft_products_cartons ADD COLUMN IF NOT EXISTS pallet_sizes jsonb;
