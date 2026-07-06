-- Retiro de módulos Inventory y Containers.
-- Ejecutar manualmente en RDS/prod tras backup. Idempotente.
DROP TABLE IF EXISTS inventory_scan_validation CASCADE;
DROP TABLE IF EXISTS inventory_upload_row CASCADE;
DROP TABLE IF EXISTS inventory_upload_run CASCADE;
DROP TABLE IF EXISTS mintsoft_analysis_container CASCADE;
DROP TABLE IF EXISTS mintsoft_products_cartons CASCADE;
