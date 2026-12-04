-- Propósito: features de la página yms en app_feature_catalog (sin asignar a usuarios).
-- Riesgo: bajo. Solo INSERT/UPSERT en el catálogo legado. No crea tablas nuevas.
-- Reversa:
--   DELETE FROM app_feature_catalog WHERE page_key = 'yms';
-- Requiere scripts/071_app_user_features.sql (tabla app_feature_catalog).

SET LOCAL lock_timeout = '5s';

INSERT INTO app_feature_catalog
    (page_key, feature_key, label_es, label_en, href, sort_order, allow_write, admin_only)
VALUES
    ('yms', 'view_board', 'Ver agenda de muelles', 'View dock board', '/platform/warehouse/yms', 10, false, false),
    ('yms', 'create_request', 'Crear solicitud', 'Create request', '/platform/warehouse/yms/new', 20, true, false),
    ('yms', 'create_confirmed', 'Crear cita confirmada', 'Create confirmed appointment', '/platform/warehouse/yms', 30, true, false),
    ('yms', 'approve_reject', 'Aprobar o rechazar', 'Approve or reject', '/platform/warehouse/yms', 40, true, false),
    ('yms', 'modify', 'Modificar cita', 'Modify appointment', '/platform/warehouse/yms', 50, true, false),
    ('yms', 'reschedule', 'Reprogramar', 'Reschedule', '/platform/warehouse/yms', 60, true, false),
    ('yms', 'cancel', 'Cancelar', 'Cancel', '/platform/warehouse/yms', 70, true, false),
    ('yms', 'import_file', 'Importar archivo', 'Import file', '/platform/warehouse/yms', 80, true, false),
    ('yms', 'check_in', 'Registrar llegada', 'Check in arrival', '/platform/warehouse/yms', 90, true, false),
    ('yms', 'dock_in', 'Enviar a muelle', 'Send to dock', '/platform/warehouse/yms', 100, true, false),
    ('yms', 'complete', 'Cerrar muelle', 'Close dock', '/platform/warehouse/yms', 110, true, false),
    ('yms', 'mark_no_show', 'Marcar no-show', 'Mark no-show', '/platform/warehouse/yms', 120, true, false),
    ('yms', 'revert_status', 'Revertir estado', 'Revert status', '/platform/warehouse/yms', 130, true, false),
    ('yms', 'configure', 'Configurar YMS', 'Configure YMS', '/platform/warehouse/yms', 140, true, false)
ON CONFLICT (page_key, feature_key) DO UPDATE SET
    label_es = EXCLUDED.label_es,
    label_en = EXCLUDED.label_en,
    href = EXCLUDED.href,
    sort_order = EXCLUDED.sort_order,
    allow_write = EXCLUDED.allow_write,
    admin_only = EXCLUDED.admin_only,
    is_active = TRUE;
