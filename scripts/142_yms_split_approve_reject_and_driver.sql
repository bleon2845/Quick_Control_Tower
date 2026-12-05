-- Propósito: separar approve/reject, agregar update_driver y migrar grants YMS por acción.
-- Riesgo: bajo. Solo catálogo legacy y grants; no toca citas ni tablas yms.
-- Decisión: se borran los grants de approve_reject después de migrarlos porque feature_allows
--   solo considera features activas; dejar grants huérfanos confunde la UI y los cálculos de permisos.
-- Reversa:
--   UPDATE app_feature_catalog
--      SET is_active = TRUE
--    WHERE page_key = 'yms' AND feature_key = 'approve_reject';
--   DELETE FROM app_user_feature_access
--    WHERE page_key = 'yms' AND feature_key IN ('approve', 'reject', 'update_driver');
--   -- si hiciera falta, reasignar approve_reject y update_driver manualmente.

SET LOCAL lock_timeout = '5s';

INSERT INTO app_feature_catalog
    (page_key, feature_key, label_es, label_en, href, sort_order, allow_write, admin_only)
VALUES
    ('yms', 'approve', 'Aprobar solicitud', 'Approve request', '/platform/warehouse/yms', 40, TRUE, FALSE),
    ('yms', 'reject', 'Rechazar solicitud', 'Reject request', '/platform/warehouse/yms', 45, TRUE, FALSE),
    ('yms', 'update_driver', 'Actualizar conductor y placa', 'Update driver and plate', '/platform/warehouse/yms', 75, TRUE, FALSE)
ON CONFLICT (page_key, feature_key) DO NOTHING;

INSERT INTO app_user_feature_access
    (user_id, page_key, feature_key, can_read, can_write)
SELECT user_id, page_key, 'approve', can_read, can_write
FROM app_user_feature_access
WHERE page_key = 'yms'
  AND feature_key = 'approve_reject'
ON CONFLICT (user_id, page_key, feature_key) DO NOTHING;

INSERT INTO app_user_feature_access
    (user_id, page_key, feature_key, can_read, can_write)
SELECT user_id, page_key, 'reject', can_read, can_write
FROM app_user_feature_access
WHERE page_key = 'yms'
  AND feature_key = 'approve_reject'
ON CONFLICT (user_id, page_key, feature_key) DO NOTHING;

INSERT INTO app_user_feature_access
    (user_id, page_key, feature_key, can_read, can_write)
SELECT user_id, page_key, 'update_driver', TRUE, TRUE
FROM app_user_feature_access
WHERE page_key = 'yms'
  AND feature_key = 'modify'
  AND can_write = TRUE
ON CONFLICT (user_id, page_key, feature_key) DO NOTHING;

UPDATE app_feature_catalog
SET is_active = FALSE
WHERE page_key = 'yms'
  AND feature_key = 'approve_reject'
  AND is_active IS DISTINCT FROM FALSE;

DELETE FROM app_user_feature_access
WHERE page_key = 'yms'
  AND feature_key = 'approve_reject';
