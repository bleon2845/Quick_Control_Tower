-- Propósito: eliminar tablas legadas de cotizaciones QuickApp,
--   igual que services/finance_quickapp_quotes.py::_drop_legacy_quote_tables.
-- Riesgo: bajo si ya no se usan. DROP IF EXISTS.
-- Reversa: restaurar desde respaldo (no hay CREATE aquí).

DROP TABLE IF EXISTS quotes_quickapp;
DROP TABLE IF EXISTS quotes_consolidated;
