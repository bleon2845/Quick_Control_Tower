-- Lectura de PDFs (Bill of Lading): puertos de origen y destino, y cantidad de bultos.
-- Requiere scripts/093_automation_container_size.sql. Aplicar a mano. Se puede volver a ejecutar.

ALTER TABLE automation_container_size
    ADD COLUMN IF NOT EXISTS origin_port          text,
    ADD COLUMN IF NOT EXISTS origin_city          text,
    ADD COLUMN IF NOT EXISTS origin_country       char(2),
    ADD COLUMN IF NOT EXISTS destination_port     text,
    ADD COLUMN IF NOT EXISTS destination_city     text,
    ADD COLUMN IF NOT EXISTS destination_country  char(2),
    ADD COLUMN IF NOT EXISTS package_count        integer,
    ADD COLUMN IF NOT EXISTS package_type         text;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'automation_container_size_package_count_check'
    ) THEN
        ALTER TABLE automation_container_size
            ADD CONSTRAINT automation_container_size_package_count_check
            CHECK (package_count IS NULL OR package_count > 0);
    END IF;
END $$;
