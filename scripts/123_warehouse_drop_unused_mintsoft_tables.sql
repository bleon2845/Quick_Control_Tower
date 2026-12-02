-- Propósito: eliminar tres tablas sin uso que --check reporta como sobrantes en producción.
--   mintsoft_analysis_container y mintsoft_products_cartons: el script 051 ya las borraba,
--   pero nunca se ejecutó en producción. mintsoft_orders_validation_run: ningún código
--   del repo ni de su historial la crea, la lee ni la escribe.
-- Riesgo: bajo. Sin CASCADE: si una vista u otro objeto depende de alguna, la migración
--   falla y no borra nada, en lugar de arrastrar ese objeto.
-- Reversa: restaurar desde el respaldo pg_dump tomado antes de aplicar (no hay CREATE aquí).

DROP TABLE IF EXISTS public.mintsoft_analysis_container;
DROP TABLE IF EXISTS public.mintsoft_products_cartons;
DROP TABLE IF EXISTS public.mintsoft_orders_validation_run;
