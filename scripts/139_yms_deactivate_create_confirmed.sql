-- Propósito: YMS solo usa solicitudes (Request). Desactiva la feature create_confirmed.
-- Riesgo: bajo. UPDATE de catálogo + DELETE de grants huérfanos. No toca citas.
-- Decisión: se eliminan filas de app_user_feature_access para create_confirmed porque
--   feature_allows solo considera features con is_active=TRUE en el catálogo; dejar
--   grants muertos confunde la UI de usuarios. No se borran filas del catálogo.
-- Reversa:
--   UPDATE app_feature_catalog SET is_active = TRUE
--     WHERE page_key = 'yms' AND feature_key = 'create_confirmed';
--   -- reasignar grants manualmente si hiciera falta

SET LOCAL lock_timeout = '5s';

UPDATE app_feature_catalog
SET is_active = FALSE
WHERE page_key = 'yms'
  AND feature_key = 'create_confirmed'
  AND is_active IS DISTINCT FROM FALSE;

DELETE FROM app_user_feature_access
WHERE page_key = 'yms'
  AND feature_key = 'create_confirmed';
