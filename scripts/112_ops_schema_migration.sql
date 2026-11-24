-- Propósito: crear el registro de migraciones en ops.schema_migration.
-- Riesgo: crea el esquema ops si no existe. No toca tablas de negocio.
-- Reversa:
--   DROP TABLE IF EXISTS ops.schema_migration;
--   DROP SCHEMA IF EXISTS ops;

CREATE SCHEMA IF NOT EXISTS ops;

CREATE TABLE IF NOT EXISTS ops.schema_migration (
    number INTEGER PRIMARY KEY,
    filename TEXT NOT NULL,
    checksum TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    applied_by TEXT NOT NULL DEFAULT CURRENT_USER
);

COMMENT ON TABLE ops.schema_migration IS
    'Migraciones SQL ya aplicadas. El número coincide con el prefijo del archivo.';
