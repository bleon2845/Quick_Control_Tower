-- Propósito: permitir varios archivos históricos con el mismo número en ops.schema_migration.
--   La clave pasa a ser filename (único). number se conserva para orden y estado.
-- Riesgo: bajo. Solo cambia la restricción primaria del registro. No toca tablas de negocio.
--   Requiere que 112 ya haya creado ops.schema_migration.
-- Reversa:
--   ALTER TABLE ops.schema_migration DROP CONSTRAINT IF EXISTS schema_migration_pkey;
--   ALTER TABLE ops.schema_migration ADD PRIMARY KEY (number);
--   (solo si no hay números repetidos)

ALTER TABLE ops.schema_migration
    DROP CONSTRAINT IF EXISTS schema_migration_pkey;

ALTER TABLE ops.schema_migration
    ADD CONSTRAINT schema_migration_pkey PRIMARY KEY (filename);

COMMENT ON TABLE ops.schema_migration IS
    'Migraciones SQL ya aplicadas. number puede repetirse en el legado (<112); filename es la clave.';
