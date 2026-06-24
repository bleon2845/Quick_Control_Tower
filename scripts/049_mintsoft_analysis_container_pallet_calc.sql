-- Columnas de cálculo de pallets (ETL) en mintsoft_analysis_container.
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS pallet_sizes jsonb;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS units_per_pallet numeric;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS calc_quantity_units numeric;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS calc_total_cartons integer;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS calc_mono_pallets integer;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS calc_cartons_per_mono_pallet numeric;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS calc_remainder_units numeric;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS calc_remainder_cartons integer;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS asn_mono_pallets_total integer;
ALTER TABLE mintsoft_analysis_container ADD COLUMN IF NOT EXISTS asn_multi_pallets integer;
