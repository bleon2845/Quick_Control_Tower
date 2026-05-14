-- Quitar columnas no usadas en analítica (idempotente en BD ya migradas).
ALTER TABLE bigin_deal DROP COLUMN IF EXISTS pipeline;
ALTER TABLE bigin_deal DROP COLUMN IF EXISTS sub_pipeline;
ALTER TABLE bigin_deal DROP COLUMN IF EXISTS modified_by;
