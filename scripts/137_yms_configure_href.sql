-- Propósito: href de la feature yms.configure apunta a la pantalla de configuración.
-- Riesgo: bajo. Solo UPDATE de catálogo. No toca datos de citas ni esquema yms.
-- Reversa:
--   UPDATE app_feature_catalog
--   SET href = '/platform/warehouse/yms'
--   WHERE page_key = 'yms' AND feature_key = 'configure';

SET LOCAL lock_timeout = '5s';

UPDATE app_feature_catalog
SET href = '/platform/warehouse/yms/settings',
    is_active = TRUE
WHERE page_key = 'yms'
  AND feature_key = 'configure'
  AND href IS DISTINCT FROM '/platform/warehouse/yms/settings';
