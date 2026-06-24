-- PalletSizes en análisis container (desde mintsoft_products_cartons).
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS pallet_sizes jsonb;
